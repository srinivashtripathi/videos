#!/usr/bin/env python3
"""
Step B: Multi-Voice Kokoro ONNX Voiceover, Word/Viseme Alignment & 24fps Prosody Track.

Reads /scripts/{video_id}.json, enforces the human-review guardrail on
verification_summary.requires_human_review (halting unless --allow-flagged is passed),
synthesizes per-speaker/per-scene studio narration into /audio/{video_id}/{scene_id}.wav
using Kokoro ONNX (stitching exact silences for inline [PAUSE:x] cues), aligns word
timestamps with faster-whisper, maps inline [ACTION]/[MOOD]/[CAM]/[PROP]/[PAUSE] cues
to exact trigger_time_s / trigger_frame (24fps), emits Preston Blair viseme frames with
a 50 ms visual lead, and computes a 24fps acoustic prosody envelope in:
  - /audio/{video_id}/prosody.json
  - /audio/{video_id}/timestamps.json
  - /audio/{video_id}/{scene_id}.timestamps.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

try:
    from scipy.signal import find_peaks  # type: ignore
    HAS_SCIPY = True
except Exception:
    HAS_SCIPY = False

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_DIR = Path.home() / ".cache" / "kokoro-onnx"
MODEL_PATH = Path(os.environ.get("KOKORO_MODEL_PATH", DEFAULT_MODEL_DIR / "kokoro-v1.0.onnx"))
VOICES_PATH = Path(os.environ.get("KOKORO_VOICES_PATH", DEFAULT_MODEL_DIR / "voices-v1.0.bin"))

SCENE_TAIL_PAUSE_SEC = 0.24
VIDEO_FPS = 24
VISEME_LEAD_SEC = 0.050

SPEAKER_VOICE_PREFS: dict[str, list[str]] = {
    "lead": ["am_michael", "am_adam", "am_eric"],
    "buddy": ["af_bella", "am_adam", "af_sarah", "af_nicole"],
    "boss": ["am_adam", "bm_george", "am_michael"],
    "narrator": ["am_michael", "af_bella"],
}

INLINE_CUE_RE = re.compile(r"\[(ACTION|MOOD|CAM|PROP|SILHOUETTE|PAUSE|SMEAR|PARTICLES):([^\]]+)\]", re.IGNORECASE)


def load_audio_16k(audio_path: Path) -> np.ndarray:
    """Decode any audio file to 16kHz mono float32 PCM via ffmpeg."""
    proc = subprocess.run(
        [
            "ffmpeg", "-nostdin", "-threads", "0",
            "-i", str(audio_path),
            "-f", "f32le", "-ac", "1", "-acodec", "pcm_f32le", "-ar", "16000", "-",
        ],
        check=True,
        capture_output=True,
    )
    return np.frombuffer(proc.stdout, dtype=np.float32)


def measure_wav_duration(wav_path: Path) -> float:
    info = sf.info(str(wav_path))
    sf_dur = info.frames / float(info.samplerate)
    try:
        proc = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(wav_path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        raw = proc.stdout.strip()
        if raw and float(raw) > 0:
            return round(float(raw), 3)
    except Exception:
        pass
    return round(sf_dur, 3)


def parse_scene_number(scene: dict[str, Any], fallback_idx: int) -> int:
    if scene.get("scene_number") is not None:
        try:
            return int(scene["scene_number"])
        except (TypeError, ValueError):
            pass
    sid = str(scene.get("scene_id", ""))
    m = re.search(r"(\d+)$", sid)
    return int(m.group(1)) if m else fallback_idx


def collect_flagged_scenes(script_data: dict[str, Any]) -> tuple[bool, list[dict[str, Any]]]:
    vs = script_data.get("verification_summary") or {}
    scenes = script_data.get("scenes") or []
    flagged: list[dict[str, Any]] = []

    for idx, sc in enumerate(scenes, start=1):
        vflag = str(sc.get("verification_flag", "verified")).strip()
        if vflag != "verified":
            note = str(sc.get("review_notes") or "").strip()
            neut = str(sc.get("neutrality_status", "unknown")).strip()
            narr_empty = not str(sc.get("spoken_text") if sc.get("spoken_text") is not None else (sc.get("narration") or "")).strip()
            is_stale_silent_comedy = (
                neut == "not_applicable"
                and "Narration missing or too short for documentary verification" in note
                and (
                    narr_empty
                    or str(sc.get("beat_role") or "").lower() == "staring_cu_punchline"
                    or str(sc.get("camera_mode") or "").lower() == "staring_cu_hold"
                    or "silent" in str(sc.get("title") or "").lower()
                )
            )
            if is_stale_silent_comedy:
                continue
            flagged.append({
                "scene_id": sc.get("scene_id") or f"scene_{idx}",
                "scene_number": parse_scene_number(sc, idx),
                "title": sc.get("title", ""),
                "verification_flag": vflag,
                "neutrality_status": neut,
                "review_notes": note or "Claim verification or neutrality requires human review.",
                "citations": sc.get("citations") or [],
            })

    if not flagged and len(scenes) > 0:
        # Only honor summary flag if non-silent scenes actually failed verification
        all_stale_silent = all(
            (str(s.get("verification_flag", "verified")).strip() == "verified")
            or (
                str(s.get("neutrality_status", "")).strip() == "not_applicable"
                and "Narration missing or too short for documentary verification" in str(s.get("review_notes") or "")
            )
            for s in scenes
        )
        if all_stale_silent:
            return False, []

    requires_review = bool(vs.get("requires_human_review", False)) or len(flagged) > 0
    return requires_review, flagged


def print_flagged_report(script_data: dict[str, Any], flagged: list[dict[str, Any]]) -> None:
    vs = script_data.get("verification_summary") or {}
    lines = [
        "=" * 72,
        f"[HUMAN REVIEW REQUIRED] Video ID: {script_data.get('video_id')}",
        f"Topic: {script_data.get('topic', '')}",
        f"Category: {script_data.get('category', '')}",
        (
            f"Verification Summary: total={vs.get('total_scenes')}, "
            f"verified={vs.get('verified_count')}, flagged={vs.get('flagged_count')}, "
            f"requires_human_review={vs.get('requires_human_review')}"
        ),
        "Flagged scenes & claims:",
    ]
    if not flagged:
        lines.append("  - verification_summary.requires_human_review is True (no individual scene flags listed).")
    for item in flagged:
        lines.append(
            f"  * {item['scene_id']} ({item['title']}) "
            f"[flag={item['verification_flag']}, neutrality={item['neutrality_status']}]"
        )
        lines.append(f"    Review note: {item['review_notes']}")
    lines.append("=" * 72)
    print("\n".join(lines), file=sys.stderr)


def resolve_voice_for_scene(scene: dict[str, Any], default_voice: str, available: set[str]) -> str:
    explicit = str(scene.get("voice_id") or "").strip()
    if explicit and explicit in available:
        return explicit
    speaker = str(scene.get("speaker") or "lead").strip().lower()
    if speaker == "lead" and default_voice in available:
        return default_voice
    for cand in SPEAKER_VOICE_PREFS.get(speaker, []):
        if cand in available:
            return cand
    return default_voice


def parse_scene_text_and_cues(scene: dict[str, Any]) -> tuple[str, str, list[dict[str, Any]]]:
    tagged = str(scene.get("tagged_text") or scene.get("narration") or scene.get("text") or "").strip()
    existing_cues = scene.get("inline_cues")
    cues: list[dict[str, Any]] = []
    spoken_parts: list[str] = []
    last_idx = 0
    for m in INLINE_CUE_RE.finditer(tagged):
        spoken_parts.append(tagged[last_idx : m.start()])
        ctype = m.group(1).upper()
        cval = m.group(2).strip()
        so_far = re.sub(r"\s+", " ", "".join(spoken_parts)).lstrip()
        pause_s = 0.0
        if ctype == "PAUSE":
            try:
                pause_s = max(0.05, min(1.5, float(cval)))
            except ValueError:
                pause_s = 0.25
        cues.append({
            "cue_type": ctype,
            "value": cval,
            "char_offset": len(so_far),
            "pause_sec": pause_s,
        })
        last_idx = m.end()
    spoken_parts.append(tagged[last_idx:])
    spoken = re.sub(r"\s+", " ", "".join(spoken_parts)).strip()
    if not spoken and scene.get("spoken_text"):
        spoken = str(scene["spoken_text"]).strip()
    if not cues and isinstance(existing_cues, list) and existing_cues:
        cues = [dict(c) for c in existing_cues if isinstance(c, dict)]
    return tagged, spoken, cues


def split_by_pause_segments(tagged_text: str) -> list[tuple[str, float]]:
    """Split tagged text into (clean_spoken_chunk, pause_after_sec) pairs."""
    chunks: list[tuple[str, float]] = []
    cur = ""
    last = 0
    for m in INLINE_CUE_RE.finditer(tagged_text):
        cur += tagged_text[last : m.start()]
        ctype = m.group(1).upper()
        if ctype == "PAUSE":
            try:
                p_sec = max(0.05, min(1.5, float(m.group(2).strip())))
            except ValueError:
                p_sec = 0.25
            cleaned = re.sub(r"\s+", " ", cur).strip()
            if cleaned:
                chunks.append((cleaned, p_sec))
                cur = ""
        last = m.end()
    cur += tagged_text[last:]
    cleaned = re.sub(r"\s+", " ", cur).strip()
    if cleaned:
        chunks.append((cleaned, 0.0))
    return chunks


def proportional_word_fallback(narration: str, duration_sec: float) -> list[dict[str, Any]]:
    tokens = [t.strip() for t in narration.split() if t.strip()]
    if not tokens:
        return []
    usable = max(0.2, duration_sec - 0.1)
    step = usable / len(tokens)
    words: list[dict[str, Any]] = []
    for i, tok in enumerate(tokens):
        st = round(0.05 + i * step, 3)
        en = round(min(duration_sec, max(st + 0.02, 0.05 + (i + 1) * step - 0.01)), 3)
        words.append({"word": tok, "start": st, "end": en})
    return words


_HAS_RUBBERBAND_CACHE: bool | None = None


def ffmpeg_has_rubberband() -> bool:
    global _HAS_RUBBERBAND_CACHE
    if _HAS_RUBBERBAND_CACHE is not None:
        return _HAS_RUBBERBAND_CACHE
    try:
        out = subprocess.run(["ffmpeg", "-filters"], capture_output=True, text=True, timeout=10).stdout or ""
        _HAS_RUBBERBAND_CACHE = "rubberband" in out
    except Exception:
        _HAS_RUBBERBAND_CACHE = False
    return _HAS_RUBBERBAND_CACHE


def build_blended_kokoro_style(
    kokoro: Any,
    voice_blend: dict[str, float] | None,
    fallback_voice: str,
    available_voices: set[str],
    voices_bin_cache: dict[str, np.ndarray] | None = None,
) -> tuple[Any, str]:
    """Return (style_vector_or_voice_name, label) blending weighted Kokoro voice DNA vectors."""
    if not voice_blend or not isinstance(voice_blend, dict):
        return fallback_voice, fallback_voice

    valid_pairs: list[tuple[str, float]] = []
    for vid, w in voice_blend.items():
        v_key = str(vid).strip()
        try:
            wf = float(w)
        except Exception:
            continue
        if wf > 0.0 and v_key in available_voices:
            valid_pairs.append((v_key, wf))

    if not valid_pairs:
        return fallback_voice, fallback_voice
    if len(valid_pairs) == 1:
        return valid_pairs[0][0], valid_pairs[0][0]

    total_w = sum(w for _, w in valid_pairs)
    blended: np.ndarray | None = None
    label_parts: list[str] = []
    for v_key, wf in valid_pairs:
        norm_w = wf / total_w
        vec: np.ndarray | None = None
        if voices_bin_cache is not None and v_key in voices_bin_cache:
            vec = np.asarray(voices_bin_cache[v_key], dtype=np.float32)
        else:
            try:
                vec = np.asarray(kokoro.get_voice_style(v_key), dtype=np.float32)
            except Exception:
                vec = None
        if vec is None:
            continue
        blended = (vec * norm_w) if blended is None else (blended + vec * norm_w)
        label_parts.append(f"{v_key}:{norm_w:.2f}")

    if blended is None or not label_parts:
        return fallback_voice, fallback_voice
    return blended.astype(np.float32), "blend(" + "+".join(label_parts) + ")"


def apply_character_dsp(
    wav_path: Path,
    pitch_shift_semitones: float,
    dsp_eq: dict[str, Any],
    sample_rate: int = 24000,
    broadcast_rack: bool = True,
) -> tuple[np.ndarray, int]:
    """Apply formant-friendly pitch shift, emotion EQ, and punchy Shorts broadcast vocal rack via FFmpeg."""
    has_pitch = abs(float(pitch_shift_semitones)) >= 0.08
    highpass = max(85 if broadcast_rack else 20, int(dsp_eq.get("highpass_hz") or 85))
    lowpass = int(dsp_eq.get("lowpass_hz") or 0)
    presence = float(dsp_eq.get("presence_db") or (3.0 if broadcast_rack else 0.0))
    if broadcast_rack and presence < 2.2 and lowpass <= 0:
        presence = 3.0
    warmth = float(dsp_eq.get("warmth_db") or 0.0)
    gain_db = float(dsp_eq.get("gain_db") or 0.0)
    saturate = bool(dsp_eq.get("saturate"))

    filters: list[str] = []
    if has_pitch:
        factor = 2.0 ** (float(pitch_shift_semitones) / 12.0)
        if ffmpeg_has_rubberband():
            filters.append(f"rubberband=pitch={factor:.4f}:formant=preserved:transients=crisp")
        else:
            inv = max(0.5, min(2.0, 1.0 / factor))
            filters.append(f"asetrate={int(round(sample_rate * factor))}")
            filters.append(f"aresample={sample_rate}")
            filters.append(f"atempo={inv:.4f}")
    if highpass > 20:
        filters.append(f"highpass=f={highpass}")
    if lowpass > 500:
        filters.append(f"lowpass=f={lowpass}")
    if abs(warmth) >= 0.2:
        filters.append(f"equalizer=f=220:t=q:w=1.0:g={warmth:.2f}")
    if abs(presence) >= 0.2:
        filters.append(f"equalizer=f=3200:t=q:w=1.2:g={presence:.2f}")
    if broadcast_rack:
        filters.append("acompressor=threshold=-18dB:ratio=3:attack=5:release=60:makeup=3")
    if abs(gain_db) >= 0.2:
        filters.append(f"volume={gain_db:+.2f}dB")
    if saturate:
        filters.append("asoftclip=type=tanh:param=1.20")

    tmp_out = wav_path.with_suffix(".dsp.wav")
    try:
        subprocess.run(
            [
                "ffmpeg", "-y", "-nostdin", "-loglevel", "error",
                "-i", str(wav_path),
                "-af", ",".join(filters),
                "-ar", str(sample_rate), "-ac", "1",
                str(tmp_out),
            ],
            check=True,
            capture_output=True,
        )
        data, sr = sf.read(str(tmp_out), dtype="float32")
        tmp_out.unlink(missing_ok=True)
        return np.asarray(data, dtype=np.float32).reshape(-1), int(sr)
    except Exception:
        tmp_out.unlink(missing_ok=True)
        # Retry without rubberband in case build lacks librubberband at runtime
        try:
            fb_filters: list[str] = []
            if has_pitch:
                factor = 2.0 ** (float(pitch_shift_semitones) / 12.0)
                inv = max(0.5, min(2.0, 1.0 / factor))
                fb_filters.extend([
                    f"asetrate={int(round(sample_rate * factor))}",
                    f"aresample={sample_rate}",
                    f"atempo={inv:.4f}",
                ])
            fb_filters.append(f"highpass=f={highpass}")
            if abs(presence) >= 0.2:
                fb_filters.append(f"equalizer=f=3200:t=q:w=1.2:g={presence:.2f}")
            if broadcast_rack:
                fb_filters.append("acompressor=threshold=-18dB:ratio=3:attack=5:release=60:makeup=3")
            subprocess.run(
                [
                    "ffmpeg", "-y", "-nostdin", "-loglevel", "error",
                    "-i", str(wav_path),
                    "-af", ",".join(fb_filters),
                    "-ar", str(sample_rate), "-ac", "1",
                    str(tmp_out),
                ],
                check=True,
                capture_output=True,
            )
            data, sr = sf.read(str(tmp_out), dtype="float32")
            tmp_out.unlink(missing_ok=True)
            return np.asarray(data, dtype=np.float32).reshape(-1), int(sr)
        except Exception:
            tmp_out.unlink(missing_ok=True)
            data, sr = sf.read(str(wav_path), dtype="float32")
            return np.asarray(data, dtype=np.float32).reshape(-1), int(sr)


def synthesize_edge_tts_chunk(
    text: str,
    edge_voice: str,
    speed: float,
    out_wav: Path,
    pitch_hz_shift_st: float = 0.0,
) -> bool:
    """Synthesize a line chunk via edge-tts with expressive rate & pitch (online). Returns False offline."""
    try:
        import asyncio
        import edge_tts  # type: ignore
    except Exception:
        return False

    tmp_mp3 = out_wav.with_suffix(".edge.mp3")
    rate_pct = max(-35, min(45, int(round((float(speed) - 1.0) * 100))))
    rate_str = f"{rate_pct:+d}%"
    pitch_hz = max(-28, min(32, int(round(float(pitch_hz_shift_st) * 7.5))))
    pitch_str = f"{pitch_hz:+d}Hz"

    async def _run() -> None:
        comm = edge_tts.Communicate(text=text, voice=edge_voice, rate=rate_str, pitch=pitch_str)
        await comm.save(str(tmp_mp3))

    try:
        asyncio.run(_run())
        if not tmp_mp3.exists() or tmp_mp3.stat().st_size < 100:
            return False
        subprocess.run(
            [
                "ffmpeg", "-y", "-nostdin", "-loglevel", "error",
                "-i", str(tmp_mp3),
                "-ar", "24000", "-ac", "1",
                str(out_wav),
            ],
            check=True,
            capture_output=True,
        )
        tmp_mp3.unlink(missing_ok=True)
        return out_wav.exists() and out_wav.stat().st_size > 100
    except Exception:
        tmp_mp3.unlink(missing_ok=True)
        return False


def _token_similarity(expected_text: str, transcribed_words: list[dict[str, Any]]) -> float:
    """Compute Jaccard/prefix similarity between expected spoken tokens and Whisper tokens (Hinglish drift guard)."""
    exp_toks = [re.sub(r"[^a-z0-9]", "", t.lower()) for t in expected_text.split()]
    exp_toks = [t for t in exp_toks if len(t) >= 2]
    got_toks = [re.sub(r"[^a-z0-9]", "", str(w.get("word") or "").lower()) for w in transcribed_words]
    got_toks = [t for t in got_toks if len(t) >= 2]
    if not exp_toks:
        return 1.0
    if not got_toks:
        return 0.0
    # Devanagari output for Latin Hinglish text naturally produces low ASCII token overlap
    matches = 0
    got_set = set(got_toks)
    for et in exp_toks:
        if et in got_set or any(gt.startswith(et[:3]) or et.startswith(gt[:3]) for gt in got_set if len(gt) >= 3 and len(et) >= 3):
            matches += 1
    return matches / float(len(exp_toks))


def rms_energy_word_fallback(narration: str, wav_path: Path, duration_sec: float) -> list[dict[str, Any]]:
    """Map spoken_text words proportionally by syllable/char weight across active speech RMS energy window."""
    tokens = [t.strip() for t in narration.split() if t.strip()]
    if not tokens:
        return []
    start_s = 0.04
    end_s = max(start_s + 0.2, duration_sec - 0.12)
    try:
        samples, sr = sf.read(str(wav_path), dtype="float32")
        arr = np.asarray(samples, dtype=np.float32).reshape(-1)
        hop = max(1, int(sr * 0.02))
        n_win = max(1, len(arr) // hop)
        rms = np.array([float(np.sqrt(np.mean(arr[i * hop : (i + 1) * hop] ** 2) + 1e-12)) for i in range(n_win)])
        thresh = max(0.01, float(np.percentile(rms, 90)) * 0.12)
        active = np.where(rms >= thresh)[0]
        if active.size >= 2:
            start_s = round(max(0.0, active[0] * 0.02), 3)
            end_s = round(min(duration_sec, max(start_s + 0.2, (active[-1] + 1) * 0.02)), 3)
    except Exception:
        pass

    weights = [max(1.0, float(len(re.sub(r"[^\w\u0900-\u097F]", "", tok)))) for tok in tokens]
    total_w = sum(weights) or 1.0
    span = max(0.2, end_s - start_s)
    cursor = start_s
    words: list[dict[str, Any]] = []
    for tok, wt in zip(tokens, weights):
        dur_w = span * (wt / total_w)
        st = round(cursor, 3)
        en = round(min(duration_sec, max(st + 0.02, cursor + dur_w)), 3)
        words.append({"word": tok, "start": st, "end": en})
        cursor += dur_w
    return words


def align_scene_audio(
    whisper_model: Any,
    wav_path: Path,
    narration: str,
    duration_sec: float,
    lang: str = "en",
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    audio_16k = load_audio_16k(wav_path)
    kw: dict[str, Any] = {"word_timestamps": True}
    if lang == "hi":
        kw["language"] = "hi"
    elif lang == "en":
        kw["language"] = "en"
    segments_iter, _ = whisper_model.transcribe(audio_16k, **kw)
    segments: list[dict[str, Any]] = []
    words: list[dict[str, Any]] = []

    for seg in segments_iter:
        seg_text = (seg.text or "").strip()
        seg_start = round(max(0.0, min(float(seg.start), duration_sec)), 3)
        seg_end = round(max(seg_start, min(float(seg.end), duration_sec)), 3)
        if seg_text:
            segments.append({"text": seg_text, "start": seg_start, "end": seg_end})
        if seg.words:
            for w in seg.words:
                token = (w.word or "").strip()
                if not token:
                    continue
                w_start = round(max(0.0, min(float(w.start), duration_sec)), 3)
                w_end = round(max(w_start, min(float(w.end), duration_sec)), 3)
                if w_end <= w_start and w_start + 0.01 <= duration_sec:
                    w_end = round(w_start + 0.01, 3)
                words.append({"word": token, "start": w_start, "end": w_end})

    # Hinglish drift protection: if Whisper outputs Devanagari or diverges from spoken_text,
    # fall back to exact RMS-energy syllable-weighted alignment preserving original spoken_text.
    if lang == "hinglish":
        sim = _token_similarity(narration, words)
        if sim < 0.5:
            words = rms_energy_word_fallback(narration, wav_path, duration_sec)
            segments = [{"text": narration.strip(), "start": words[0]["start"] if words else 0.0, "end": words[-1]["end"] if words else duration_sec}]
    elif lang == "hi" and not words:
        words = rms_energy_word_fallback(narration, wav_path, duration_sec)

    if not words and narration.strip():
        words = rms_energy_word_fallback(narration, wav_path, duration_sec)
    if not segments and narration.strip():
        segments = [{
            "text": narration.strip(),
            "start": words[0]["start"] if words else 0.0,
            "end": words[-1]["end"] if words else duration_sec,
        }]
    return words, segments


def map_inline_cues_to_time(
    cues: list[dict[str, Any]],
    spoken_text: str,
    words: list[dict[str, Any]],
    duration_sec: float,
    global_offset_sec: float,
    fps: int = VIDEO_FPS,
) -> list[dict[str, Any]]:
    total_chars = max(1, len(spoken_text))
    # Build cumulative char positions per aligned word
    word_spans: list[tuple[int, int, float]] = []
    cursor = 0
    for w in words:
        tok = str(w.get("word") or "")
        wlen = max(1, len(tok))
        word_spans.append((cursor, cursor + wlen, float(w.get("start", 0.0))))
        cursor += wlen + 1

    mapped: list[dict[str, Any]] = []
    for cue in cues:
        coff = int(cue.get("char_offset", 0))
        local_t: float
        if word_spans:
            scaled = int(round((coff / total_chars) * max(1, cursor)))
            best = min(word_spans, key=lambda ws: abs(ws[0] - scaled))
            local_t = max(0.0, min(duration_sec, best[2]))
        else:
            local_t = round((coff / total_chars) * duration_sec, 3)
        global_t = round(global_offset_sec + local_t, 3)
        mapped.append({
            "cue_type": str(cue.get("cue_type", "ACTION")).upper(),
            "value": str(cue.get("value", "")),
            "char_offset": coff,
            "pause_sec": float(cue.get("pause_sec", 0.0)),
            "trigger_time_s": round(local_t, 3),
            "trigger_frame": int(round(local_t * fps)),
            "global_time_s": global_t,
            "global_frame": int(round(global_t * fps)),
        })
    return mapped


def word_to_preston_blair_visemes(word: str, start_s: float, end_s: float) -> list[dict[str, Any]]:
    """Map Latin (EN/Hinglish) AND Devanagari (Hindi) graphemes to Preston Blair visemes with 50 ms lead."""
    raw = str(word or "").strip()
    if not raw:
        return []
    seq: list[str] = []

    # Check Devanagari Unicode range (\u0900-\u097F)
    if any("\u0900" <= ch <= "\u097F" for ch in raw):
        for ch in raw:
            if ch in ("अ", "आ", "ा"):
                seq.append("AI")
            elif ch in ("इ", "ई", "ि", "ी", "ए", "े", "ऐ", "ै"):
                seq.append("E")
            elif ch in ("ओ", "औ", "ो", "ौ"):
                seq.append("O")
            elif ch in ("उ", "ऊ", "ु", "ू"):
                seq.append("U")
            elif ch in ("प", "ब", "भ", "म"):
                seq.append("MBP")
            elif ch in ("व", "फ"):
                seq.append("FV")
            elif ch in ("ल", "र", "न", "त", "द", "ट", "ड"):
                seq.append("L")
    else:
        clean = re.sub(r"[^a-z]", "", raw.lower())
        i = 0
        while i < len(clean):
            dig = clean[i : i + 2]
            ch = clean[i]
            if dig in ("oo", "ou", "ow"):
                seq.append("U")
                i += 2
                continue
            if dig in ("ee", "ea", "ie", "ey"):
                seq.append("E")
                i += 2
                continue
            if dig in ("ph",):
                seq.append("FV")
                i += 2
                continue
            if dig in ("th", "sh", "ch"):
                seq.append("L")
                i += 2
                continue
            if ch in ("m", "b", "p"):
                seq.append("MBP")
            elif ch in ("f", "v"):
                seq.append("FV")
            elif ch in ("w", "q"):
                seq.append("WQ")
            elif ch in ("o",):
                seq.append("O")
            elif ch in ("u",):
                seq.append("U")
            elif ch in ("e", "i", "y"):
                seq.append("E")
            elif ch in ("a",):
                seq.append("AI")
            elif ch in ("l", "r", "n", "d", "t"):
                seq.append("L")
            i += 1
    if not seq:
        seq = ["Rest"]
    dedup = [seq[0]]
    for v in seq[1:]:
        if v != dedup[-1]:
            dedup.append(v)
    dedup = dedup[:5]

    dur = max(0.04, end_s - start_s)
    step = dur / len(dedup)
    out: list[dict[str, Any]] = []
    for k, v in enumerate(dedup):
        st = max(0.0, start_s - VISEME_LEAD_SEC + k * step)
        en = max(st + 0.02, start_s - VISEME_LEAD_SEC + (k + 1) * step)
        out.append({"viseme": v, "start": round(st, 3), "end": round(en, 3)})
    return out


def extract_prosody_frames(
    samples: np.ndarray,
    sample_rate: int,
    fps: int = VIDEO_FPS,
    global_frame_offset: int = 0,
) -> list[dict[str, Any]]:
    """Compute 24fps acoustic prosody track: rms (0..1), pitch_norm (0..1), is_emphasis, is_pause."""
    arr = np.asarray(samples, dtype=np.float32).reshape(-1)
    hop = max(1, int(round(sample_rate / fps)))
    n_frames = max(1, int(np.ceil(len(arr) / hop)))

    rms_raw = np.zeros(n_frames, dtype=np.float32)
    pitch_raw = np.zeros(n_frames, dtype=np.float32)

    min_lag = max(1, int(sample_rate / 360.0))  # 360 Hz max
    max_lag = max(min_lag + 2, int(sample_rate / 75.0))  # 75 Hz min

    for f_idx in range(n_frames):
        s0 = f_idx * hop
        s1 = min(len(arr), s0 + max(hop * 2, int(sample_rate * 0.04)))
        win = arr[s0:s1]
        if len(win) < 16:
            continue
        rms_raw[f_idx] = float(np.sqrt(np.mean(win * win) + 1e-12))
        if rms_raw[f_idx] > 0.015 and len(win) > max_lag + 4:
            # Fast autocorrelation F0 estimate on CPU
            w_zm = win - np.mean(win)
            corr = np.correlate(w_zm, w_zm, mode="full")[len(w_zm) - 1 :]
            seg = corr[min_lag:max_lag]
            if seg.size > 0 and corr[0] > 1e-8:
                peak_idx = int(np.argmax(seg))
                if seg[peak_idx] > 0.28 * corr[0]:
                    f0 = sample_rate / float(min_lag + peak_idx)
                    pitch_raw[f_idx] = f0

    rms_max = float(np.percentile(rms_raw, 98)) if rms_raw.size > 0 else 1.0
    rms_max = max(rms_max, 1e-4)
    rms_norm = np.clip(rms_raw / rms_max, 0.0, 1.0)

    voiced = pitch_raw[pitch_raw > 0]
    if voiced.size >= 4:
        p_lo, p_hi = float(np.percentile(voiced, 10)), float(np.percentile(voiced, 95))
        p_span = max(20.0, p_hi - p_lo)
        pitch_norm = np.where(pitch_raw > 0, np.clip((pitch_raw - p_lo) / p_span, 0.0, 1.0), 0.0)
    else:
        pitch_norm = np.zeros(n_frames, dtype=np.float32)

    # Emphasis peak detection (uses scipy when installed)
    emphasis = np.zeros(n_frames, dtype=bool)
    if HAS_SCIPY and n_frames >= 6:
        peaks, _ = find_peaks(rms_norm, height=0.62, distance=max(3, int(fps * 0.22)))
        emphasis[peaks] = True
    else:
        for i in range(1, n_frames - 1):
            if rms_norm[i] >= 0.65 and rms_norm[i] >= rms_norm[i - 1] and rms_norm[i] >= rms_norm[i + 1]:
                emphasis[i] = True

    # Pause detection: silence > 220ms (~6 frames at 24fps)
    silent = rms_norm < 0.08
    min_pause_frames = max(3, int(round(0.22 * fps)))
    is_pause = np.zeros(n_frames, dtype=bool)
    run = 0
    for i in range(n_frames):
        if silent[i]:
            run += 1
        else:
            if run >= min_pause_frames:
                is_pause[i - run : i] = True
            run = 0
    if run >= min_pause_frames:
        is_pause[n_frames - run : n_frames] = True

    return [
        {
            "frame": global_frame_offset + i,
            "local_frame": i,
            "rms": round(float(rms_norm[i]), 3),
            "pitch_norm": round(float(pitch_norm[i]), 3),
            "is_emphasis": bool(emphasis[i]),
            "is_pause": bool(is_pause[i]),
        }
        for i in range(n_frames)
    ]


def pad_to_exact_ms_with_tail(samples: np.ndarray, sample_rate: int, tail_sec: float = SCENE_TAIL_PAUSE_SEC) -> np.ndarray:
    arr = np.asarray(samples, dtype=np.float32).reshape(-1)
    arr = np.clip(arr, -1.0, 1.0)
    tail_samples = int(round(max(0.0, tail_sec) * sample_rate))
    if tail_samples > 0:
        arr = np.concatenate([arr, np.zeros(tail_samples, dtype=np.float32)])
    ms_unit = max(1, sample_rate // 1000)
    rem = len(arr) % ms_unit
    if rem != 0:
        arr = np.concatenate([arr, np.zeros(ms_unit - rem, dtype=np.float32)])
    return arr


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Step B: Generate multi-voice Kokoro ONNX voiceover WAVs, visemes, cues & 24fps prosody."
    )
    parser.add_argument("--video-id", required=True, help="Video ID matching scripts/{video_id}.json")
    parser.add_argument("--voice", default="am_michael", help="Kokoro lead voice ID (default: am_michael)")
    parser.add_argument("--speed", type=float, default=1.0, help="Speech speed multiplier (default: 1.0)")
    parser.add_argument("--lang", default=None, help="Language code: en, hi, hinglish (or legacy en-us/en-gb)")
    parser.add_argument("--tts-backend", default="auto", choices=["auto", "kokoro", "edge"], help="TTS backend: auto, kokoro, edge (default: auto)")
    parser.add_argument("--niche-pack", default=None, help="Niche pack ID for cast voice overrides")
    parser.add_argument("--whisper-model", default=None, help="faster-whisper model size (auto: base.en for en, base for hi/hinglish)")
    parser.add_argument("--allow-flagged", action="store_true", help="Proceed even if claims are flagged for human review")
    parser.add_argument("--skip-align", action="store_true", help="Skip faster-whisper word alignment")
    parser.add_argument("--root", default=str(REPO_ROOT), help="Workspace root directory (default: repository root)")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    script_path = root / "scripts" / f"{args.video_id}.json"
    if not script_path.exists():
        print(f"Script file not found: {script_path}", file=sys.stderr)
        return 1

    try:
        script_data = json.loads(script_path.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"Invalid JSON in {script_path}: {exc}", file=sys.stderr)
        return 1

    scenes = script_data.get("scenes")
    if not isinstance(scenes, list) or len(scenes) == 0:
        print(f"No scenes found in {script_path}", file=sys.stderr)
        return 1

    requires_review, flagged = collect_flagged_scenes(script_data)
    if requires_review:
        print_flagged_report(script_data, flagged)
        if not args.allow_flagged:
            print(
                "HALTED: Script contains flagged/unverified claims requiring human review. "
                "Re-run with --allow-flagged after human verification to proceed.",
                file=sys.stderr,
            )
            print(json.dumps({"status": "halted_requires_human_review", "video_id": args.video_id, "flagged_scenes": flagged}, indent=2))
            return 2

    raw_lang = str(args.lang or script_data.get("lang") or "en").strip().lower()
    if raw_lang in ("en-us", "en-gb", "en"):
        norm_lang = "en"
        kokoro_lang = raw_lang if raw_lang in ("en-us", "en-gb") else "en-us"
    elif raw_lang == "hi":
        norm_lang = "hi"
        kokoro_lang = "hi"
    elif raw_lang == "hinglish":
        norm_lang = "hinglish"
        kokoro_lang = "en-us"
    else:
        norm_lang = "en"
        kokoro_lang = "en-us"

    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    pack_data = None
    try:
        from niche_loader import get_character_voice_profile, load_niche_pack
        pack_data = load_niche_pack(args.niche_pack or script_data.get("niche_pack"), root=root)
    except Exception:
        get_character_voice_profile = None  # type: ignore

    if not MODEL_PATH.exists() or not VOICES_PATH.exists():
        print(f"Missing Kokoro model files at {MODEL_PATH} / {VOICES_PATH}", file=sys.stderr)
        return 1

    kokoro = Kokoro(str(MODEL_PATH), str(VOICES_PATH))
    available_voices = set(kokoro.get_voices())
    voices_bin_cache: dict[str, np.ndarray] = {}
    try:
        loaded_vb = np.load(str(VOICES_PATH))
        for k in loaded_vb.files:
            voices_bin_cache[str(k)] = np.asarray(loaded_vb[k], dtype=np.float32)
    except Exception:
        voices_bin_cache = {}
    if args.voice not in available_voices:
        print(f"Unknown Kokoro voice '{args.voice}'. Available voices: {sorted(available_voices)}", file=sys.stderr)
        return 1

    from lipsync_rhubarb import analyze_line_lipsync, build_episode_lipsync_tracks

    whisper_model_name = args.whisper_model or ("base.en" if norm_lang == "en" else "base")
    whisper_model = None
    if not args.skip_align:
        from faster_whisper import WhisperModel
        whisper_model = WhisperModel(whisper_model_name, device="cpu", compute_type="int8")

    audio_dir = root / "audio" / args.video_id
    audio_dir.mkdir(parents=True, exist_ok=True)

    timeline_offset = 0.0
    global_frame_cursor = 0
    sample_rate_seen = 24000
    scene_records: list[dict[str, Any]] = []
    prosody_scenes: dict[str, list[dict[str, Any]]] = {}
    prosody_all_frames: list[dict[str, Any]] = []
    voices_used: set[str] = set()
    backends_used: set[str] = set()
    known_char_ids: set[str] = set()

    for idx, scene in enumerate(scenes, start=1):
        scene_id = str(scene.get("scene_id") or f"scene_{idx}").strip()
        scene_number = parse_scene_number(scene, idx)
        tagged_text, spoken_text, raw_cues = parse_scene_text_and_cues(scene)
        speaker_raw = str(scene.get("speaker_id") or scene.get("speaker") or "lead").strip().lower()
        char_prof = (
            get_character_voice_profile(speaker_raw, norm_lang, pack_data, root=root)
            if get_character_voice_profile
            else {"cast_id": speaker_raw, "kokoro_voice": args.voice, "voice_blend": {}, "edge_voice": "en-IN-PrabhatNeural", "speed": args.speed, "pitch_shift_semitones": 0.0, "dsp_eq_presets": {}}
        )
        canonical_speaker_id = str(char_prof.get("cast_id") or speaker_raw).strip().lower()
        listener_raw = str(scene.get("listener_id") or "").strip().lower()
        if listener_raw and get_character_voice_profile:
            l_prof = get_character_voice_profile(listener_raw, norm_lang, pack_data, root=root)
            canonical_listener_id = str(l_prof.get("cast_id") or listener_raw).strip().lower()
        else:
            canonical_listener_id = listener_raw
        known_char_ids.add(canonical_speaker_id)
        if canonical_listener_id:
            known_char_ids.add(canonical_listener_id)

        is_silent_beat = not spoken_text
        if is_silent_beat:
            sil_dur = max(0.8, min(5.0, float(scene.get("estimated_duration_sec") or scene.get("dead_silence_s") or 2.2)))
            sample_rate_seen = 24000
            padded_samples = np.zeros(int(round(sil_dur * sample_rate_seen)), dtype=np.float32)
            wav_path = audio_dir / f"{scene_id}.wav"
            sf.write(str(wav_path), padded_samples, sample_rate_seen, subtype="PCM_16")
            duration_sec = measure_wav_duration(wav_path)
            start_sec = round(timeline_offset, 3)
            end_sec = round(timeline_offset + duration_sec, 3)
            timeline_offset = end_sec
            rel_wav_path = f"audio/{args.video_id}/{scene_id}.wav"
            per_scene_payload = {
                "video_id": args.video_id,
                "scene_id": scene_id,
                "scene_number": scene_number,
                "lang": norm_lang,
                "tts_backend": "silence",
                "speaker": speaker_raw,
                "speaker_id": canonical_speaker_id,
                "listener_id": canonical_listener_id,
                "voice": "silence",
                "speed": 1.0,
                "pitch_shift_semitones": 0.0,
                "sample_rate": sample_rate_seen,
                "wav_path": rel_wav_path,
                "start_sec": start_sec,
                "end_sec": end_sec,
                "duration_sec": duration_sec,
                "narration": "",
                "tagged_text": tagged_text,
                "inline_cues": [],
                "visemes": [],
                "lipsync_engine": "silence",
                "rhubarb_cues": [{"start": 0.0, "end": round(duration_sec, 4), "value": "X"}],
                "alignment_skipped": True,
                "segments": [],
                "words": [],
            }
            (audio_dir / f"{scene_id}.timestamps.json").write_text(json.dumps(per_scene_payload, indent=2) + "\n", encoding="utf-8")
            scene_records.append({
                "scene_id": scene_id,
                "scene_number": scene_number,
                "lang": norm_lang,
                "tts_backend": "silence",
                "speaker": speaker_raw,
                "speaker_id": canonical_speaker_id,
                "listener_id": canonical_listener_id,
                "voice": "silence",
                "wav_path": rel_wav_path,
                "start_sec": start_sec,
                "end_sec": end_sec,
                "duration_sec": duration_sec,
                "narration": "",
                "inline_cues": [],
                "visemes": [],
                "lipsync_engine": "silence",
                "rhubarb_cues": [{"start": 0.0, "end": round(duration_sec, 4), "value": "X"}],
                "segments": [],
                "words": [],
            })
            prosody_scenes[scene_id] = [
                {"frame": fi, "rms": 0.0, "pitch_norm": 0.0, "is_emphasis": False, "is_pause": True}
                for fi in range(max(1, int(math.ceil(duration_sec * VIDEO_FPS))))
            ]
            prosody_all_frames.extend(prosody_scenes[scene_id])
            continue

        speaker = speaker_raw
        scene_kokoro_voice = str(char_prof.get("kokoro_voice") or args.voice)
        if scene_kokoro_voice not in available_voices:
            scene_kokoro_voice = resolve_voice_for_scene(scene, args.voice, available_voices)
        voice_blend = dict(char_prof.get("voice_blend") or {}) if norm_lang == "en" else {}
        blended_style, blended_label = build_blended_kokoro_style(
            kokoro, voice_blend, scene_kokoro_voice, available_voices, voices_bin_cache=voices_bin_cache
        )
        edge_voice = str(char_prof.get("edge_voice") or ("hi-IN-MadhurNeural" if norm_lang == "hi" else "en-IN-PrabhatNeural"))
        char_speed = float(char_prof.get("speed") or args.speed) * float(args.speed)
        pitch_shift = float(char_prof.get("pitch_shift_semitones") or 0.0)
        dsp_eq = dict(char_prof.get("dsp_eq_presets") or {})

        vocal_emo = str(scene.get("vocal_emotion") or "").strip().lower()
        if vocal_emo == "sleepy_mumble":
            char_speed *= 0.86
            pitch_shift -= 1.2
            dsp_eq["lowpass_hz"] = 3400
            dsp_eq["gain_db"] = float(dsp_eq.get("gain_db") or 0.0) - 1.5
        elif vocal_emo == "shocked_yelp":
            char_speed *= 1.18
            pitch_shift += 2.2
            dsp_eq["presence_db"] = float(dsp_eq.get("presence_db") or 0.0) + 4.0
            dsp_eq["gain_db"] = float(dsp_eq.get("gain_db") or 0.0) + 2.5
            dsp_eq["saturate"] = True
        elif vocal_emo in ("frantic_panic", "angry_shout"):
            char_speed *= 1.16
            pitch_shift += 1.8
            dsp_eq["presence_db"] = float(dsp_eq.get("presence_db") or 0.0) + 3.5
            dsp_eq["gain_db"] = float(dsp_eq.get("gain_db") or 0.0) + 2.5
            dsp_eq["saturate"] = True
        elif vocal_emo == "whisper_sneak":
            char_speed *= 0.94
            dsp_eq["highpass_hz"] = max(int(dsp_eq.get("highpass_hz") or 85), 240)
            dsp_eq["gain_db"] = float(dsp_eq.get("gain_db") or 0.0) - 2.5
        elif vocal_emo == "sarcastic_deadpan":
            char_speed *= 0.97
            pitch_shift -= 0.5
        elif vocal_emo == "smug_casual":
            char_speed *= 1.08
            pitch_shift += 0.8

        use_edge = (args.tts_backend == "edge") or (args.tts_backend == "auto" and norm_lang == "hinglish")
        chunks = split_by_pause_segments(tagged_text) or [(spoken_text, 0.0)]
        wave_parts: list[np.ndarray] = []
        used_voice_label = blended_label
        used_backend = "kokoro"

        for ci, (chunk_text, pause_after) in enumerate(chunks):
            # Short-sentence punchline cadence padding (<=4 words) so 2-word punchlines finish cleanly
            word_count = len([w for w in chunk_text.split() if w.strip()])
            tts_text = chunk_text
            is_short_punch = word_count <= 4
            if is_short_punch and not tts_text.endswith((".", "!", "?", "...")):
                tts_text = tts_text + "!"

            chunk_samples: np.ndarray | None = None
            chunk_sr = 24000
            if use_edge:
                tmp_ewav = audio_dir / f"{scene_id}.chunk_{ci}.wav"
                if synthesize_edge_tts_chunk(tts_text, edge_voice, char_speed, tmp_ewav, pitch_hz_shift_st=pitch_shift):
                    data_e, sr_e = sf.read(str(tmp_ewav), dtype="float32")
                    chunk_samples = np.asarray(data_e, dtype=np.float32).reshape(-1)
                    chunk_sr = int(sr_e)
                    used_voice_label = edge_voice
                    used_backend = "edge-tts"
                    tmp_ewav.unlink(missing_ok=True)
                else:
                    tmp_ewav.unlink(missing_ok=True)
            if chunk_samples is None:
                k_lang = "hi" if (norm_lang == "hi" and scene_kokoro_voice.startswith("h")) else ("en-gb" if scene_kokoro_voice.startswith("b") else kokoro_lang)
                voice_arg: Any = blended_style
                lbl_arg = blended_label
                # Guard: if Devanagari passed into English Kokoro voice, fall back cleanly to Hindi Kokoro voice
                if any("\u0900" <= ch <= "\u097F" for ch in tts_text) and not scene_kokoro_voice.startswith("h"):
                    for hv in ("hm_omega", "hm_psi", "hf_alpha", "hf_beta"):
                        if hv in available_voices:
                            scene_kokoro_voice = hv
                            voice_arg = hv
                            lbl_arg = hv
                            k_lang = "hi"
                            break
                try:
                    samples, sample_rate = kokoro.create(tts_text, voice=voice_arg, speed=char_speed, lang=k_lang)
                except Exception:
                    try:
                        samples, sample_rate = kokoro.create(tts_text, voice=scene_kokoro_voice, speed=char_speed, lang=k_lang)
                        lbl_arg = scene_kokoro_voice
                    except Exception:
                        samples, sample_rate = kokoro.create(tts_text, voice=args.voice, speed=args.speed, lang="en-us")
                        lbl_arg = args.voice
                chunk_samples = np.asarray(samples, dtype=np.float32).reshape(-1)
                chunk_sr = int(sample_rate)
                used_voice_label = lbl_arg
                used_backend = "kokoro"

            sample_rate_seen = chunk_sr
            wave_parts.append(chunk_samples)
            if is_short_punch:
                # Extra breathing room after snappy 2-4 word punchlines so they never sound clipped
                wave_parts.append(np.zeros(int(round(0.24 * sample_rate_seen)), dtype=np.float32))
            if pause_after > 0.0:
                wave_parts.append(np.zeros(int(round(pause_after * sample_rate_seen)), dtype=np.float32))

        voices_used.add(used_voice_label)
        backends_used.add(used_backend)
        merged = np.concatenate(wave_parts) if wave_parts else np.zeros(sample_rate_seen // 2, dtype=np.float32)

        raw_wav_path = audio_dir / f"{scene_id}.raw.wav"
        sf.write(str(raw_wav_path), np.clip(merged, -1.0, 1.0), sample_rate_seen, subtype="PCM_16")
        dsp_samples, sample_rate_seen = apply_character_dsp(
            raw_wav_path,
            pitch_shift,
            dsp_eq,
            sample_rate_seen,
            broadcast_rack=True,
        )
        raw_wav_path.unlink(missing_ok=True)
        padded_samples = pad_to_exact_ms_with_tail(dsp_samples, sample_rate_seen)

        wav_path = audio_dir / f"{scene_id}.wav"
        sf.write(str(wav_path), padded_samples, sample_rate_seen, subtype="PCM_16")

        # Run frame-accurate Rhubarb Lip Sync on this exact individual speaker line WAV before stitching!
        rhubarb_cues, lipsync_engine = analyze_line_lipsync(wav_path, spoken_text, lang=norm_lang, auto_download=True)

        duration_sec = measure_wav_duration(wav_path)
        start_sec = round(timeline_offset, 3)
        end_sec = round(timeline_offset + duration_sec, 3)
        timeline_offset = end_sec

        if whisper_model is not None:
            local_words, local_segments = align_scene_audio(whisper_model, wav_path, spoken_text, duration_sec, lang=norm_lang)
        else:
            local_words = rms_energy_word_fallback(spoken_text, wav_path, duration_sec)
            local_segments = [{"text": spoken_text, "start": 0.0, "end": duration_sec}]

        mapped_cues = map_inline_cues_to_time(raw_cues, spoken_text, local_words, duration_sec, start_sec, VIDEO_FPS)
        visemes: list[dict[str, Any]] = []
        for w in local_words:
            visemes.extend(word_to_preston_blair_visemes(w["word"], w["start"], w["end"]))

        scene_prosody = extract_prosody_frames(padded_samples, sample_rate_seen, VIDEO_FPS, global_frame_cursor)
        global_frame_cursor += len(scene_prosody)
        prosody_scenes[scene_id] = scene_prosody
        prosody_all_frames.extend(scene_prosody)

        rel_wav_path = f"audio/{args.video_id}/{scene_id}.wav"
        per_scene_payload = {
            "video_id": args.video_id,
            "scene_id": scene_id,
            "scene_number": scene_number,
            "lang": norm_lang,
            "tts_backend": used_backend,
            "speaker": speaker,
            "speaker_id": canonical_speaker_id,
            "listener_id": canonical_listener_id,
            "voice": used_voice_label,
            "speed": round(char_speed, 3),
            "pitch_shift_semitones": round(pitch_shift, 2),
            "sample_rate": sample_rate_seen,
            "wav_path": rel_wav_path,
            "start_sec": start_sec,
            "end_sec": end_sec,
            "duration_sec": duration_sec,
            "narration": spoken_text,
            "tagged_text": tagged_text,
            "inline_cues": mapped_cues,
            "visemes": visemes,
            "lipsync_engine": lipsync_engine,
            "rhubarb_cues": rhubarb_cues,
            "alignment_skipped": bool(args.skip_align),
            "segments": local_segments,
            "words": local_words,
        }
        (audio_dir / f"{scene_id}.timestamps.json").write_text(json.dumps(per_scene_payload, indent=2) + "\n", encoding="utf-8")

        aggregate_words = [
            {
                "word": w["word"],
                "start": w["start"],
                "end": w["end"],
                "global_start": round(start_sec + w["start"], 3),
                "global_end": round(start_sec + w["end"], 3),
            }
            for w in local_words
        ]
        aggregate_segments = [
            {
                "text": s["text"],
                "start": s["start"],
                "end": s["end"],
                "global_start": round(start_sec + s["start"], 3),
                "global_end": round(start_sec + s["end"], 3),
            }
            for s in local_segments
        ]

        scene_records.append({
            "scene_id": scene_id,
            "scene_number": scene_number,
            "lang": norm_lang,
            "tts_backend": used_backend,
            "speaker": speaker,
            "speaker_id": canonical_speaker_id,
            "listener_id": canonical_listener_id,
            "voice": used_voice_label,
            "wav_path": rel_wav_path,
            "start_sec": start_sec,
            "end_sec": end_sec,
            "duration_sec": duration_sec,
            "narration": spoken_text,
            "inline_cues": mapped_cues,
            "visemes": visemes,
            "lipsync_engine": lipsync_engine,
            "rhubarb_cues": rhubarb_cues,
            "segments": aggregate_segments,
            "words": aggregate_words,
        })

    # Export frame-accurate per-character Rhubarb lip-sync tracks (24fps, -0.042s lead, exclusive speaker!)
    lipsync_payload = build_episode_lipsync_tracks(
        scene_records,
        total_duration_s=timeline_offset,
        fps=VIDEO_FPS,
        visual_lead_s=0.042,
        known_characters=sorted(known_char_ids),
    )
    lipsync_path = audio_dir / "lipsync_tracks.json"
    lipsync_path.write_text(json.dumps(lipsync_payload, indent=2) + "\n", encoding="utf-8")

    prosody_path = audio_dir / "prosody.json"
    prosody_payload = {
        "video_id": args.video_id,
        "lang": norm_lang,
        "fps": VIDEO_FPS,
        "extractor": "scipy_numpy_cpu" if HAS_SCIPY else "numpy_cpu",
        "total_frames": len(prosody_all_frames),
        "total_duration_sec": round(timeline_offset, 3),
        "scenes": prosody_scenes,
    }
    prosody_path.write_text(json.dumps(prosody_payload) + "\n", encoding="utf-8")

    pause_windows: list[dict[str, Any]] = []
    for sr_rec in scene_records:
        for c in sr_rec.get("inline_cues") or []:
            if str(c.get("cue_type", "")).upper() == "PAUSE":
                p_start = float(c.get("global_time_s", sr_rec["start_sec"]))
                p_dur = max(0.25, min(0.45, float(c.get("pause_sec") or 0.30)))
                pause_windows.append({
                    "scene_id": sr_rec["scene_id"],
                    "start_s": round(p_start, 3),
                    "end_s": round(p_start + p_dur, 3),
                    "dur_s": round(p_dur, 3),
                })

    timestamps_payload = {
        "video_id": args.video_id,
        "lang": norm_lang,
        "tts_backends_used": sorted(backends_used),
        "whisper_model": whisper_model_name,
        "voice": args.voice,
        "voices_used": sorted(voices_used),
        "lipsync_engines_used": lipsync_payload.get("engines_used") or [],
        "lipsync_path": f"audio/{args.video_id}/lipsync_tracks.json",
        "speed": args.speed,
        "sample_rate": sample_rate_seen,
        "word_time_base": "scene_relative",
        "alignment_skipped": bool(args.skip_align),
        "prosody_path": f"audio/{args.video_id}/prosody.json",
        "pause_windows": pause_windows,
        "total_duration_sec": round(timeline_offset, 3),
        "scenes": scene_records,
    }
    timestamps_path = audio_dir / "timestamps.json"
    timestamps_path.write_text(json.dumps(timestamps_payload, indent=2) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                "video_id": args.video_id,
                "lang": norm_lang,
                "tts_backends_used": sorted(backends_used),
                "voices_used": sorted(voices_used),
                "lipsync_engines_used": lipsync_payload.get("engines_used") or [],
                "lipsync_unique_shapes": lipsync_payload.get("unique_shapes") or [],
                "lipsync_path": str(lipsync_path),
                "whisper_model": whisper_model_name,
                "scenes": len(scene_records),
                "total_duration_sec": timestamps_payload["total_duration_sec"],
                "prosody_frames": len(prosody_all_frames),
                "prosody_path": str(prosody_path),
                "timestamps_path": str(timestamps_path),
                "alignment_skipped": bool(args.skip_align),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
