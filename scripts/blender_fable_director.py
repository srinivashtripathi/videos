#!/usr/bin/env python3
"""
Blender 4.x CPU Director for Millbrook 3D Diorama Physics Fables.

Renders the textured miniature town across 5 multi-angle cinematic shots synced to
exact per-scene durations from timestamps.json, animates Mara & Brant + hero props
(wool blanket peel-back, melting rival ice puddle, ironic ending signboard), then
encodes crisp Lanczos-upscaled 1080x1920 H.264 video (ZERO EEVEE, ZERO GPU needed).
"""

from __future__ import annotations

import argparse
import bisect
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import bpy
from mathutils import Euler, Vector

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from blender_town_world import build_millbrook_world  # noqa: E402


RHUBARB_MOUTH_MAP: dict[str, tuple[float, float]] = {
    "X": (0.92, 0.16),
    "A": (0.95, 0.14),
    "B": (1.08, 0.42),
    "C": (1.04, 0.68),
    "D": (1.12, 0.96),
    "E": (0.76, 0.62),
    "F": (0.54, 0.48),
    "G": (0.96, 0.34),
    "H": (0.92, 0.66),
}


def _load_lipsync_lookup(lipsync_json: str) -> tuple[list[int], list[str]] | None:
    if not lipsync_json:
        return None
    p = Path(lipsync_json)
    if not p.is_file():
        return None
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
        chars = doc.get("characters") or {}
        track = chars.get("narrator_roast") or next(iter(chars.values()), None)
        if not track:
            return None
        sorted_cues = sorted(track, key=lambda c: int(c.get("frame", 0)))
        frames = [int(c.get("frame", 0)) for c in sorted_cues]
        shapes = [str(c.get("shape", "X")).upper() for c in sorted_cues]
        return frames, shapes
    except Exception:
        return None


def _lookup_mouth_shape(
    lipsync: tuple[list[int], list[str]] | None,
    frame: int,
) -> tuple[float, float] | None:
    if not lipsync:
        return None
    frames, shapes = lipsync
    if not frames:
        return None
    # lipsync_tracks.json is 0-indexed while Blender frames start at 1
    idx = bisect.bisect_right(frames, max(0, frame - 1)) - 1
    if idx < 0:
        return RHUBARB_MOUTH_MAP["X"]
    return RHUBARB_MOUTH_MAP.get(shapes[idx], RHUBARB_MOUTH_MAP["B"])


def _parse_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    p = argparse.ArgumentParser(description="Render Millbrook 3D fable diorama via Blender CPU Workbench.")
    p.add_argument("--shots-json", required=True)
    p.add_argument("--script-json", required=True)
    p.add_argument("--timestamps-json", required=True)
    p.add_argument("--lipsync-json", default="")
    p.add_argument("--tex-dir", default="")
    p.add_argument("--sign-tex", default="")
    p.add_argument("--out-mp4", required=True)
    p.add_argument("--meta-out", required=True)
    p.add_argument("--aspect", default="9:16")
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--frame-step", type=int, default=2)
    p.add_argument("--frame-start", type=int, default=0)
    p.add_argument("--frame-end", type=int, default=0)
    p.add_argument("--out-frames-dir", default="")
    return p.parse_args(argv)


def _aim_camera(cam_obj: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - cam_obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam_obj.rotation_euler = rot_quat.to_euler()


def _iter_action_fcurves(action: Any) -> list[Any]:
    """Return fcurves for both legacy Blender <=4.3 actions and Blender 4.4+/5.0 slotted actions."""
    if action is None:
        return []
    fcs = getattr(action, "fcurves", None)
    if fcs is not None:
        try:
            return list(fcs)
        except Exception:
            pass
    out: list[Any] = []
    for layer in (getattr(action, "layers", None) or []):
        for strip in (getattr(layer, "strips", None) or []):
            for cb in (getattr(strip, "channelbags", None) or []):
                for fc in (getattr(cb, "fcurves", None) or []):
                    out.append(fc)
    return out


def _set_constant(obj: bpy.types.Object, data_path_filter: str = "") -> None:
    ad = getattr(obj, "animation_data", None)
    if not ad or not ad.action:
        return
    for fc in _iter_action_fcurves(ad.action):
        if data_path_filter and fc.data_path != data_path_filter:
            continue
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"


def _animate_char(
    char: dict[str, Any],
    frame: int,
    *,
    mode: str,
    phase: float,
    talking: bool,
    lipsync: tuple[list[int], list[str]] | None = None,
    blink_offset: int = 0,
    base_z: float = 0.0,
) -> None:
    root = char["root"]
    head = char["head"]
    arm_l = char["arm_l"]
    arm_r = char["arm_r"]
    mouth = char["mouth"]
    brow_l = char["brow_l"]
    brow_r = char["brow_r"]
    eye_l = char.get("eye_l")
    eye_r = char.get("eye_r")
    pupil_l = char.get("pupil_l")
    pupil_r = char.get("pupil_r")

    # Subtle breathing bob so characters never feel frozen
    breath_amp = 0.022 if talking else 0.014
    root.location.z = base_z + breath_amp * math.sin(phase * 0.92)

    # Smooth speech-driven head nod & slight inquisitive yaw sway
    if talking:
        nod = 0.11 * math.sin(phase * 2.15) + 0.04 * math.sin(phase * 4.3)
        yaw = 0.12 * math.sin(phase * 0.85)
        tilt = 0.05 * math.sin(phase * 1.15)
    else:
        nod = 0.03 * math.sin(phase * 0.8)
        yaw = 0.06 * math.sin(phase * 0.55)
        tilt = 0.02 * math.sin(phase * 0.45)
    head.rotation_euler = Euler((nod, tilt, yaw))

    if mode == "mock_laugh":
        arm_l.rotation_euler = Euler((math.radians(-68 + 18 * math.sin(phase * 3.4)), 0.0, math.radians(-18)))
        arm_r.rotation_euler = Euler((math.radians(-58 - 18 * math.sin(phase * 3.4)), 0.0, math.radians(18)))
        brow_l.rotation_euler = Euler((0.0, math.radians(-14), 0.0))
        brow_r.rotation_euler = Euler((0.0, math.radians(14), 0.0))
        brow_l.location.z = 0.215
        brow_r.location.z = 0.215
    elif mode == "shock_defeat":
        tremble = 3.0 * math.sin(phase * 5.2)
        arm_l.rotation_euler = Euler((math.radians(-122 + tremble), 0.0, math.radians(-14)))
        arm_r.rotation_euler = Euler((math.radians(-122 - tremble), 0.0, math.radians(14)))
        brow_l.rotation_euler = Euler((0.0, math.radians(10), 0.0))
        brow_r.rotation_euler = Euler((0.0, math.radians(-10), 0.0))
        brow_l.location.z = 0.25
        brow_r.location.z = 0.25
    elif mode == "present_calm":
        arm_l.rotation_euler = Euler((math.radians(-30 + 12 * math.sin(phase * 1.85)), 0.0, math.radians(-6)))
        arm_r.rotation_euler = Euler((math.radians(-78 + 12 * math.sin(phase * 1.85 + 0.8)), 0.0, math.radians(-14)))
        brow_l.rotation_euler = Euler((0.0, 0.0, 0.0))
        brow_r.rotation_euler = Euler((0.0, 0.0, 0.0))
        brow_l.location.z = 0.21 + (0.014 * math.sin(phase * 1.7) if talking else 0.0)
        brow_r.location.z = 0.21 + (0.014 * math.sin(phase * 1.7) if talking else 0.0)
    else:
        arm_l.rotation_euler = Euler((math.radians(-14 + 9 * math.sin(phase * 0.9)), 0.0, 0.0))
        arm_r.rotation_euler = Euler((math.radians(-14 - 9 * math.sin(phase * 0.9)), 0.0, 0.0))
        brow_l.rotation_euler = Euler((0.0, 0.0, 0.0))
        brow_r.rotation_euler = Euler((0.0, 0.0, 0.0))
        brow_l.location.z = 0.21
        brow_r.location.z = 0.21

    # Periodic natural 3-frame eye blink (offset per character so they never blink in lockstep)
    blink_cycle = (frame + blink_offset) % 76
    is_blink = blink_cycle in (0, 1, 2) and mode != "shock_defeat"
    eye_sz = 0.12 if is_blink else (1.16 if mode == "shock_defeat" else 1.0)
    pupil_sz = 0.08 if is_blink else 1.0
    if eye_l is not None and eye_r is not None:
        eye_l.scale = (1.0, 1.0, eye_sz)
        eye_r.scale = (1.0, 1.0, eye_sz)
        eye_l.keyframe_insert(data_path="scale", frame=frame)
        eye_r.keyframe_insert(data_path="scale", frame=frame)
    if pupil_l is not None and pupil_r is not None:
        pupil_l.scale = (1.0, 1.0, pupil_sz)
        pupil_r.scale = (1.0, 1.0, pupil_sz)
        pupil_l.keyframe_insert(data_path="scale", frame=frame)
        pupil_r.keyframe_insert(data_path="scale", frame=frame)

    # Frame-accurate Rhubarb lip-sync mouth shapes
    rhubarb_dims = _lookup_mouth_shape(lipsync, frame) if talking else None
    if rhubarb_dims is not None:
        mx, mz = rhubarb_dims
    elif talking:
        mx = 0.92 + 0.14 * math.sin(phase * 2.8)
        mz = 0.30 + 0.55 * abs(math.sin(phase * 3.1))
    elif mode == "shock_defeat":
        mx, mz = (0.86, 0.62)
    else:
        mx, mz = (0.92, 0.18)
    mouth.scale = (mx, 0.4, mz)

    for obj, path in (
        (root, "location"),
        (head, "rotation_euler"),
        (arm_l, "rotation_euler"),
        (arm_r, "rotation_euler"),
        (mouth, "scale"),
        (brow_l, "rotation_euler"),
        (brow_r, "rotation_euler"),
        (brow_l, "location"),
        (brow_r, "location"),
    ):
        obj.keyframe_insert(data_path=path, frame=frame)


def main() -> int:
    args = _parse_args()
    script_doc = json.loads(Path(args.script_json).read_text(encoding="utf-8"))
    ts_doc = json.loads(Path(args.timestamps_json).read_text(encoding="utf-8"))
    fps = max(12, int(args.fps))
    step = max(1, int(args.frame_step))

    district = str(script_doc.get("district") or "market_square")
    time_of_day = str(script_doc.get("time_of_day") or "midday_sun")
    sign_text = str(script_doc.get("ironic_ending_sign") or "MILLBROOK")
    video_id = str(script_doc.get("video_id") or "fable")

    # Reset Blender scene cleanly
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0.22

    # Crisp textured miniature-diorama Workbench shading (zero EEVEE!)
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "TEXTURE"
    shading.show_shadows = True
    shading.shadow_intensity = 0.45
    shading.show_cavity = True
    shading.cavity_type = "BOTH"
    shading.cavity_ridge_factor = 0.75
    shading.cavity_valley_factor = 0.85
    shading.show_object_outline = True
    shading.object_outline_color = (0.09, 0.08, 0.07)

    raw_w, raw_h = (540, 960) if args.aspect == "9:16" else (960, 540)
    out_w, out_h = (1080, 1920) if args.aspect == "9:16" else (1920, 1080)
    scene.render.resolution_x = raw_w
    scene.render.resolution_y = raw_h
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.fps = fps
    scene.frame_step = step

    tex_dir = Path(args.tex_dir) if args.tex_dir else (SCRIPT_DIR.parent / ".cache" / "diorama_textures")
    tex_paths = {
        k: str(tex_dir / f"{k}.png")
        for k in ("cobblestone", "plaster_wall", "terracotta_roof", "timber_beam", "wool_burlap", "ice_crystal", "grass_meadow", "awning_red", "awning_blue")
    }
    sign_out = Path(args.sign_tex) if args.sign_tex else (Path(args.out_mp4).resolve().parent / f"sign_{video_id}.png")

    stage_col = bpy.data.collections.new("Millbrook_Stage")
    scene.collection.children.link(stage_col)
    world = build_millbrook_world(
        district=district,
        time_of_day=time_of_day,
        tex_paths=tex_paths,
        sign_tex_path=sign_out,
        topic_id=video_id,
        col=stage_col,
    )

    cam_data = bpy.data.cameras.new("Fable_Cam_Data")
    cam_obj = bpy.data.objects.new("Fable_Cam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    ts_scenes = ts_doc.get("scenes") or []
    total_dur = float(ts_doc.get("total_duration_sec") or sum(float(s.get("duration_sec") or 8.0) for s in ts_scenes))
    total_frames = max(24, int(math.ceil(total_dur * fps)))
    scene.frame_start = 1
    scene.frame_end = total_frames

    # Build frame ranges per scene (5-beat Millbrook arc)
    ranges: list[tuple[int, int, dict[str, Any]]] = []
    cur_f = 1
    for idx, sc in enumerate(ts_scenes):
        sc_d = float(sc.get("duration_sec") or (total_dur / max(1, len(ts_scenes))))
        n_f = max(12, int(round(sc_d * fps)))
        f1 = total_frames if idx == len(ts_scenes) - 1 else min(total_frames, cur_f + n_f - 1)
        ranges.append((cur_f, max(cur_f, f1), sc))
        cur_f = f1 + 1

    hero = world["hero_props"]
    mara = world["mara"]
    brant = world["brant"]
    mara_base_z = float(mara["root"].location.z)
    brant_base_z = float(brant["root"].location.z)
    lipsync = _load_lipsync_lookup(args.lipsync_json)
    if lipsync:
        print(f"Loaded {len(lipsync[0])} Rhubarb lip-sync cues from {args.lipsync_json}")

    for idx, (f0, f1, sc) in enumerate(ranges):
        # Multi-angle camera plan for high retention (every shot has live subtle motion!)
        if idx == 0:
            # Wide establishing push-in across Millbrook cottages, stalls & wool-wrapped ice
            cam_obj.location = (0.0, -7.8, 3.35)
            cam_data.lens = 28.0
            _aim_camera(cam_obj, (0.0, 1.8, 1.45))
            cam_obj.keyframe_insert(data_path="location", frame=f0)
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=f0)
            cam_data.keyframe_insert(data_path="lens", frame=f0)
            cam_obj.location = (-0.85, -5.6, 2.55)
            _aim_camera(cam_obj, (-0.55, 0.35, 1.25))
            cam_obj.keyframe_insert(data_path="location", frame=f1)
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=f1)
        elif idx == 1:
            # Rival mockery close-up OTS with gentle push-in (centers Brant + his bare ice block cleanly!)
            cam_obj.location = (1.15, -4.95, 1.56)
            cam_data.lens = 28.0
            _aim_camera(cam_obj, (1.12, -0.25, 0.96))
            cam_obj.keyframe_insert(data_path="location", frame=f0)
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=f0)
            cam_data.keyframe_insert(data_path="lens", frame=f0)
            cam_obj.location = (0.98, -4.45, 1.48)
            _aim_camera(cam_obj, (1.10, -0.20, 0.98))
            cam_obj.keyframe_insert(data_path="location", frame=f1)
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=f1)
        elif idx == 2:
            # Time-passing wide side sweep (showing rival ice melting!)
            cam_obj.location = (3.6, -5.2, 2.55)
            cam_data.lens = 30.0
            _aim_camera(cam_obj, (0.1, 0.45, 1.18))
            cam_obj.keyframe_insert(data_path="location", frame=f0)
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=f0)
            cam_data.keyframe_insert(data_path="lens", frame=f0)
            cam_obj.location = (2.1, -5.4, 2.25)
            _aim_camera(cam_obj, (-0.2, 0.25, 1.15))
            cam_obj.keyframe_insert(data_path="location", frame=f1)
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=f1)
        elif idx == 3:
            # Dramatic low-angle reveal with slow creeping push (wool blanket lifted off gleaming ice!)
            cam_obj.location = (-0.55, -4.3, 1.28)
            cam_data.lens = 32.0
            _aim_camera(cam_obj, (-0.85, 0.15, 1.22))
            cam_obj.keyframe_insert(data_path="location", frame=f0)
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=f0)
            cam_data.keyframe_insert(data_path="lens", frame=f0)
            cam_obj.location = (-0.72, -3.75, 1.22)
            _aim_camera(cam_obj, (-0.90, 0.18, 1.24))
            cam_obj.keyframe_insert(data_path="location", frame=f1)
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=f1)
        else:
            # Ironic ending signboard reveal + pull-back
            cam_obj.location = (-0.15, -4.1, 2.02)
            cam_data.lens = 38.0
            _aim_camera(cam_obj, (-0.15, -0.45, 1.72))
            cam_obj.keyframe_insert(data_path="location", frame=f0)
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=f0)
            cam_data.keyframe_insert(data_path="lens", frame=f0)
            cam_obj.location = (0.0, -5.8, 2.48)
            _aim_camera(cam_obj, (0.0, 0.2, 1.55))
            cam_obj.keyframe_insert(data_path="location", frame=f1)
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=f1)

        # Hero prop states (shrink rival ice -> puddle; lift wool wrap; reveal ironic signboard!)
        for ff in range(f0, f1 + 1, max(1, step)):
            u = (ff - f0) / max(1, f1 - f0)
            phase = ff * 0.14
            if idx == 0:
                hero["wool_wrap"].location = (-1.45, 0.15, 1.18)
                hero["wool_wrap"].hide_render = False
                hero["brant_ice"].scale = (1.0, 1.0, 1.0)
                hero["brant_puddle"].hide_render = True
                m_mode, b_mode = "present_calm", "idle"
            elif idx == 1:
                hero["wool_wrap"].location = (-1.45, 0.15, 1.18)
                hero["wool_wrap"].hide_render = False
                hero["brant_ice"].scale = (0.95, 0.95, 0.92)
                hero["brant_puddle"].hide_render = True
                m_mode, b_mode = "idle", "mock_laugh"
            elif idx == 2:
                hero["wool_wrap"].location = (-1.45, 0.15, 1.18)
                hero["wool_wrap"].hide_render = False
                sc_ice = max(0.28, 0.92 - u * 0.64)
                hero["brant_ice"].scale = (sc_ice, sc_ice, sc_ice)
                hero["brant_puddle"].hide_render = u < 0.25
                m_mode, b_mode = "idle", "shock_defeat"
            elif idx == 3:
                # Peel wool blanket aside cleanly to reveal gleaming intact ice block!
                hero["wool_wrap"].location = (-2.35, 0.35, 1.08)
                hero["wool_wrap"].hide_render = False
                hero["brant_ice"].scale = (0.12, 0.12, 0.08)
                hero["brant_puddle"].hide_render = False
                m_mode, b_mode = "present_calm", "shock_defeat"
            else:
                hero["wool_wrap"].location = (-2.35, 0.35, 1.08)
                hero["brant_ice"].scale = (0.001, 0.001, 0.001)
                hero["brant_puddle"].hide_render = False
                for sk in ("sign_post", "sign_frame", "sign_face"):
                    hero[sk].hide_render = False
                    hero[sk].keyframe_insert(data_path="hide_render", frame=ff)
                m_mode, b_mode = "present_calm", "shock_defeat"

            if idx < 4:
                for sk in ("sign_post", "sign_frame", "sign_face"):
                    hero[sk].hide_render = True
                    hero[sk].keyframe_insert(data_path="hide_render", frame=ff)

            hero["wool_wrap"].keyframe_insert(data_path="location", frame=ff)
            hero["brant_ice"].keyframe_insert(data_path="scale", frame=ff)
            hero["brant_puddle"].keyframe_insert(data_path="hide_render", frame=ff)
            _animate_char(
                mara, ff, mode=m_mode, phase=phase,
                talking=(idx in (0, 3, 4)), lipsync=lipsync,
                blink_offset=18, base_z=mara_base_z,
            )
            _animate_char(
                brant, ff, mode=b_mode, phase=phase + 1.2,
                talking=(idx == 1), lipsync=lipsync,
                blink_offset=49, base_z=brant_base_z,
            )

    for sk in ("sign_post", "sign_frame", "sign_face", "brant_puddle"):
        _set_constant(hero[sk])
    _set_constant(mara["mouth"], "scale")
    _set_constant(brant["mouth"], "scale")
    _set_constant(cam_data)

    out_mp4 = Path(args.out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    if args.frame_start > 0:
        scene.frame_start = max(1, int(args.frame_start))
    if args.frame_end > 0:
        scene.frame_end = min(total_frames, int(args.frame_end))

    if args.out_frames_dir:
        out_frames = Path(args.out_frames_dir)
        out_frames.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(out_frames / "frame_####")
        bpy.ops.render.render(animation=True)
        pngs_count = len(list(out_frames.glob("frame_*.png")))
        meta = {
            "renderer_backend": "blender_fable_diorama",
            "style_profile": "fable_3d_diorama",
            "district": district,
            "time_of_day": time_of_day,
            "ironic_ending_sign": sign_text,
            "duration_s": round(total_dur, 3),
            "frames_rendered": pngs_count,
            "chunk": [scene.frame_start, scene.frame_end],
            "aspect_ratio": args.aspect,
            "resolution": f"{out_w}x{out_h}",
        }
        Path(args.meta_out).write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(meta, indent=2))
        return 0

    with tempfile.TemporaryDirectory(prefix="millbrook_gp_") as td:
        scene.render.filepath = str(Path(td) / "frame_####")
        bpy.ops.render.render(animation=True)
        pngs = sorted(Path(td).glob("frame_*.png"))
        if not pngs:
            raise RuntimeError("Blender Millbrook rendered zero PNG frames!")

        frame_dur = step / float(fps)
        list_path = Path(td) / "frames.txt"
        lines = []
        for p in pngs:
            safe_p = p.resolve().as_posix().replace("'", "'\\''")
            lines.append(f"file '{safe_p}'")
            lines.append(f"duration {frame_dur:.6f}")
        safe_last = pngs[-1].resolve().as_posix().replace("'", "'\\''")
        lines.append(f"file '{safe_last}'")
        list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

        subprocess.run(
            [
                "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(list_path),
                "-vf", f"scale={out_w}:{out_h}:flags=lanczos,unsharp=3:3:0.35:3:3:0.0,format=yuv420p",
                "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                "-t", f"{total_dur:.3f}", "-an", str(out_mp4),
            ],
            check=True,
        )

    meta = {
        "renderer_backend": "blender_fable_diorama",
        "style_profile": "fable_3d_diorama",
        "district": district,
        "time_of_day": time_of_day,
        "ironic_ending_sign": sign_text,
        "duration_s": round(total_dur, 3),
        "frames_rendered": len(pngs),
        "aspect_ratio": args.aspect,
        "resolution": f"{out_w}x{out_h}",
    }
    Path(args.meta_out).write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
