#!/usr/bin/env python3
"""
Step B: Documentary Voiceover & Word-Level Alignment (Kokoro ONNX + faster-whisper).

Reads /scripts/{video_id}.json, enforces the human-review guardrail on
verification_summary.requires_human_review (halting unless --allow-flagged is passed),
synthesizes per-scene studio narration into /audio/{video_id}/{scene_id}.wav using
Kokoro ONNX, measures exact WAV duration via soundfile + ffprobe, aligns word/segment
timestamps with faster-whisper (16kHz PCM via ffmpeg), and writes:
  - /audio/{video_id}/timestamps.json
  - /audio/{video_id}/{scene_id}.timestamps.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_DIR = Path.home() / ".cache" / "kokoro-onnx"
MODEL_PATH = Path(os.environ.get("KOKORO_MODEL_PATH", DEFAULT_MODEL_DIR / "kokoro-v1.0.onnx"))
VOICES_PATH = Path(os.environ.get("KOKORO_VOICES_PATH", DEFAULT_MODEL_DIR / "voices-v1.0.bin"))

SCENE_TAIL_PAUSE_SEC = 0.24


def load_audio_16k(audio_path: Path) -> np.ndarray:
    """Decode any audio file to 16kHz mono float32 PCM via ffmpeg (matches tts-voiceover.py)."""
    proc = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-threads", "0",
            "-i", str(audio_path),
            "-f", "f32le",
            "-ac", "1",
            "-acodec", "pcm_f32le",
            "-ar", "16000",
            "-",
        ],
        check=True,
        capture_output=True,
    )
    return np.frombuffer(proc.stdout, dtype=np.float32)


def measure_wav_duration(wav_path: Path) -> float:
    """Measure exact WAV duration using soundfile and ffprobe."""
    info = sf.info(str(wav_path))
    sf_dur = info.frames / float(info.samplerate)
    try:
        proc = subprocess.run(
            [
                "ffprobe",
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(wav_path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        raw = proc.stdout.strip()
        if raw:
            ff_dur = float(raw)
            if ff_dur > 0:
                return round(ff_dur, 3)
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
    if m:
        return int(m.group(1))
    return fallback_idx


def collect_flagged_scenes(script_data: dict[str, Any]) -> tuple[bool, list[dict[str, Any]]]:
    vs = script_data.get("verification_summary") or {}
    scenes = script_data.get("scenes") or []
    flagged: list[dict[str, Any]] = []

    for idx, sc in enumerate(scenes, start=1):
        vflag = str(sc.get("verification_flag", "verified")).strip()
        if vflag != "verified":
            flagged.append({
                "scene_id": sc.get("scene_id") or f"scene_{idx}",
                "scene_number": parse_scene_number(sc, idx),
                "title": sc.get("title", ""),
                "verification_flag": vflag,
                "neutrality_status": sc.get("neutrality_status", "unknown"),
                "review_notes": sc.get("review_notes") or "Claim verification or neutrality requires human review.",
                "citations": sc.get("citations") or [],
            })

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
        for cit in item.get("citations") or []:
            if isinstance(cit, dict):
                lines.append(
                    f"    Claim: {cit.get('claim', '')} | Source: {cit.get('source', '')} "
                    f"| Date/Metric: {cit.get('date_or_metric', '')}"
                )
    lines.append("=" * 72)
    print("\n".join(lines), file=sys.stderr)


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


def align_scene_audio(
    whisper_model: Any,
    wav_path: Path,
    narration: str,
    duration_sec: float,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    audio_16k = load_audio_16k(wav_path)
    segments_iter, _ = whisper_model.transcribe(audio_16k, word_timestamps=True)

    segments: list[dict[str, Any]] = []
    words: list[dict[str, Any]] = []

    for seg in segments_iter:
        seg_text = (seg.text or "").strip()
        seg_start = round(max(0.0, min(float(seg.start), duration_sec)), 3)
        seg_end = round(max(seg_start, min(float(seg.end), duration_sec)), 3)
        if seg_text:
            segments.append({
                "text": seg_text,
                "start": seg_start,
                "end": seg_end,
            })
        if seg.words:
            for w in seg.words:
                token = (w.word or "").strip()
                if not token:
                    continue
                w_start = round(max(0.0, min(float(w.start), duration_sec)), 3)
                w_end = round(max(w_start, min(float(w.end), duration_sec)), 3)
                if w_end <= w_start and w_start + 0.01 <= duration_sec:
                    w_end = round(w_start + 0.01, 3)
                words.append({
                    "word": token,
                    "start": w_start,
                    "end": w_end,
                })

    if not words and narration.strip():
        words = proportional_word_fallback(narration, duration_sec)
    if not segments and narration.strip():
        segments = [{
            "text": narration.strip(),
            "start": words[0]["start"] if words else 0.0,
            "end": words[-1]["end"] if words else duration_sec,
        }]

    return words, segments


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
        description="Step B: Generate Kokoro ONNX voiceover WAVs and faster-whisper timestamps."
    )
    parser.add_argument("--video-id", required=True, help="Video ID matching scripts/{video_id}.json")
    parser.add_argument("--voice", default="am_michael", help="Kokoro voice ID (default: am_michael)")
    parser.add_argument("--speed", type=float, default=1.0, help="Speech speed multiplier (default: 1.0)")
    parser.add_argument("--lang", default="en-us", help="Kokoro language code (default: en-us)")
    parser.add_argument("--whisper-model", default="base.en", help="faster-whisper model size (default: base.en)")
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
            print(
                json.dumps(
                    {
                        "status": "halted_requires_human_review",
                        "video_id": args.video_id,
                        "flagged_scenes": flagged,
                    },
                    indent=2,
                )
            )
            return 2
        print(
            "[WARNING] --allow-flagged passed: overriding human-review halt and synthesizing voiceover.",
            file=sys.stderr,
        )

    if not MODEL_PATH.exists() or not VOICES_PATH.exists():
        print(f"Missing Kokoro model files at {MODEL_PATH} / {VOICES_PATH}", file=sys.stderr)
        return 1

    kokoro = Kokoro(str(MODEL_PATH), str(VOICES_PATH))
    available_voices = set(kokoro.get_voices())
    if args.voice not in available_voices:
        print(
            f"Unknown Kokoro voice '{args.voice}'. Available voices: {sorted(available_voices)}",
            file=sys.stderr,
        )
        return 1

    whisper_model = None
    if not args.skip_align:
        from faster_whisper import WhisperModel

        whisper_model = WhisperModel(args.whisper_model, device="cpu", compute_type="int8")

    audio_dir = root / "audio" / args.video_id
    audio_dir.mkdir(parents=True, exist_ok=True)

    timeline_offset = 0.0
    sample_rate_seen = 24000
    scene_records: list[dict[str, Any]] = []

    for idx, scene in enumerate(scenes, start=1):
        scene_id = str(scene.get("scene_id") or f"scene_{idx}").strip()
        scene_number = parse_scene_number(scene, idx)
        narration = str(scene.get("narration") or scene.get("text") or "").strip()
        if not narration:
            print(f"Scene {scene_id} has empty narration.", file=sys.stderr)
            return 1

        samples, sample_rate = kokoro.create(
            narration,
            voice=args.voice,
            speed=args.speed,
            lang=args.lang,
        )
        sample_rate_seen = int(sample_rate)
        padded_samples = pad_to_exact_ms_with_tail(samples, sample_rate_seen)

        wav_path = audio_dir / f"{scene_id}.wav"
        sf.write(str(wav_path), padded_samples, sample_rate_seen, subtype="PCM_16")

        duration_sec = measure_wav_duration(wav_path)
        start_sec = round(timeline_offset, 3)
        end_sec = round(timeline_offset + duration_sec, 3)
        timeline_offset = end_sec

        if whisper_model is not None:
            local_words, local_segments = align_scene_audio(whisper_model, wav_path, narration, duration_sec)
        else:
            local_words, local_segments = [], []

        rel_wav_path = f"audio/{args.video_id}/{scene_id}.wav"

        per_scene_payload = {
            "video_id": args.video_id,
            "scene_id": scene_id,
            "scene_number": scene_number,
            "voice": args.voice,
            "speed": args.speed,
            "sample_rate": sample_rate_seen,
            "wav_path": rel_wav_path,
            "start_sec": start_sec,
            "end_sec": end_sec,
            "duration_sec": duration_sec,
            "narration": narration,
            "alignment_skipped": bool(args.skip_align),
            "segments": local_segments,
            "words": local_words,
        }
        scene_ts_path = audio_dir / f"{scene_id}.timestamps.json"
        scene_ts_path.write_text(json.dumps(per_scene_payload, indent=2) + "\n", encoding="utf-8")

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
            "wav_path": rel_wav_path,
            "start_sec": start_sec,
            "end_sec": end_sec,
            "duration_sec": duration_sec,
            "narration": narration,
            "segments": aggregate_segments,
            "words": aggregate_words,
        })

    timestamps_payload = {
        "video_id": args.video_id,
        "voice": args.voice,
        "speed": args.speed,
        "sample_rate": sample_rate_seen,
        "word_time_base": "scene_relative",
        "alignment_skipped": bool(args.skip_align),
        "total_duration_sec": round(timeline_offset, 3),
        "scenes": scene_records,
    }

    timestamps_path = audio_dir / "timestamps.json"
    timestamps_path.write_text(json.dumps(timestamps_payload, indent=2) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                "video_id": args.video_id,
                "voice": args.voice,
                "scenes": len(scene_records),
                "total_duration_sec": timestamps_payload["total_duration_sec"],
                "timestamps_path": str(timestamps_path),
                "alignment_skipped": bool(args.skip_align),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
