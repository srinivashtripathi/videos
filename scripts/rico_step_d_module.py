#!/usr/bin/env python3
"""
Rico 2.5D Render, Soundboard Mix, Preview Extraction & Hard QC Module.

Invoked automatically by scripts/step_d_render_qc.py whenever shots.json uses
style_profile == "rico_authentic_25d" or renderer_backend == "rico_25d_puppet".
"""

from __future__ import annotations

import json
import math
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from PIL import Image

from rico_soundboard import collect_events_from_pipeline, mix_rico_soundtrack
from skill_registry import audit_and_record_qc

REPO_ROOT = Path(__file__).resolve().parent.parent
BANNED_PLACEHOLDER_PATTERNS = (
    "10x ai idea",
    "10x ai",
    "insert headline",
    "lorem ipsum",
)


def _run_cmd(cmd: list[str], label: str) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"[{label}] command failed ({proc.returncode}): {' '.join(cmd)}\n"
            f"STDOUT:\n{proc.stdout[-2000:]}\nSTDERR:\n{proc.stderr[-2000:]}"
        )
    return proc


def _ffprobe_media(media_path: Path) -> dict[str, Any]:
    proc = _run_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_format",
            "-show_streams",
            "-of",
            "json",
            str(media_path),
        ],
        "ffprobe",
    )
    info = json.loads(proc.stdout)
    v_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    a_stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), {})
    fmt = info.get("format", {})

    fps_raw = str(v_stream.get("avg_frame_rate") or v_stream.get("r_frame_rate") or "24/1")
    if "/" in fps_raw:
        num, den = fps_raw.split("/", 1)
        fps = float(num) / max(1.0, float(den))
    else:
        fps = float(fps_raw)

    return {
        "duration_s": round(float(fmt.get("duration") or v_stream.get("duration") or 0.0), 3),
        "width": int(v_stream.get("width") or 0),
        "height": int(v_stream.get("height") or 0),
        "fps": round(fps, 3),
        "pix_fmt": str(v_stream.get("pix_fmt") or ""),
        "video_codec": str(v_stream.get("codec_name") or ""),
        "audio_codec": str(a_stream.get("codec_name") or ""),
        "has_audio": bool(a_stream),
    }


def _find_or_concat_dialogue_wav(video_id: str, work_dir: Path) -> tuple[Path | None, float]:
    """Locate full episode dialogue WAV or cleanly concat scene_*.wav without looping."""
    audio_dir = REPO_ROOT / "audio" / video_id
    for candidate in (audio_dir / "full_dialogue.wav", audio_dir / "narration.wav", audio_dir / "voiceover.wav"):
        if candidate.is_file():
            return candidate, float(sf.info(candidate).duration)

    scene_wavs = sorted(
        audio_dir.glob("scene_*.wav"),
        key=lambda p: int(re.search(r"(\d+)", p.stem).group(1)) if re.search(r"(\d+)", p.stem) else 0,
    )
    if not scene_wavs:
        return None, 0.0
    if len(scene_wavs) == 1:
        return scene_wavs[0], float(sf.info(scene_wavs[0]).duration)

    chunks: list[np.ndarray] = []
    target_sr = 48000
    for wav in scene_wavs:
        data, sr = sf.read(wav, dtype="float32", always_2d=True)
        if data.shape[1] == 1:
            data = np.repeat(data, 2, axis=1)
        if sr != target_sr:
            from scipy import signal as sp_signal

            g = math.gcd(sr, target_sr)
            data = np.stack(
                [sp_signal.resample_poly(data[:, c], target_sr // g, sr // g) for c in range(2)],
                axis=1,
            ).astype(np.float32)
        chunks.append(data)

    merged = np.concatenate(chunks, axis=0)
    out_wav = work_dir / "stitched_dialogue.wav"
    sf.write(out_wav, merged, target_sr, subtype="PCM_16")
    return out_wav, float(merged.shape[0] / target_sr)


def extract_preview_frames_and_thumbnail(
    final_mp4: Path,
    render_dir: Path,
    duration_s: float,
) -> list[str]:
    """Extract 4 preview keyframes (12%, 38%, 68%, 90%) plus 1280x720 thumbnail.png."""
    percentages = (0.12, 0.38, 0.68, 0.90)
    preview_paths: list[str] = []

    for idx, pct in enumerate(percentages, start=1):
        ts = max(0.05, min(max(0.1, duration_s - 0.1), duration_s * pct))
        out_png = render_dir / f"preview_frame_{idx}.png"
        _run_cmd(
            [
                "ffmpeg", "-y", "-ss", f"{ts:.3f}", "-i", str(final_mp4),
                "-frames:v", "1", "-q:v", "2", str(out_png),
            ],
            f"preview_frame_{idx}",
        )
        preview_paths.append(str(out_png))

    climax_png = render_dir / "preview_frame_3.png"
    thumb_png = render_dir / "thumbnail.png"
    if climax_png.is_file():
        img = Image.open(climax_png).convert("RGB")
        target_w, target_h = 1280, 720
        scale = max(target_w / img.width, target_h / img.height)
        resized = img.resize((int(round(img.width * scale)), int(round(img.height * scale))), Image.Resampling.LANCZOS)
        left = max(0, (resized.width - target_w) // 2)
        top = max(0, int((resized.height - target_h) * 0.35))
        cropped = resized.crop((left, top, left + target_w, top + target_h))
        cropped.save(thumb_png, format="PNG")

    return preview_paths


def run_rico_visual_audio_qc(
    *,
    video_id: str,
    final_mp4: Path,
    shots_json: Path,
    render_meta: dict[str, Any],
    expected_audio_duration_s: float,
    target_aspect: str,
) -> dict[str, Any]:
    """Run hard automated QC gates (white-void, motion freeze, duration sync, blackdetect, volumedetect, purity, skills)."""
    probe = _ffprobe_media(final_mp4)
    duration_s = probe["duration_s"]
    expected_w, expected_h = (1920, 1080) if target_aspect == "16:9" else (1080, 1920)

    # 1. Sample 8 evenly spaced frames for white-void & motion-freeze audits
    white_ratios: list[float] = []
    frame_arrays: list[np.ndarray] = []
    with tempfile.TemporaryDirectory() as td:
        for i in range(8):
            pct = 0.06 + (i / 7.0) * 0.88
            ts = max(0.05, min(max(0.1, duration_s - 0.08), duration_s * pct))
            frame_png = Path(td) / f"sample_{i}.png"
            _run_cmd(
                [
                    "ffmpeg", "-y", "-ss", f"{ts:.3f}", "-i", str(final_mp4),
                    "-frames:v", "1", "-vf", "scale=270:-2", str(frame_png),
                ],
                f"qc_sample_{i}",
            )
            arr = np.asarray(Image.open(frame_png).convert("RGB"), dtype=np.float32)
            pure_white_mask = (arr[:, :, 0] > 245) & (arr[:, :, 1] > 245) & (arr[:, :, 2] > 245)
            white_ratios.append(float(np.mean(pure_white_mask)))
            frame_arrays.append(arr)

    white_pixel_ratio = round(float(np.mean(white_ratios)) if white_ratios else 1.0, 4)

    # Exclude final staring close-up hold (last frame pair) from motion threshold
    diffs = [
        float(np.mean(np.abs(frame_arrays[i + 1] - frame_arrays[i])))
        for i in range(max(0, len(frame_arrays) - 2))
    ]
    mean_frame_motion = round(float(np.mean(diffs)) if diffs else 0.0, 3)

    # 2. FFmpeg blackdetect
    bd_proc = subprocess.run(
        ["ffmpeg", "-i", str(final_mp4), "-vf", "blackdetect=d=0.15:pix_th=0.10", "-an", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    black_hits = re.findall(r"black_duration:([0-9.]+)", bd_proc.stderr or "")
    black_ok = len(black_hits) == 0

    # 3. FFmpeg volumedetect
    vd_proc = subprocess.run(
        ["ffmpeg", "-i", str(final_mp4), "-af", "volumedetect", "-vn", "-f", "null", "-"],
        capture_output=True, text=True,
    )
    mean_vol_m = re.search(r"mean_volume:\s*(-?[0-9.]+)\s*dB", vd_proc.stderr or "")
    mean_volume_db = float(mean_vol_m.group(1)) if mean_vol_m else -99.0
    audio_audible = bool(probe["has_audio"] and mean_volume_db > -55.0)

    # 4. Banned placeholder purity check + no spoken subscribe CTA + camera zoom variety check
    shots_text = shots_json.read_text(encoding="utf-8").lower() if shots_json.is_file() else ""
    banned_found = [pat for pat in BANNED_PLACEHOLDER_PATTERNS if pat in shots_text]
    purity_ok = len(banned_found) == 0

    shots_parsed = json.loads(shots_json.read_text(encoding="utf-8")) if shots_json.is_file() else {}
    spoken_blobs: list[str] = []
    cam_modes_used: list[str] = []
    long_smears: list[dict[str, Any]] = []
    for sh in shots_parsed.get("shots") or []:
        cb = sh.get("comedy_blueprint") if isinstance(sh.get("comedy_blueprint"), dict) else {}
        for b in cb.get("beats") or []:
            spoken_blobs.append(str(b.get("line_text") or "").lower())
            cam_m = str(b.get("rico_camera_mode") or b.get("camera_mode") or "").lower()
            if cam_m:
                cam_modes_used.append(cam_m)
            smear_f = int(b.get("smear_duration_frames") or 0)
            if smear_f > 4:
                long_smears.append({"scene_id": sh.get("scene_id"), "beat_idx": b.get("beat_idx"), "smear_duration_frames": smear_f})

    script_json_path = REPO_ROOT / "scripts" / f"{video_id}.json"
    if script_json_path.is_file():
        s_doc = json.loads(script_json_path.read_text(encoding="utf-8"))
        for sc in s_doc.get("scenes") or []:
            spoken_blobs.append(str(sc.get("spoken_text") or sc.get("narration") or "").lower())

    cta_hits = [
        txt for txt in spoken_blobs
        if ("subscribe" in txt) or ("like and follow" in txt)
    ]
    no_spoken_subscribe_cta = len(cta_hits) == 0
    has_closeup = any(c in ("staring_cu_hold", "snap_reaction_cu") for c in cam_modes_used)
    camera_zoom_variety_ok = bool(has_closeup and len(long_smears) == 0)

    # 5. Hard gate evaluations
    backend_val = str(render_meta.get("renderer_backend") or render_meta.get("backend") or "")
    backend_ok = backend_val == "rico_25d_puppet"
    res_ok = probe["width"] == expected_w and probe["height"] == expected_h
    fps_ok = 23.0 <= probe["fps"] <= 25.0
    pix_ok = probe["pix_fmt"] == "yuv420p"
    dur_diff = abs(duration_s - expected_audio_duration_s) if expected_audio_duration_s > 0 else 0.0
    duration_sync_ok = dur_diff <= 0.60
    white_void_ok = white_pixel_ratio < 0.25
    motion_ok = mean_frame_motion >= 1.5

    all_passed = bool(
        backend_ok
        and res_ok
        and fps_ok
        and pix_ok
        and black_ok
        and audio_audible
        and duration_sync_ok
        and white_void_ok
        and motion_ok
        and purity_ok
        and no_spoken_subscribe_cta
        and camera_zoom_variety_ok
    )

    qc_report: dict[str, Any] = {
        "video_id": video_id,
        "style_profile": "rico_authentic_25d",
        "renderer_backend": backend_val,
        "target_resolution": f"{expected_w}x{expected_h}",
        "passed": all_passed,
        "qc_passed": all_passed,
        "white_pixel_ratio": white_pixel_ratio,
        "mean_frame_motion": mean_frame_motion,
        "duration_s": duration_s,
        "expected_audio_duration_s": round(expected_audio_duration_s, 3),
        "duration_diff_s": round(dur_diff, 3),
        "duration_sync_ok": duration_sync_ok,
        "mean_volume_db": mean_volume_db,
        "no_spoken_subscribe_cta": no_spoken_subscribe_cta,
        "camera_zoom_variety_ok": camera_zoom_variety_ok,
        "camera_modes_used": sorted(set(cam_modes_used)),
        "long_smears_found": long_smears,
        "banned_placeholders_found": banned_found,
        "checks": {
            "rico_backend_check": backend_ok,
            "resolution_and_aspect": res_ok,
            "fps_24": fps_ok,
            "pix_fmt_yuv420p": pix_ok,
            "no_black_frames": black_ok,
            "audio_audible": audio_audible,
            "duration_sync_check": duration_sync_ok,
            "white_void_check": white_void_ok,
            "motion_freeze_check": motion_ok,
            "purity_no_banned_placeholders": purity_ok,
            "no_spoken_subscribe_cta": no_spoken_subscribe_cta,
            "camera_zoom_variety_ok": camera_zoom_variety_ok,
        },
        "final": {
            **probe,
            "duration_sec": duration_s,
            "duration_diff_sec": round(dur_diff, 3),
        },
    }

    qc_path = REPO_ROOT / "renders" / video_id / "qc_report.json"
    qc_path.parent.mkdir(parents=True, exist_ok=True)
    qc_path.write_text(json.dumps(qc_report, indent=2) + "\n", encoding="utf-8")

    # 6. Audit skills coverage & persist rotation counts
    skills_cov = audit_and_record_qc(video_id, root=REPO_ROOT)
    qc_report["skills_coverage"] = skills_cov
    if skills_cov.get("video_model_used") is not False or skills_cov.get("claude_used") is not False:
        qc_report["passed"] = False
        qc_report["qc_passed"] = False
    qc_path.write_text(json.dumps(qc_report, indent=2) + "\n", encoding="utf-8")
    return qc_report


def run_rico_25d_pipeline(
    *,
    video_id: str,
    aspect: str = "9:16",
    niche_pack: str = "daily_life_comedy",
    lang: str = "en",
    burn_captions: bool = False,
    show_subscribe_pill: bool = False,
) -> int:
    """Render every scene via RicoCameraStage, mix Rico soundboard SFX, upscale, extract previews, and run hard QC."""
    shots_json = REPO_ROOT / "shots" / video_id / "shots.json"
    timestamps_json = REPO_ROOT / "audio" / video_id / "timestamps.json"
    physics_track_path = REPO_ROOT / "shots" / video_id / "physics_track.json"
    physics_events_path = REPO_ROOT / "shots" / video_id / "physics_events.json"
    prosody_path = REPO_ROOT / "audio" / video_id / "prosody.json"
    skill_plan_path = REPO_ROOT / "shots" / video_id / "skill_plan.json"
    script_json = REPO_ROOT / "scripts" / f"{video_id}.json"
    renders_dir = REPO_ROOT / "renders" / video_id
    raw_dir = renders_dir / "raw"
    graded_dir = renders_dir / "graded"
    raw_dir.mkdir(parents=True, exist_ok=True)
    graded_dir.mkdir(parents=True, exist_ok=True)

    shots_data = json.loads(shots_json.read_text(encoding="utf-8"))
    ts_data = json.loads(timestamps_json.read_text(encoding="utf-8")) if timestamps_json.is_file() else {}
    script_data = json.loads(script_json.read_text(encoding="utf-8")) if script_json.is_file() else {}
    ts_by_scene = {str(s.get("scene_id")): s for s in (ts_data.get("scenes") or [])}

    target_w, target_h = (1920, 1080) if aspect == "16:9" else (1080, 1920)
    render_script = REPO_ROOT / "scripts" / "remotion_explainer" / "render_scene.mjs"
    shots = shots_data.get("shots") or []
    graded_clips: list[Path] = []
    last_meta: dict[str, Any] = {}
    clip_durations: list[float] = []

    with tempfile.TemporaryDirectory() as td:
        work_dir = Path(td)
        for idx, shot in enumerate(shots):
            scene_id = str(shot.get("scene_id") or f"scene_{idx + 1}")
            sc_ts = ts_by_scene.get(scene_id) or {}
            sc_meta = next((s for s in (script_data.get("scenes") or []) if str(s.get("scene_id")) == scene_id), {})
            wav_rel = sc_ts.get("wav_path") or f"audio/{video_id}/{scene_id}.wav"
            wav_path = Path(wav_rel) if Path(wav_rel).is_absolute() else (REPO_ROOT / wav_rel)
            dur_s = float(sf.info(wav_path).duration) if wav_path.is_file() else float(sc_ts.get("duration_sec") or shot.get("duration_sec") or 5.0)
            n_frames = max(24, int(math.ceil(dur_s * 24.0)))
            locked_dur_s = n_frames / 24.0

            spec_path = raw_dir / f"{scene_id}.rico.json"
            raw_mp4 = raw_dir / f"{scene_id}.mp4"
            graded_mp4 = graded_dir / f"{scene_id}.mp4"
            meta_out = raw_dir / f"{scene_id}.meta.json"

            spec = {
                "scene_id": scene_id,
                "title": str(sc_meta.get("title") or script_data.get("topic") or scene_id),
                "category_label": str(script_data.get("category") or "comedy").replace("_", " ").upper(),
                "style_profile": "rico_authentic_25d",
                "renderer_backend": "rico_25d_puppet",
                "duration_sec": locked_dur_s,
                "aspect_ratio": aspect,
                "narration": str(sc_meta.get("narration") or ""),
                "words": sc_ts.get("words") or [],
                "comedy_blueprint": shot.get("comedy_blueprint") or {},
                "physics_track_path": str(physics_track_path),
                "physics_events_path": str(physics_events_path),
                "prosody_path": str(prosody_path),
                "skill_plan_path": str(skill_plan_path),
                "burn_captions": bool(burn_captions),
                "show_subscribe_pill": bool(show_subscribe_pill),
                "is_final_scene": (idx == len(shots) - 1),
                "lang": lang,
            }
            spec_path.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")

            _run_cmd(
                [
                    "node", str(render_script),
                    "--shot-json", str(spec_path),
                    "--out-mp4", str(raw_mp4),
                    "--meta-out", str(meta_out),
                ],
                f"render_{scene_id}",
            )
            last_meta = json.loads(meta_out.read_text(encoding="utf-8"))

            # Crisp waifu2x-inspired Lanczos + gentle unsharp line-art upscale to 1080x1920
            _run_cmd(
                [
                    "ffmpeg", "-y", "-i", str(raw_mp4),
                    "-vf", f"scale={target_w}:{target_h}:flags=lanczos,unsharp=3:3:0.45:3:3:0.0,format=yuv420p",
                    "-c:v", "libx264", "-r", "24", "-crf", "18", "-preset", "veryfast", "-an",
                    str(graded_mp4),
                ],
                f"upscale_{scene_id}",
            )
            graded_clips.append(graded_mp4)
            clip_durations.append(locked_dur_s)

        # Stitch video clips cleanly (zero looping!)
        concat_list = work_dir / "clips.txt"
        concat_list.write_text("\n".join(f"file '{p.resolve()}'" for p in graded_clips) + "\n", encoding="utf-8")
        stitched_video = work_dir / "stitched_video.mp4"
        _run_cmd(
            ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(stitched_video)],
            "concat_video",
        )

        # Stitch dialogue WAV cleanly (never looped!) and mix Rico soundboard soundtrack at -14 LUFS
        dialogue_wav, expected_audio_dur = _find_or_concat_dialogue_wav(video_id, work_dir)
        total_vid_dur = float(sum(clip_durations))
        sfx_events, silence_windows, ambience_type = collect_events_from_pipeline(shots_json, physics_events_path)
        for pw in ts_data.get("pause_windows") or []:
            silence_windows.append((float(pw.get("start_s", 0.0)), float(pw.get("end_s", 0.3))))
        mixed_wav = work_dir / "rico_master.wav"
        mix_rico_soundtrack(
            dialogue_wav=dialogue_wav,
            sfx_events=sfx_events,
            out_wav=mixed_wav,
            total_duration_s=total_vid_dur,
            ambience_type=ambience_type,
            silence_windows=silence_windows,
            target_lufs=-14.0,
        )

        final_mp4 = renders_dir / "final.mp4"
        _run_cmd(
            [
                "ffmpeg", "-y",
                "-i", str(stitched_video),
                "-i", str(mixed_wav),
                "-map", "0:v:0", "-map", "1:a:0",
                "-c:v", "copy",
                "-c:a", "aac", "-b:a", "192k",
                "-shortest", "-movflags", "+faststart",
                str(final_mp4),
            ],
            "mux_final",
        )

    # Extract 4 preview frames + 1280x720 thumbnail.png
    previews = extract_preview_frames_and_thumbnail(final_mp4, renders_dir, total_vid_dur)

    # Run hard automated QC gates
    qc_report = run_rico_visual_audio_qc(
        video_id=video_id,
        final_mp4=final_mp4,
        shots_json=shots_json,
        render_meta=last_meta,
        expected_audio_duration_s=expected_audio_dur,
        target_aspect=aspect,
    )
    qc_report["preview_frames"] = previews
    (renders_dir / "qc_report.json").write_text(json.dumps(qc_report, indent=2) + "\n", encoding="utf-8")

    # Sidecar captions.srt (clean screen — not burned unless --burn-captions)
    srt_path = renders_dir / "captions.srt"
    if not srt_path.exists():
        srt_lines: list[str] = []
        cue_i = 1
        for sc in ts_data.get("scenes") or []:
            txt = str(sc.get("narration") or "").strip()
            if not txt:
                continue
            st = float(sc.get("start_sec") or 0.0)
            en = float(sc.get("end_sec") or st + 1.0)
            def _fmt(sec: float) -> str:
                ms = int(round(sec * 1000))
                h, rem = divmod(ms, 3600000)
                m, rem = divmod(rem, 60000)
                s, ms = divmod(rem, 1000)
                return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
            srt_lines.append(f"{cue_i}\n{_fmt(st)} --> {_fmt(en)}\n{txt}\n")
            cue_i += 1
        srt_path.write_text("\n".join(srt_lines), encoding="utf-8")

    # Update metadata.json with growth SEO & approval gate
    meta_path = renders_dir / "metadata.json"
    metadata = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}
    try:
        from growth_seo import build_growth_package
        gp = build_growth_package(script_data, existing_seo=metadata.get("seo"), aspect=aspect, niche_pack=niche_pack, lang=lang)
        metadata["seo"] = gp
    except Exception:
        pass
    metadata.update({
        "video_id": video_id,
        "style_profile": "rico_authentic_25d",
        "renderer_backend": "rico_25d_puppet",
        "niche_pack": niche_pack,
        "lang": lang,
        "qc_passed": qc_report["qc_passed"],
        "approval_status": "pending_human_approval",
        "published": False,
        "duration_s": qc_report["duration_s"],
        "final_mp4": str(final_mp4),
        "preview_frames": previews,
    })
    meta_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "video_id": video_id,
        "style_profile": "rico_authentic_25d",
        "renderer_backend": "rico_25d_puppet",
        "aspect_ratio": aspect,
        "resolution": f"{target_w}x{target_h}",
        "qc_passed": qc_report["qc_passed"],
        "white_pixel_ratio": qc_report["white_pixel_ratio"],
        "mean_frame_motion": qc_report["mean_frame_motion"],
        "duration_s": qc_report["duration_s"],
        "duration_diff_s": qc_report["duration_diff_s"],
        "final_mp4": str(final_mp4),
        "preview_frames": previews,
        "qc_report": str(renders_dir / "qc_report.json"),
    }, indent=2))
    return 0 if qc_report["qc_passed"] else 1
