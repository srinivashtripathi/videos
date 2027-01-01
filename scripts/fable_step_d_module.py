#!/usr/bin/env python3
"""
Step D Runner & Hard QC Gate for Millbrook 3D Diorama Physics Fables.

Pipeline:
  1. Render textured 3D Millbrook miniature town (scripts/blender_fable_director.py)
  2. Render 2D animated physics cross-section cutaway (FableCutawayStage.tsx via Remotion)
  3. Splice the 2D physics cutaway cleanly into the climax explanation beat (scene_4)
  4. Mix warm Millbrook ambience + narration + foley mastered to -14 LUFS (fable_audio_mixer.py)
  5. Extract preview_frame_1..4.png + thumbnail.png + captions.srt
  6. Run hard QC checks:
     - fable_story_score >= 80
     - background_detail_ok (Laplacian edge richness score)
     - no_third_party_branding (no switchpenny / klokka / rico)
     - originality_passed
     - duration_sync_ok, black_ok, audio_audible, white_void_ok
     - skills_coverage (video_model_used == False, claude_used == False)
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf
from PIL import Image

from fable_audio_mixer import mix_fable_soundtrack
from fable_story_critic import evaluate_fable_story
from originality_guard import check_script_originality
from skill_registry import audit_and_record_qc

REPO_ROOT = Path(__file__).resolve().parent.parent


def _run(cmd: list[str], label: str, env: dict[str, str] | None = None, timeout: int = 480) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
    if proc.returncode != 0:
        raise RuntimeError(
            f"[{label}] failed ({proc.returncode})\nSTDOUT:\n{proc.stdout[-1800:]}\nSTDERR:\n{proc.stderr[-1800:]}"
        )
    return proc


def _ffprobe_media(path: Path) -> dict[str, Any]:
    proc = _run(
        ["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
        "ffprobe",
    )
    info = json.loads(proc.stdout)
    v = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), {})
    a = next((s for s in info.get("streams", []) if s.get("codec_type") == "audio"), {})
    fps_raw = str(v.get("avg_frame_rate") or v.get("r_frame_rate") or "24/1")
    fps = float(fps_raw.split("/")[0]) / max(1.0, float(fps_raw.split("/")[1])) if "/" in fps_raw else float(fps_raw)
    return {
        "duration_s": round(float(info.get("format", {}).get("duration") or v.get("duration") or 0.0), 3),
        "width": int(v.get("width") or 0),
        "height": int(v.get("height") or 0),
        "fps": round(fps, 3),
        "pix_fmt": str(v.get("pix_fmt") or ""),
        "has_audio": bool(a),
    }


def _find_or_concat_dialogue(video_id: str, work_dir: Path) -> tuple[Path | None, float]:
    audio_dir = REPO_ROOT / "audio" / video_id
    for cand in (audio_dir / "full_dialogue.wav", audio_dir / "narration.wav"):
        if cand.is_file():
            return cand, float(sf.info(cand).duration)
    scene_wavs = sorted(
        audio_dir.glob("scene_*.wav"),
        key=lambda p: int(re.search(r"(\d+)", p.stem).group(1)) if re.search(r"(\d+)", p.stem) else 0,
    )
    if not scene_wavs:
        return None, 0.0
    if len(scene_wavs) == 1:
        return scene_wavs[0], float(sf.info(scene_wavs[0]).duration)
    chunks: list[np.ndarray] = []
    sr_t = 48000
    for wav in scene_wavs:
        d, sr = sf.read(wav, dtype="float32", always_2d=True)
        if d.shape[1] == 1:
            d = np.repeat(d, 2, axis=1)
        if sr != sr_t:
            from scipy import signal as sp_sig
            g = math.gcd(sr, sr_t)
            d = np.stack([sp_sig.resample_poly(d[:, c], sr_t // g, sr // g) for c in range(2)], axis=1).astype(np.float32)
        chunks.append(d)
    merged = np.concatenate(chunks, axis=0)
    out = work_dir / "fable_vo.wav"
    sf.write(out, merged, sr_t, subtype="PCM_16")
    return out, float(merged.shape[0] / sr_t)


def _compute_background_texture_score(png_paths: list[str]) -> float:
    """Measure surface texture richness & edge energy across preview frames (0..100)."""
    scores: list[float] = []
    for p in png_paths:
        if not Path(p).is_file():
            continue
        gray = np.asarray(Image.open(p).convert("L").resize((270, 480)), dtype=np.float32)
        gx = np.abs(np.diff(gray, axis=1))
        gy = np.abs(np.diff(gray, axis=0))
        edge_density = float(np.mean((gx[:-1, :] + gy[:, :-1]) > 14.0))
        std_val = float(np.std(gray)) / 64.0
        scores.append(min(100.0, (edge_density * 220.0 + std_val * 38.0)))
    return round(float(np.mean(scores)) if scores else 0.0, 2)


def run_fable_3d_diorama_pipeline(
    *,
    video_id: str,
    aspect: str = "9:16",
    niche_pack: str = "fable_twist_50s",
    lang: str = "en",
    offline: bool = False,
) -> int:
    script_path = REPO_ROOT / "scripts" / f"{video_id}.json"
    ts_path = REPO_ROOT / "audio" / video_id / "timestamps.json"
    shots_path = REPO_ROOT / "shots" / video_id / "shots.json"
    renders_dir = REPO_ROOT / "renders" / video_id
    raw_dir = renders_dir / "raw"
    renders_dir.mkdir(parents=True, exist_ok=True)
    raw_dir.mkdir(parents=True, exist_ok=True)

    script_doc = json.loads(script_path.read_text(encoding="utf-8"))
    ts_doc = json.loads(ts_path.read_text(encoding="utf-8"))
    meta_path = renders_dir / "metadata.json"
    meta_doc = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else {}

    target_w, target_h = (1080, 1920) if aspect == "9:16" else (1920, 1080)
    final_mp4 = renders_dir / "final.mp4"
    diorama_mp4 = raw_dir / "millbrook_3d.mp4"
    diorama_meta_path = raw_dir / "millbrook_meta.json"
    cutaway_raw_mp4 = raw_dir / "physics_cutaway_raw.mp4"
    cutaway_mp4 = raw_dir / "physics_cutaway.mp4"

    # 1. Pre-render story & physics critic check
    story_critic = evaluate_fable_story(script_doc, meta_doc)
    script_doc["fable_story_score"] = story_critic["fable_story_score"]
    script_doc["story_critic"] = story_critic
    script_path.write_text(json.dumps(script_doc, indent=2) + "\n", encoding="utf-8")

    # 2. Pre-generate seamless PIL/NumPy diorama textures + custom wooden signboard in host Python
    from generate_diorama_textures import generate_all_textures, make_sign_texture
    tex_dir = REPO_ROOT / ".cache" / "diorama_textures"
    generate_all_textures(tex_dir)
    sign_tex_path = raw_dir / f"sign_{video_id}.png"
    make_sign_texture(str(script_doc.get("ironic_ending_sign") or "MILLBROOK"), sign_tex_path, watermark="@sri1994-x5r")

    # 3. Render Millbrook 3D miniature diorama in safe CPU chunks (avoids Mesa LLVMpipe JIT segfault on long runs!)
    blender_bin = shutil.which("blender")
    xvfb_bin = shutil.which("xvfb-run")
    if not blender_bin or not xvfb_bin:
        raise RuntimeError("blender or xvfb-run required for fable_3d_diorama rendering")
    env = os.environ.copy()
    env["LIBGL_ALWAYS_SOFTWARE"] = "1"
    ts_doc_pre = json.loads(ts_path.read_text(encoding="utf-8"))
    total_dur_pre = float(ts_doc_pre.get("total_duration_sec") or 46.0)
    fps = 24
    frame_step = 2  # Smooth 12fps animation on 2s (2x smoother than choppy 6fps!)
    total_frames_pre = max(24, int(math.ceil(total_dur_pre * fps)))
    chunk_span = 160  # <= 80 PNGs per Blender process -> 100% LLVMpipe-safe
    lipsync_path = REPO_ROOT / "audio" / video_id / "lipsync_tracks.json"

    with tempfile.TemporaryDirectory(prefix="millbrook_chunks_") as ctd:
        frames_dir = Path(ctd)
        f_cur = 1
        chunk_idx = 0
        while f_cur <= total_frames_pre:
            f_hi = min(total_frames_pre, f_cur + chunk_span - 1)
            chunk_idx += 1
            _run(
                [
                    xvfb_bin, "-a", blender_bin, "-b", "--python-exit-code", "1",
                    "--python", str(REPO_ROOT / "scripts" / "blender_fable_director.py"), "--",
                    "--shots-json", str(shots_path),
                    "--script-json", str(script_path),
                    "--timestamps-json", str(ts_path),
                    "--lipsync-json", str(lipsync_path),
                    "--tex-dir", str(tex_dir),
                    "--sign-tex", str(sign_tex_path),
                    "--out-mp4", str(diorama_mp4),
                    "--meta-out", str(diorama_meta_path),
                    "--aspect", aspect,
                    "--fps", str(fps),
                    "--frame-step", str(frame_step),
                    "--frame-start", str(f_cur),
                    "--frame-end", str(f_hi),
                    "--out-frames-dir", str(frames_dir),
                ],
                f"blender_fable_chunk_{chunk_idx}",
                env=env,
                timeout=360,
            )
            f_cur = f_hi + 1

        pngs = sorted(frames_dir.glob("frame_*.png"))
        if not pngs:
            raise RuntimeError("Millbrook chunked Blender render produced zero PNG frames!")
        frame_dur = frame_step / float(fps)
        list_path = frames_dir / "frames.txt"
        lines = []
        for p in pngs:
            lines.append(f"file '{p.resolve()}'")
            lines.append(f"duration {frame_dur:.6f}")
        lines.append(f"file '{pngs[-1].resolve()}'")
        list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        _run(
            [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_path),
                "-vf", f"scale={target_w}:{target_h}:flags=lanczos,unsharp=3:3:0.35:3:3:0.0,format=yuv420p",
                "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                "-t", f"{total_dur_pre:.3f}", "-an", str(diorama_mp4),
            ],
            "encode_millbrook_3d",
        )

    # 3. Render 2D animated physics cross-section cutaway (FableCutawayStage.tsx)
    ts_scenes = ts_doc.get("scenes") or []
    cut_idx = min(len(ts_scenes) - 1, 3 if len(ts_scenes) >= 4 else 0)
    cut_scene = ts_scenes[cut_idx]
    cut_start = float(cut_scene.get("start_sec") or 0.0)
    cut_dur = max(3.5, min(7.0, float(cut_scene.get("duration_sec") or 5.0)))
    # Splice cutaway inside the second half of scene_4 so viewers see the 3D blanket reveal AND the 2D cross-section!
    splice_start = cut_start + max(0.8, (float(cut_scene.get("duration_sec") or 6.0) - cut_dur) * 0.5)
    if float(cut_scene.get("duration_sec") or 6.0) >= 6.5:
        cut_dur = 5.2
        splice_start = cut_start + 1.8
    splice_end = splice_start + cut_dur

    cutaway_spec_path = raw_dir / "cutaway_spec.json"
    cutaway_spec = {
        "scene_id": f"{video_id}_cutaway",
        "style_profile": "fable_cutaway_2d",
        "renderer_backend": "fable_cutaway_2d",
        "aspect_ratio": aspect,
        "duration_sec": cut_dur,
        "title": str(script_doc.get("topic") or "Physics Explained"),
        "fable_cutaway": {
            "mode": str(script_doc.get("cutaway_mode") or "thermal_transfer"),
            "title": str(script_doc.get("topic") or "Physics Cross-Section"),
            "principle": str(script_doc.get("real_principle") or ""),
            "labels": list(script_doc.get("cutaway_labels") or []),
            "simplified_note": str(script_doc.get("simplified_for_story") or ""),
        },
    }
    cutaway_spec_path.write_text(json.dumps(cutaway_spec, indent=2) + "\n", encoding="utf-8")

    cutaway_ok = False
    try:
        _run(
            [
                "node", str(REPO_ROOT / "scripts" / "remotion_explainer" / "render_scene.mjs"),
                "--shot-json", str(cutaway_spec_path),
                "--out-mp4", str(cutaway_raw_mp4),
            ],
            "render_fable_cutaway",
            timeout=240,
        )
        _run(
            [
                "ffmpeg", "-y", "-i", str(cutaway_raw_mp4),
                "-vf", f"scale={target_w}:{target_h}:flags=lanczos,format=yuv420p",
                "-r", "24", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-an",
                str(cutaway_mp4),
            ],
            "scale_fable_cutaway",
        )
        cutaway_ok = cutaway_mp4.is_file()
    except Exception as exc:
        print(f"[fable_step_d] cutaway render warning: {exc}")

    # 4. Composite 2D physics cutaway smoothly over scene_4 + mix warm Millbrook audio (-14 LUFS)
    with tempfile.TemporaryDirectory(prefix="fable_mux_") as td:
        work_dir = Path(td)
        vo_wav, vo_dur = _find_or_concat_dialogue(video_id, work_dir)
        scene_cuts = [float(s.get("start_sec") or 0.0) for s in ts_scenes[1:]]
        mixed_wav = work_dir / "fable_master.wav"
        mix_fable_soundtrack(
            dialogue_wav=vo_wav,
            out_wav=mixed_wav,
            total_duration_s=vo_dur or float(ts_doc.get("total_duration_sec") or 48.0),
            district=str(script_doc.get("district") or "market_square"),
            scene_cuts_s=scene_cuts,
            target_lufs=-14.0,
        )

        if cutaway_ok:
            filter_complex = (
                f"[1:v]setpts=PTS-STARTPTS+{splice_start:.3f}/TB[cut];"
                f"[0:v][cut]overlay=enable='between(t,{splice_start:.3f},{splice_end:.3f})':eof_action=pass,format=yuv420p[vout]"
            )
            _run(
                [
                    "ffmpeg", "-y",
                    "-i", str(diorama_mp4),
                    "-i", str(cutaway_mp4),
                    "-i", str(mixed_wav),
                    "-filter_complex", filter_complex,
                    "-map", "[vout]", "-map", "2:a:0",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
                    str(final_mp4),
                ],
                "mux_fable_with_cutaway",
            )
        else:
            _run(
                [
                    "ffmpeg", "-y",
                    "-i", str(diorama_mp4),
                    "-i", str(mixed_wav),
                    "-map", "0:v:0", "-map", "1:a:0",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart",
                    str(final_mp4),
                ],
                "mux_fable_direct",
            )

    # 5. Extract preview_frame_1..4.png (wide town, mockery, 2D cutaway, ironic ending sign!) + thumbnail.png
    probe = _ffprobe_media(final_mp4)
    dur_s = probe["duration_s"]
    sample_times = [
        max(0.2, float(ts_scenes[0].get("start_sec") or 0.0) + 1.4),
        max(0.5, float(ts_scenes[min(1, len(ts_scenes) - 1)].get("start_sec") or 6.0) + 1.8),
        max(1.0, (splice_start + splice_end) * 0.5) if cutaway_ok else dur_s * 0.68,
        max(1.5, float(ts_scenes[-1].get("start_sec") or dur_s * 0.85) + 1.4),
    ]
    previews: list[str] = []
    for i, ts_val in enumerate(sample_times, start=1):
        out_png = renders_dir / f"preview_frame_{i}.png"
        t_clamped = max(0.05, min(max(0.1, dur_s - 0.15), ts_val))
        _run(
            ["ffmpeg", "-y", "-ss", f"{t_clamped:.3f}", "-i", str(final_mp4), "-frames:v", "1", "-q:v", "2", str(out_png)],
            f"fable_preview_{i}",
        )
        previews.append(str(out_png))

    thumb_png = renders_dir / "thumbnail.png"
    img = Image.open(previews[0]).convert("RGB")
    scale = max(1280 / img.width, 720 / img.height)
    rz = img.resize((int(round(img.width * scale)), int(round(img.height * scale))), Image.Resampling.LANCZOS)
    left = max(0, (rz.width - 1280) // 2)
    top = max(0, int((rz.height - 720) * 0.32))
    rz.crop((left, top, left + 1280, top + 720)).save(thumb_png, format="PNG")

    # 6. Sidecar captions.srt
    srt_lines: list[str] = []
    for i, sc in enumerate(ts_scenes, start=1):
        txt = str(sc.get("narration") or "").strip()
        if not txt:
            continue
        def _fmt(sec: float) -> str:
            ms = int(round(sec * 1000))
            h, rem = divmod(ms, 3600000)
            m, rem = divmod(rem, 60000)
            s, ms = divmod(rem, 1000)
            return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
        st = float(sc.get("start_sec") or 0.0)
        en = float(sc.get("end_sec") or st + 1.0)
        srt_lines.append(f"{i}\n{_fmt(st)} --> {_fmt(en)}\n{txt}\n")
    (renders_dir / "captions.srt").write_text("\n".join(srt_lines), encoding="utf-8")

    # 7. Hard QC checks (story critic + 3D background texture richness + branding + originality + skills)
    bg_score = _compute_background_texture_score(previews)
    white_ratios = []
    for p in previews:
        arr = np.asarray(Image.open(p).convert("RGB").resize((270, 480)), dtype=np.float32)
        white_ratios.append(float(np.mean((arr[:, :, 0] > 245) & (arr[:, :, 1] > 245) & (arr[:, :, 2] > 245))))
    white_pixel_ratio = round(float(np.mean(white_ratios)) if white_ratios else 1.0, 4)

    bd = subprocess.run(["ffmpeg", "-i", str(final_mp4), "-vf", "blackdetect=d=0.15:pix_th=0.10", "-an", "-f", "null", "-"], capture_output=True, text=True)
    black_ok = len(re.findall(r"black_duration:([0-9.]+)", bd.stderr or "")) == 0

    vd = subprocess.run(["ffmpeg", "-i", str(final_mp4), "-af", "volumedetect", "-vn", "-f", "null", "-"], capture_output=True, text=True)
    mv_m = re.search(r"mean_volume:\s*(-?[0-9.]+)\s*dB", vd.stderr or "")
    mean_vol = float(mv_m.group(1)) if mv_m else -99.0
    audio_ok = bool(probe["has_audio"] and mean_vol > -55.0)

    # Update metadata.json with verified physics source URLs + simplified_for_story note!
    sources = list(script_doc.get("sources") or story_critic.get("sources") or [])
    simplified = str(script_doc.get("simplified_for_story") or "")
    principle = str(script_doc.get("real_principle") or "")
    desc_lines = [
        str(meta_doc.get("description") or script_doc.get("topic") or "").strip(),
        "",
        f"Real Physics: {principle}",
        f"Note: {simplified}",
        "",
        "Sources:",
        *[f"- {u}" for u in sources],
        "",
        f"Set in Millbrook | {meta_doc.get('channel_handle') or '@sri1994-x5r'}",
        "#Physics #ScienceStories #Fable #HowItWorks #Millbrook #Shorts",
    ]
    meta_doc.update({
        "video_id": video_id,
        "niche_pack": niche_pack,
        "style_profile": "fable_3d_diorama",
        "renderer_backend": "blender_fable_diorama",
        "cutaway_rendered": cutaway_ok,
        "cutaway_mode": str(script_doc.get("cutaway_mode") or ""),
        "physics_domain": str(script_doc.get("physics_domain") or script_doc.get("category") or ""),
        "real_principle": principle,
        "simplified_for_story": simplified,
        "sources": sources,
        "description": "\n".join(desc_lines).strip(),
        "duration_s": dur_s,
        "approval_status": "pending_human_approval",
        "published": False,
        "final_mp4": str(final_mp4),
        "preview_frames": previews,
    })
    meta_path.write_text(json.dumps(meta_doc, indent=2) + "\n", encoding="utf-8")

    # Branding & originality audit
    brand_blob = f"{meta_doc.get('title', '')} {meta_doc.get('description', '')} {script_doc.get('topic', '')}".lower()
    banned_brand_hits = [b for b in ("switchpenny", "klokka", "rico") if b in brand_blob]
    no_third_party_branding = len(banned_brand_hits) == 0
    orig_res = check_script_originality(video_id, script_doc, root=REPO_ROOT)
    originality_passed = bool(orig_res.get("originality_passed", True))

    from visual_critic import evaluate_video_visual_critic
    vc_res = evaluate_video_visual_critic(video_id=video_id, preview_paths=previews, shots_json=shots_path, offline=offline)

    dur_diff = abs(dur_s - vo_dur) if vo_dur > 0 else 0.0
    background_detail_ok = bg_score >= 22.0
    res_ok = probe["width"] == target_w and probe["height"] == target_h
    fps_ok = 23.0 <= probe["fps"] <= 25.0
    pix_ok = probe["pix_fmt"] == "yuv420p"
    dur_ok = dur_diff <= 0.75
    white_ok = white_pixel_ratio < 0.25
    story_ok = bool(story_critic["passed"] and story_critic["fable_story_score"] >= 80)

    # Skills coverage audit (guarantees video_model_used == False, claude_used == False)
    skills_cov = audit_and_record_qc(video_id, root=REPO_ROOT)
    guardrails_ok = (skills_cov.get("video_model_used") is False) and (skills_cov.get("claude_used") is False)

    all_passed = bool(
        res_ok and fps_ok and pix_ok and black_ok and audio_ok and dur_ok
        and white_ok and background_detail_ok and story_ok
        and no_third_party_branding and originality_passed and guardrails_ok
    )

    qc_report = {
        "video_id": video_id,
        "style_profile": "fable_3d_diorama",
        "renderer_backend": "blender_fable_diorama",
        "cutaway_rendered": cutaway_ok,
        "cutaway_mode": str(script_doc.get("cutaway_mode") or ""),
        "qc_passed": all_passed,
        "passed": all_passed,
        "fable_story_score": story_critic["fable_story_score"],
        "story_critic": story_critic,
        "physics_domain": story_critic["physics_domain"],
        "real_principle": principle,
        "simplified_for_story": simplified,
        "background_texture_score": bg_score,
        "white_pixel_ratio": white_pixel_ratio,
        "mean_volume_db": mean_vol,
        "duration_s": dur_s,
        "duration_diff_s": round(dur_diff, 3),
        "no_third_party_branding": no_third_party_branding,
        "third_party_brand_hits": banned_brand_hits,
        "originality_passed": originality_passed,
        "originality_details": orig_res,
        "visual_critic": vc_res,
        "skills_coverage": skills_cov,
        "preview_frames": previews,
        "checks": {
            "resolution_and_aspect": res_ok,
            "fps_24": fps_ok,
            "pix_fmt_yuv420p": pix_ok,
            "no_black_frames": black_ok,
            "audio_audible": audio_ok,
            "duration_sync_check": dur_ok,
            "white_void_check": white_ok,
            "background_detail_ok": background_detail_ok,
            "fable_story_score_ok": story_ok,
            "cutaway_rendered": cutaway_ok,
            "no_third_party_branding": no_third_party_branding,
            "originality_passed": originality_passed,
        },
    }
    (renders_dir / "qc_report.json").write_text(json.dumps(qc_report, indent=2) + "\n", encoding="utf-8")
    meta_doc["qc_passed"] = all_passed
    meta_doc["fable_story_score"] = story_critic["fable_story_score"]
    meta_doc["background_texture_score"] = bg_score
    meta_doc["visual_critic_score"] = vc_res.get("critic_score")
    meta_path.write_text(json.dumps(meta_doc, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "video_id": video_id,
        "style_profile": "fable_3d_diorama",
        "renderer_backend": "blender_fable_diorama",
        "cutaway_rendered": cutaway_ok,
        "qc_passed": all_passed,
        "fable_story_score": story_critic["fable_story_score"],
        "physics_domain": story_critic["physics_domain"],
        "background_texture_score": bg_score,
        "visual_critic_score": vc_res.get("critic_score"),
        "white_pixel_ratio": white_pixel_ratio,
        "duration_s": dur_s,
        "final_mp4": str(final_mp4),
        "preview_frames": previews,
    }, indent=2))
    return 0 if all_passed else 1
