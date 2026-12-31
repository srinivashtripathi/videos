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
    p.add_argument("--tex-dir", default="")
    p.add_argument("--sign-tex", default="")
    p.add_argument("--out-mp4", required=True)
    p.add_argument("--meta-out", required=True)
    p.add_argument("--aspect", default="9:16")
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--frame-step", type=int, default=4)
    p.add_argument("--frame-start", type=int, default=0)
    p.add_argument("--frame-end", type=int, default=0)
    p.add_argument("--out-frames-dir", default="")
    return p.parse_args(argv)


def _aim_camera(cam_obj: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - cam_obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam_obj.rotation_euler = rot_quat.to_euler()


def _set_constant(obj: bpy.types.Object) -> None:
    ad = getattr(obj, "animation_data", None)
    if not ad or not ad.action:
        return
    for fc in ad.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"


def _animate_char(
    char: dict[str, Any],
    frame: int,
    *,
    mode: str,
    phase: float,
    talking: bool,
) -> None:
    head = char["head"]
    arm_l = char["arm_l"]
    arm_r = char["arm_r"]
    mouth = char["mouth"]
    brow_l = char["brow_l"]
    brow_r = char["brow_r"]

    nod = 0.08 * math.sin(phase * 2.2) if talking else 0.02 * math.sin(phase)
    head.rotation_euler = Euler((nod, 0.0, 0.08 * math.sin(phase * 0.9)))
    if mode == "mock_laugh":
        arm_l.rotation_euler = Euler((math.radians(-65 + 14 * math.sin(phase * 4)), 0.0, math.radians(-18)))
        arm_r.rotation_euler = Euler((math.radians(-55 - 14 * math.sin(phase * 4)), 0.0, math.radians(18)))
        brow_l.rotation_euler = Euler((0.0, math.radians(-14), 0.0))
        brow_r.rotation_euler = Euler((0.0, math.radians(14), 0.0))
    elif mode == "shock_defeat":
        arm_l.rotation_euler = Euler((math.radians(-125), 0.0, math.radians(-12)))
        arm_r.rotation_euler = Euler((math.radians(-125), 0.0, math.radians(12)))
        brow_l.location.z = 0.245
        brow_r.location.z = 0.245
    elif mode == "present_calm":
        arm_l.rotation_euler = Euler((math.radians(-30 + 10 * math.sin(phase * 2)), 0.0, 0.0))
        arm_r.rotation_euler = Euler((math.radians(-78 + 8 * math.sin(phase * 2)), 0.0, math.radians(-12)))
        brow_l.location.z = 0.21
        brow_r.location.z = 0.21
    else:
        arm_l.rotation_euler = Euler((math.radians(-12 + 8 * math.sin(phase)), 0.0, 0.0))
        arm_r.rotation_euler = Euler((math.radians(-12 - 8 * math.sin(phase)), 0.0, 0.0))
        brow_l.location.z = 0.21
        brow_r.location.z = 0.21

    open_z = 0.85 if (talking and int(frame // 3) % 2 == 0) else (0.55 if mode == "shock_defeat" else 0.28)
    mouth.scale = (0.95, 0.4, open_z)

    for obj, path in (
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

    for idx, (f0, f1, sc) in enumerate(ranges):
        # Multi-angle camera plan for high retention!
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
            # Rival mockery close-up OTS (centers Brant + his bare ice block cleanly!)
            cam_obj.location = (1.15, -4.95, 1.56)
            cam_data.lens = 28.0
            _aim_camera(cam_obj, (1.12, -0.25, 0.96))
            cam_obj.keyframe_insert(data_path="location", frame=f0)
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=f0)
            cam_data.keyframe_insert(data_path="lens", frame=f0)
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
            # Dramatic low-angle reveal (wool blanket lifted off gleaming ice!)
            cam_obj.location = (-0.55, -4.3, 1.28)
            cam_data.lens = 32.0
            _aim_camera(cam_obj, (-0.85, 0.15, 1.22))
            cam_obj.keyframe_insert(data_path="location", frame=f0)
            cam_obj.keyframe_insert(data_path="rotation_euler", frame=f0)
            cam_data.keyframe_insert(data_path="lens", frame=f0)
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
            _animate_char(mara, ff, mode=m_mode, phase=phase, talking=(idx in (0, 3, 4)))
            _animate_char(brant, ff, mode=b_mode, phase=phase + 1.2, talking=(idx == 1))

    for sk in ("sign_post", "sign_frame", "sign_face", "brant_puddle"):
        _set_constant(hero[sk])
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
            lines.append(f"file '{p.resolve()}'")
            lines.append(f"duration {frame_dur:.6f}")
        lines.append(f"file '{pngs[-1].resolve()}'")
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
