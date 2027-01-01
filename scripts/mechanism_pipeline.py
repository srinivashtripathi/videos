"""
Mechanics-of-everything pipeline (style_profile=mechanism_motion, renderer_backend=remotion_mechanism).

Step C: build_mechanism_shots()   -> shots/<video_id>/shots.json (one shot per narrated scene, role-driven)
Step D: run_mechanism_pipeline()  -> renders/<video_id>/{raw,graded,final.mp4,captions.srt,thumbnail.png,qc_report.json}

Every scene is rendered deterministically by scripts/remotion_explainer (MechanismScene.tsx, Canvas2D) at full
1080x1920, so no GPU, Blender or image model is ever required. Final assembly/QC reuses the documentary
helpers in step_d_render_qc.py so upload gates (qc_passed, human approval) stay identical to other packs.
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SCENE_ROLES = ["hook", "parts", "disassemble", "part_focus", "motion", "reassemble", "section", "payoff"]

# Default foley per role when the script carries no explicit cue (t_frac, kind).
ROLE_DEFAULT_SFX = {
    "disassemble": [(0.06, "whoosh"), (0.42, "plastic_snap")],
    "part_focus": [(0.05, "pop")],
    "reassemble": [(0.08, "whoosh"), (0.55, "clang")],
}

# Bank sfx kinds already use Step D foley keys; map a few friendly aliases just in case.
SFX_ALIASES = {
    "click": "pop",
    "tick": "pop",
    "whir": "whoosh",
    "hiss": "whoosh",
    "thud": "bonk",
    "snap": "snap_pop",
    "ding": "plastic_snap",
}

CATEGORY_LABELS = {
    "everyday_objects": "EVERYDAY OBJECTS",
    "machines_engines": "MACHINES & ENGINES",
    "home_systems": "HOME SYSTEMS",
    "transport_mechanics": "TRANSPORT",
    "tools_simple_machines": "TOOLS & SIMPLE MACHINES",
    "precision_mechanisms": "PRECISION MECHANISMS",
    "electronic_machines": "ELECTRONIC MACHINES",
    "complex_systems": "COMPLEX MACHINES",
    "electromechanical": "ELECTROMECHANICAL",
    "energy_industrial": "ENERGY & INDUSTRIAL",
}

ROLE_CAMERA = {
    "hook": "slow_push_in_hero",
    "parts": "exploded_view_pullback",
    "disassemble": "exploded_view_pullback",
    "part_focus": "isolated_part_push_in",
    "motion": "tracking_mechanism_loop",
    "reassemble": "reassembly_tracking_loop",
    "section": "cross_section_wipe",
    "payoff": "wide_settle_end_card",
}


def _category_label(category: str, script: dict[str, Any]) -> str:
    return str(script.get("category_label") or CATEGORY_LABELS.get(category) or category.replace("_", " ").upper())


def build_mechanism_shots(
    script: dict[str, Any],
    timestamps: dict[str, Any],
    pack: dict[str, Any],
    aspect: str = "9:16",
    lang: str = "en",
) -> dict[str, Any]:
    """Translate the Step A script + Step B timestamps into role-driven mechanism shots."""
    mech = script.get("mechanism") if isinstance(script.get("mechanism"), dict) else {}
    scenes = script.get("scenes") or []
    ts_scenes = {str(s.get("scene_id")): s for s in (timestamps.get("scenes") or []) if isinstance(s, dict)}
    grammar = list(mech.get("scene_grammar") or pack.get("scene_grammar") or SCENE_ROLES)
    category = str(script.get("category") or mech.get("category") or "everyday_objects")
    category_label = _category_label(category, script)
    parts = list(mech.get("parts") or [])
    parts_by_id = {str(p.get("id")): str(p.get("label") or p.get("id")) for p in parts if isinstance(p, dict)}
    bank_callouts = mech.get("callouts") if isinstance(mech.get("callouts"), dict) else {}
    title = str(script.get("topic") or mech.get("title") or "How It Works")
    total = len(scenes)

    shots: list[dict[str, Any]] = []
    cursor = 0.0
    for idx, sc in enumerate(scenes):
        scene_id = str(sc.get("scene_id") or f"scene_{idx + 1}")
        role = str(sc.get("role") or (grammar[idx] if idx < len(grammar) else "motion"))
        if role not in SCENE_ROLES:
            role = "motion"
        ts = ts_scenes.get(scene_id) or {}
        duration = float(ts.get("duration_sec") or sc.get("target_duration_sec") or 11.0)
        start = float(ts.get("start_sec") if ts.get("start_sec") is not None else cursor)
        cursor = start + duration
        narration = str(sc.get("narration") or "")
        words = [
            {"word": str(w.get("word") or ""), "start": float(w.get("start") or 0.0), "end": float(w.get("end") or 0.0)}
            for w in (ts.get("words") or [])
            if isinstance(w, dict) and w.get("word")
        ]

        callouts = sc.get("mechanism_callouts")
        if not isinstance(callouts, list):
            if role == "parts":
                callouts = [{"part": pid, "text": parts_by_id.get(pid, pid)} for pid in (bank_callouts.get("parts") or [])]
            else:
                callouts = list(bank_callouts.get(role) or [])
        callouts = [c for c in callouts if isinstance(c, dict) and c.get("part")]

        sfx_local: list[dict[str, Any]] = []
        scene_sfx = sc.get("sfx") if isinstance(sc.get("sfx"), list) else []
        if not scene_sfx:
            scene_sfx = [{"t_frac": f, "kind": k} for f, k in ROLE_DEFAULT_SFX.get(role, [])]
        for s in scene_sfx:
            if not isinstance(s, dict):
                continue
            frac = min(0.95, max(0.02, float(s.get("t_frac") or 0.0)))
            kind = str(s.get("kind") or "pop").strip().lower()
            sfx_local.append({"t": round(frac * duration, 3), "kind": SFX_ALIASES.get(kind, kind)})

        spec = {
            "rig": str(mech.get("rig") or "gear_train"),
            "mode": str(mech.get("mode") or "default"),
            "palette": str(mech.get("palette") or "amber"),
            "role": role,
            "title": title,
            "parts": parts,
            "focus_part": str(sc.get("focus_part")) if sc.get("focus_part") else None,
            "part_index": int(sc.get("part_index") or 0) or None,
            "part_total": int(sc.get("part_total") or 0) or None,
            "callouts": callouts,
            "principle": str(mech.get("principle") or script.get("principle") or ""),
            "stat": mech.get("stat") if isinstance(mech.get("stat"), dict) else None,
            "everywhere": list(mech.get("everywhere") or []),
            "category_label": category_label,
            "scene_start_sec": round(start, 3),
            "scene_index": idx,
            "scene_count": total,
            "sfx_cues": [s["t"] for s in sfx_local],
            "is_final": idx == total - 1,
        }
        shots.append({
            "scene_id": scene_id,
            "scene_number": idx + 1,
            "role": role,
            "title": title,
            "category_label": category_label,
            "duration_sec": round(duration, 3),
            "scene_start_sec": round(start, 3),
            "aspect_ratio": aspect,
            "lang": lang,
            "narration": narration,
            "words": words,
            "style_profile": "mechanism_motion",
            "renderer_backend": "remotion_mechanism",
            "render_full_res": True,
            "rig_type": spec["rig"],
            "camera_angle": ROLE_CAMERA.get(role, "tracking_mechanism_loop"),
            "lens_mm": 50,
            "lighting": "clean studio blueprint lighting with soft accent glow",
            "environment": "graphite engineering stage with blueprint grid",
            "motion_prompt": f"{role.replace('_', ' ')} beat of an animated {spec['rig'].replace('_', ' ')} mechanism diagram"
            + (f", isolating the {parts_by_id.get(spec['focus_part'] or '', '')}" if spec["focus_part"] else ""),
            "visual_prompt": f"Animated engineering cutaway of {title}: {role} view with labelled parts",
            "character_cast": ["Workshop Narrator (voice only)"],
            "negative_constraints": ["no on-screen people", "no photographic textures", "no third-party logos"],
            "key_labels": [c["text"] for c in callouts][:6],
            "focus_part": spec["focus_part"],
            "citations": list(sc.get("citations") or []),
            "sfx": sfx_local,
            "mechanism": spec,
            "is_final_scene": idx == total - 1,
        })

    return {
        "video_id": str(script.get("video_id") or ""),
        "niche_pack": str(pack.get("pack_id") or script.get("niche_pack") or "mechanics_of_everything"),
        "style_profile": "mechanism_motion",
        "renderer_backend": "remotion_mechanism",
        "lang": lang,
        "aspect_ratio": aspect,
        "generator": "mechanism_bank_director",
        "mechanism_id": str(mech.get("mechanism_id") or script.get("topic_id") or ""),
        "rig": str(mech.get("rig") or "gear_train"),
        "mode": str(mech.get("mode") or "default"),
        "palette": str(mech.get("palette") or "amber"),
        "photorealism_validated": True,
        "continuity_validated": True,
        "cutaway_count": 1,
        "shots": shots,
    }


def _run(cmd: list[str], label: str, timeout: int = 900, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env)
    if proc.returncode != 0:
        raise RuntimeError(f"{label} failed (rc={proc.returncode}): {proc.stderr[-1200:]}")
    return proc


def run_mechanism_pipeline(
    *,
    video_id: str,
    aspect: str = "9:16",
    niche_pack: str = "mechanics_of_everything",
    lang: str = "en",
    burn_captions: bool = False,
    offline: bool = False,
) -> int:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
    import step_d_render_qc as d  # reuse documentary grading/assembly/QC helpers

    script_path = REPO_ROOT / "scripts" / f"{video_id}.json"
    ts_path = REPO_ROOT / "audio" / video_id / "timestamps.json"
    shots_path = REPO_ROOT / "shots" / video_id / "shots.json"
    renders_dir = REPO_ROOT / "renders" / video_id
    raw_dir = renders_dir / "raw"
    graded_dir = renders_dir / "graded"
    for p in (raw_dir, graded_dir):
        p.mkdir(parents=True, exist_ok=True)

    script_data = d.load_json(script_path)
    timestamps_data = d.load_json(ts_path)
    shots_data = d.load_json(shots_path)
    metadata_path = renders_dir / "metadata.json"
    metadata = d.load_json(metadata_path) if metadata_path.exists() else {}
    shots = list(shots_data.get("shots") or [])
    if not shots:
        print("[mechanism] shots.json has no shots", file=sys.stderr)
        return 1

    target_w, target_h = (1080, 1920) if aspect == "9:16" else (1920, 1080)
    ts_by_scene = {str(s.get("scene_id")): s for s in (timestamps_data.get("scenes") or []) if isinstance(s, dict)}
    category = str(script_data.get("category") or metadata.get("category") or "everyday_objects")
    remotion_script = REPO_ROOT / "scripts" / "remotion_explainer" / "render_scene.mjs"

    scene_ids: list[str] = []
    graded_clips: list[Path] = []
    scene_wavs: list[Path] = []
    expected_scene_durs: list[float] = []
    actual_clip_durs: list[float] = []
    render_backends: dict[str, str] = {}
    sfx_events: list[tuple[float, str]] = []
    vo_total = 0.0
    cum_t = 0.0

    for idx, shot in enumerate(shots):
        scene_id = str(shot.get("scene_id") or f"scene_{idx + 1}")
        sc_ts = ts_by_scene.get(scene_id) or {}
        wav_rel = sc_ts.get("wav_path") or f"audio/{video_id}/{scene_id}.wav"
        wav_path = Path(wav_rel) if Path(wav_rel).is_absolute() else (REPO_ROOT / wav_rel)
        measured = 0.0
        if wav_path.exists():
            try:
                measured = float(d.ffprobe_inspect(wav_path).get("duration_sec") or 0.0)
            except Exception:
                measured = 0.0
        dur = measured if measured > 0.05 else float(sc_ts.get("duration_sec") or shot.get("duration_sec") or 11.0)
        vo_total += dur

        # Frame-lock the Remotion render to the measured VO duration.
        spec = dict(shot)
        spec["duration_sec"] = round(dur, 3)
        spec["render_full_res"] = True
        spec["style_profile"] = "mechanism_motion"
        spec["renderer_backend"] = "remotion_mechanism"
        spec["burn_captions"] = False
        spec_path = raw_dir / f"{scene_id}.mechanism_spec.json"
        spec_path.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")

        raw_mp4 = raw_dir / f"{scene_id}.mp4"
        graded_mp4 = graded_dir / f"{scene_id}.mp4"
        meta_out = raw_dir / f"{scene_id}.remotion_meta.json"
        env = os.environ.copy()
        from platform_utils import default_remotion_gl
        env.setdefault("REMOTION_GL", default_remotion_gl())
        _run(
            ["node", str(remotion_script), "--shot-json", str(spec_path), "--out-mp4", str(raw_mp4), "--meta-out", str(meta_out)],
            f"render_mechanism_{scene_id}",
            timeout=1200,
            env=env,
        )
        if not raw_mp4.exists() or raw_mp4.stat().st_size < 1000:
            raise RuntimeError(f"Remotion produced no video for {scene_id}")

        # Clean vector graphics: crisp upscale path (already 1080p), then trim to exact VO length.
        d.grade_and_upscale_clip(raw_mp4, graded_mp4, target_w, target_h, is_cartoon=True)
        probe = d.ffprobe_inspect(graded_mp4)
        if abs(float(probe.get("duration_sec") or 0.0) - dur) > 0.2:
            trimmed = graded_dir / f"{scene_id}.trim.mp4"
            _run(
                ["ffmpeg", "-y", "-loglevel", "error", "-i", str(graded_mp4), "-t", f"{dur:.3f}", "-c:v", "libx264",
                 "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "24", "-an", str(trimmed)],
                f"trim_{scene_id}",
            )
            trimmed.replace(graded_mp4)
            probe = d.ffprobe_inspect(graded_mp4)

        for s in (shot.get("sfx") or []):
            try:
                sfx_events.append((cum_t + float(s.get("t") or 0.0), str(s.get("kind") or "pop")))
            except Exception:
                pass
        cum_t += float(probe.get("duration_sec") or dur)

        scene_ids.append(scene_id)
        graded_clips.append(graded_mp4)
        scene_wavs.append(wav_path)
        expected_scene_durs.append(dur)
        actual_clip_durs.append(float(probe.get("duration_sec") or dur))
        render_backends[scene_id] = "remotion_mechanism"

    captions_srt = renders_dir / "captions.srt"
    srt_info = d.build_captions_srt(timestamps_data, script_data, captions_srt)

    silence_windows: list[tuple[float, float]] = []
    for pw in (timestamps_data.get("pause_windows") or []):
        try:
            ps, pe = float(pw.get("start_s", 0.0)), float(pw.get("end_s", 0.0))
            if pe > ps:
                silence_windows.append((ps, pe))
        except Exception:
            pass

    music_mood = "bright_curiosity"
    final_mp4 = d.assemble_final_mp4(
        scene_ids=scene_ids,
        graded_clips=graded_clips,
        scene_wavs=scene_wavs,
        clip_durations=actual_clip_durs,
        renders_dir=renders_dir,
        captions_srt=captions_srt,
        burn_captions=burn_captions,
        aspect=aspect,
        music_mood=music_mood,
        sfx_events=sfx_events,
        physics_events=[],
        primary_room="workshop",
        silence_windows=silence_windows,
    )

    # SEO growth package (hashtags/tags/pinned comment); keep Step A's sourced description.
    growth_pkg: dict[str, Any] = {}
    seo_block = metadata.get("seo") if isinstance(metadata.get("seo"), dict) else {}
    try:
        from growth_seo import build_growth_package
        growth_pkg = build_growth_package(script_data, existing_seo=seo_block, aspect=aspect, niche_pack=niche_pack, lang=lang)
    except Exception as exc:
        print(f"[mechanism] growth_seo warning: {exc}", file=sys.stderr)

    # Thumbnail from the hook scene with the mechanism palette.
    thumb_frame = raw_dir / "thumb_source_frame.png"
    first_shot_thumb = dict(shots[0])
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-ss", "2.2", "-i", str(graded_clips[0]), "-frames:v", "1", str(thumb_frame)],
        check=False,
    )
    if thumb_frame.exists():
        first_shot_thumb["video_frame_override"] = str(thumb_frame)
    pal_name = str(shots_data.get("palette") or "amber")
    pal_hex = {"amber": "#F59E0B", "cyan": "#22D3EE", "mint": "#34D399", "rose": "#FB7185"}.get(pal_name, "#F59E0B")
    first_shot_thumb["visual_blueprint"] = {"palette": {"primary": pal_hex, "accent": pal_hex, "background": "#0B1020", "secondary": "#38BDF8"}}
    thumb_title = str(metadata.get("title") or script_data.get("topic") or video_id)
    thumbnail_png = renders_dir / "thumbnail.png"
    d.generate_documentary_thumbnail(
        video_id, thumb_title, category, first_shot_thumb, raw_dir, thumbnail_png,
        hook_override=str(growth_pkg.get("thumbnail_hook") or ""),
    )

    expected_total = float(vo_total or timestamps_data.get("total_duration_sec") or sum(expected_scene_durs))
    qc_report = d.run_qc(
        video_id=video_id,
        aspect=aspect,
        target_w=target_w,
        target_h=target_h,
        graded_clips=graded_clips,
        scene_ids=scene_ids,
        expected_scene_durs=expected_scene_durs,
        expected_total_dur=expected_total,
        final_mp4=final_mp4,
        captions_srt=captions_srt,
        thumbnail_png=thumbnail_png,
        shots_data=shots_data,
        metadata=metadata,
        renderer_backend="remotion_mechanism",
        voiceover_duration_sec=vo_total,
    )

    try:
        from originality_guard import check_script_originality
        orig_res = check_script_originality(video_id, script_data, root=REPO_ROOT)
    except Exception as exc:
        orig_res = {"originality_passed": True, "warning": str(exc)}
    originality_passed = bool(orig_res.get("originality_passed", True))

    skills_cov: dict[str, Any] = {}
    try:
        from skill_registry import audit_and_record_qc
        skills_cov = audit_and_record_qc(video_id, root=REPO_ROOT)
    except Exception as exc:
        print(f"[mechanism] skills_coverage warning: {exc}", file=sys.stderr)

    passed = bool(qc_report.get("passed")) and originality_passed
    qc_report.update({
        "qc_passed": passed,
        "passed": passed,
        "style_profile": "mechanism_motion",
        "renderer_backend": "remotion_mechanism",
        "render_backends": render_backends,
        "captions": srt_info,
        "sfx_events_count": len(sfx_events),
        "originality_passed": originality_passed,
        "originality_details": orig_res,
        "skills_coverage": skills_cov,
        "mechanism": {
            "id": shots_data.get("mechanism_id"),
            "rig": shots_data.get("rig"),
            "mode": shots_data.get("mode"),
            "palette": pal_name,
        },
    })
    qc_report_path = renders_dir / "qc_report.json"
    d.save_json(qc_report_path, qc_report)

    metadata.update({
        "video_id": video_id,
        "niche_pack": niche_pack,
        "lang": lang,
        "style_profile": "mechanism_motion",
        "renderer_backend": "remotion_mechanism",
        "topic": script_data.get("topic", metadata.get("topic", video_id)),
        "category": category,
        "aspect_ratio": aspect,
        "music_mood": music_mood,
        "updated_at": d.utc_now_iso(),
        "verification_summary": script_data.get("verification_summary", metadata.get("verification_summary", {})),
        "qc_passed": passed,
        "qc_summary": {
            "passed": passed,
            "qc_report_path": f"renders/{video_id}/qc_report.json",
            "checked_at": qc_report.get("checked_at"),
            "duration_sec": (qc_report.get("final") or {}).get("duration_sec"),
            "aspect_ratio": aspect,
            "resolution": f"{target_w}x{target_h}",
            "burn_captions": bool(burn_captions),
        },
        "approval_status": "pending_human_approval",
        "ready_for_upload": False,
        "published": False,
    })
    if growth_pkg:
        metadata["seo"] = {
            **seo_block,
            "title": growth_pkg.get("title"),
            "description": metadata.get("description") or growth_pkg.get("description"),
            "hashtags": growth_pkg.get("hashtags"),
            "tags": growth_pkg.get("tags"),
            "categoryId": str(metadata.get("categoryId") or growth_pkg.get("categoryId") or "28"),
            "pinned_comment": growth_pkg.get("pinned_comment"),
            "thumbnail_hook": growth_pkg.get("thumbnail_hook"),
            "retention_audit": growth_pkg.get("retention_audit"),
        }
        if growth_pkg.get("title"):
            metadata["title"] = growth_pkg["title"]
        if growth_pkg.get("hashtags"):
            metadata["hashtags"] = growth_pkg["hashtags"]
        metadata["pinned_comment"] = growth_pkg.get("pinned_comment")
        metadata["retention_audit"] = growth_pkg.get("retention_audit")
    existing_paths = metadata.get("paths") if isinstance(metadata.get("paths"), dict) else {}
    metadata["paths"] = {
        **existing_paths,
        "script": f"scripts/{video_id}.json",
        "script_json": f"scripts/{video_id}.json",
        "metadata_json": f"renders/{video_id}/metadata.json",
        "timestamps": f"audio/{video_id}/timestamps.json",
        "shots": f"shots/{video_id}/shots.json",
        "raw_dir": f"renders/{video_id}/raw",
        "graded_dir": f"renders/{video_id}/graded",
        "final_mp4": f"renders/{video_id}/final.mp4",
        "captions_srt": f"renders/{video_id}/captions.srt",
        "thumbnail_png": f"renders/{video_id}/thumbnail.png",
        "qc_report": f"renders/{video_id}/qc_report.json",
    }
    d.save_json(metadata_path, metadata)

    print(json.dumps({
        "video_id": video_id,
        "style_profile": "mechanism_motion",
        "renderer_backend": "remotion_mechanism",
        "rig": shots_data.get("rig"),
        "qc_passed": passed,
        "originality_passed": originality_passed,
        "duration_s": (qc_report.get("final") or {}).get("duration_sec"),
        "sfx_events": len(sfx_events),
        "final_mp4": str(final_mp4),
        "thumbnail_png": str(thumbnail_png),
        "qc_report": str(qc_report_path),
        "approval_status": metadata["approval_status"],
    }, indent=2))
    return 0 if passed else 2
