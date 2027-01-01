#!/usr/bin/env python3
"""
Headless CPU-Only Blender Grease Pencil 3D-to-2D Rico Animations Engine.

Compatible with Blender 3.x / 4.0-4.2 (GPENCIL + GP_LINEART + GP_NOISE) and
Blender 4.3+ (GREASEPENCIL + GREASE_PENCIL_LINEART + GREASE_PENCIL_NOISE).

Runs headlessly on GPU-less ubuntu-latest via:
  LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a blender -b --python scripts/blender_rico_3d2d.py -- \
    --shot-json shots/<video_id>/shots.json \
    --cast-json cast/characters.json \
    --physics-track shots/<video_id>/physics_track.json \
    --physics-events shots/<video_id>/physics_events.json \
    --prosody-json audio/<video_id>/prosody.json \
    --out-mp4 renders/<video_id>/raw/rico_blender_raw.mp4 \
    --meta-out renders/<video_id>/raw/render_meta.json \
    --aspect 9:16 --fps 24
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import bpy
from mathutils import Euler, Vector

IS_BLENDER_43 = bpy.app.version >= (4, 3, 0)
TABLE_ROOMS = {
    "dining_table",
    "coffee_shop",
    "kitchen_chaos",
    "office_cubicle",
    "cinema_booth",
    "bank_counter",
}

PALETTES = {
    "outdoor_parchment": {
        "wall": "#F2EED8",
        "floor": "#D9D2B0",
        "trim": "#C2BA96",
        "table_top": "#9B7050",
        "table_leg": "#64452E",
        "window": "#D6E8F0",
    },
    "interior_olive": {
        "wall": "#E8E3CD",
        "floor": "#C7C0A8",
        "trim": "#B5AE96",
        "table_top": "#9A6E4D",
        "table_leg": "#5D402B",
        "window": "#D3E5EE",
    },
    "office_warm": {
        "wall": "#DDD9C5",
        "floor": "#B8B29F",
        "trim": "#A5A08E",
        "table_top": "#8F6A4C",
        "table_leg": "#4C3727",
        "window": "#D4E7F2",
    },
    "night_dread": {
        "wall": "#6E7680",
        "floor": "#4A5058",
        "trim": "#5B626B",
        "table_top": "#6D6158",
        "table_leg": "#3E3530",
        "window": "#8DA2B5",
    },
    "gym_muted": {
        "wall": "#E2E0CE",
        "floor": "#B9B7A6",
        "trim": "#ABA998",
        "table_top": "#96765C",
        "table_leg": "#5D4634",
        "window": "#D6E6EE",
    },
}

RHUBARB_MOUTH_PARAMS: dict[str, tuple[float, float, bool, bool, float]] = {
    # shape: (scale_x, scale_z, show_teeth, show_tongue, tongue_z_offset)
    "X": (0.72, 0.10, False, False, 0.0),
    "A": (0.95, 0.12, False, False, 0.0),
    "B": (1.15, 0.35, True, False, 0.0),
    "C": (1.05, 0.62, True, True, -0.025),
    "D": (1.15, 1.00, True, True, -0.032),
    "E": (0.72, 0.75, False, True, -0.022),
    "F": (0.45, 0.52, False, False, 0.0),
    "G": (0.95, 0.38, True, False, 0.0),
    "H": (1.02, 0.72, True, True, 0.005),
}


def parse_cli_args() -> argparse.Namespace:
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Render Rico 3D-to-2D Grease Pencil MP4")
    parser.add_argument("--shot-json", required=True)
    parser.add_argument("--cast-json", default="cast/characters.json")
    parser.add_argument("--physics-track", default="")
    parser.add_argument("--physics-events", default="")
    parser.add_argument("--prosody-json", default="")
    parser.add_argument("--lipsync-json", default="")
    parser.add_argument("--out-mp4", required=True)
    parser.add_argument("--meta-out", default="")
    parser.add_argument("--aspect", default="9:16", choices=["9:16", "16:9"])
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--watermark", default="@sri1994-x5r")
    parser.add_argument("--frame-step", type=int, default=1)
    return parser.parse_args(argv)


def hex_to_rgba(hx: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    h = str(hx or "#999999").strip().lstrip("#")
    if len(h) != 6:
        return (0.6, 0.6, 0.6, alpha)
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    return (r, g, b, alpha)


def srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear_rgba(hx: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    r, g, b, a = hex_to_rgba(hx, alpha)
    return (srgb_to_linear(r), srgb_to_linear(g), srgb_to_linear(b), a)


def normalize_rico_hex(raw: str | None) -> str:
    h = str(raw or "").strip().lower()
    if h in ("#e8e4d3", "#b8b49e", "#58636d", "#8e6b6b", "#5c6f5b"):
        return h
    h6 = h.lstrip("#")
    if len(h6) == 6:
        try:
            r, g, b = int(h6[0:2], 16), int(h6[2:4], 16), int(h6[4:6], 16)
            if r > g + 35 and r > b + 20:
                return "#8E6B6B"
            if b > r + 25 and b >= g:
                return "#58636D"
            if g > r + 20 and g > b + 20:
                return "#5C6F5B"
            if r > 190 and g > 165 and b < 130:
                return "#B8B49E"
        except ValueError:
            pass
    return "#58636D"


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
    layers = getattr(action, "layers", None) or []
    for layer in layers:
        for strip in (getattr(layer, "strips", None) or []):
            for cb in (getattr(strip, "channelbags", None) or []):
                for fc in (getattr(cb, "fcurves", None) or []):
                    out.append(fc)
    return out


def make_mat(name: str, hx: str, alpha: float = 1.0) -> bpy.types.Material:
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=name)
    rgba = hex_to_linear_rgba(hx, alpha)
    mat.diffuse_color = rgba
    if bpy.app.version < (5, 0, 0) and hasattr(mat, "use_nodes"):
        try:
            mat.use_nodes = True
        except Exception:
            pass
    nt = getattr(mat, "node_tree", None)
    if nt is not None and getattr(nt, "nodes", None) is not None:
        bsdf = nt.nodes.get("Principled BSDF")
        if bsdf is not None:
            if "Base Color" in bsdf.inputs:
                bsdf.inputs["Base Color"].default_value = rgba
            if "Roughness" in bsdf.inputs:
                bsdf.inputs["Roughness"].default_value = 0.85
            if alpha < 0.99 and "Alpha" in bsdf.inputs:
                bsdf.inputs["Alpha"].default_value = alpha
    if alpha < 0.99 and hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    return mat


def link_to_col(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def set_smooth(obj: bpy.types.Object) -> None:
    if obj.type != "MESH" or not obj.data.polygons:
        return
    vals = [True] * len(obj.data.polygons)
    obj.data.polygons.foreach_set("use_smooth", vals)
    obj.data.update()


def set_keyframe_interp_constant(obj: bpy.types.Object | bpy.types.Key) -> None:
    ad = getattr(obj, "animation_data", None)
    if not ad or not ad.action:
        return
    for fc in _iter_action_fcurves(ad.action):
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"


def add_uv_sphere(name: str, radius: float, loc: tuple[float, float, float], scale: tuple[float, float, float], mat: bpy.types.Material, col: bpy.types.Collection, segs: int = 18, rings: int = 12) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=radius, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    obj.data.materials.append(mat)
    set_smooth(obj)
    link_to_col(obj, col)
    return obj


def add_box(name: str, size: tuple[float, float, float], loc: tuple[float, float, float], mat: bpy.types.Material, col: bpy.types.Collection, rot: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    obj.data.materials.append(mat)
    link_to_col(obj, col)
    return obj


def add_cylinder(name: str, radius: float, depth: float, loc: tuple[float, float, float], mat: bpy.types.Material, col: bpy.types.Collection, rot: tuple[float, float, float] = (0.0, 0.0, 0.0), verts: int = 14) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    set_smooth(obj)
    link_to_col(obj, col)
    return obj


def _eval_quad_bezier(pts: list[tuple[float, float, float]], n: int = 7) -> list[tuple[float, float, float]]:
    if len(pts) < 3:
        return pts
    p0, p1, p2 = pts[0], pts[1], pts[2]
    out: list[tuple[float, float, float]] = []
    for i in range(n):
        t = i / float(max(1, n - 1))
        mt = 1.0 - t
        out.append((
            mt * mt * p0[0] + 2.0 * mt * t * p1[0] + t * t * p2[0],
            mt * mt * p0[1] + 2.0 * mt * t * p1[1] + t * t * p2[1],
            mt * mt * p0[2] + 2.0 * mt * t * p1[2] + t * t * p2[2],
        ))
    return out


def add_rubber_hose_curve(name: str, pts: list[tuple[float, float, float]], bevel: float, mat: bpy.types.Material, col: bpy.types.Collection) -> bpy.types.Object:
    curve_data = bpy.data.curves.new(name=f"{name}_data", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = bevel
    curve_data.bevel_resolution = 3
    if hasattr(curve_data, "use_fill_caps"):
        curve_data.use_fill_caps = True
    sampled = _eval_quad_bezier(pts, 7)
    spline = curve_data.splines.new(type="POLY")
    spline.points.add(len(sampled) - 1)
    for i, p in enumerate(sampled):
        spline.points[i].co = (p[0], p[1], p[2], 1.0)
    obj = bpy.data.objects.new(name, curve_data)
    obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj


def update_curve_points(curve_obj: bpy.types.Object, pts: list[tuple[float, float, float]], frame: int) -> None:
    spline = curve_obj.data.splines[0]
    sampled = _eval_quad_bezier(pts, len(spline.points))
    for i, p in enumerate(sampled):
        pt = spline.points[i]
        pt.co = (p[0], p[1], p[2], 1.0)
        pt.keyframe_insert(data_path="co", frame=frame)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup_workbench_and_gp(scene: bpy.types.Scene, width: int, height: int, fps: int) -> None:
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.55

    sh = scene.display.shading
    sh.light = "STUDIO"
    sh.color_type = "MATERIAL"
    sh.show_shadows = True
    sh.shadow_intensity = 0.14
    sh.show_object_outline = False
    sh.show_cavity = False
    if hasattr(sh, "show_specular_highlight"):
        sh.show_specular_highlight = False
    if hasattr(sh, "studio_light"):
        try:
            sh.studio_light = "Default"
        except Exception:
            pass


def build_grease_pencil_lineart(scene: bpy.types.Scene, stage_col: bpy.types.Collection, cam: bpy.types.Object) -> None:
    """Attach global Line Art + 8fps Noise line-boil modifier (Blender 3.x/4.0-4.2/4.3+/5.0+ safe)."""
    ink_mat = bpy.data.materials.new(name="Rico_GP_Ink")
    if hasattr(bpy.data.materials, "create_gpencil_data"):
        try:
            bpy.data.materials.create_gpencil_data(ink_mat)
        except Exception:
            pass
    if getattr(ink_mat, "grease_pencil", None) is not None:
        ink_mat.grease_pencil.color = hex_to_linear_rgba("#1A1A18", 1.0)
        ink_mat.grease_pencil.show_stroke = True
        ink_mat.grease_pencil.show_fill = False

    if IS_BLENDER_43:
        gp_coll = getattr(bpy.data, "grease_pencils_v3", None) or getattr(bpy.data, "grease_pencils", None)
        if gp_coll is None:
            return
        gp_data = gp_coll.new("Rico_LineArt_Data")
        gp_obj = bpy.data.objects.new("Rico_LineArt", gp_data)
        scene.collection.objects.link(gp_obj)
        gp_data.materials.append(ink_mat)
        layer = gp_data.layers.new("Lines")
        if hasattr(layer, "frames") and len(layer.frames) == 0:
            try:
                layer.frames.new(1)
            except Exception:
                pass
        la = None
        for mod_type in ("LINEART", "GREASE_PENCIL_LINEART"):
            try:
                la = gp_obj.modifiers.new(name="LineArt", type=mod_type)
                break
            except Exception:
                continue
        if la is not None:
            if hasattr(la, "source_type"):
                la.source_type = "COLLECTION"
            if hasattr(la, "source_collection"):
                la.source_collection = stage_col
            if hasattr(la, "target_layer"):
                la.target_layer = getattr(layer, "name", "Lines")
            if hasattr(la, "target_material"):
                la.target_material = ink_mat
            if hasattr(la, "thickness"):
                la.thickness = 14
            if hasattr(la, "crease_threshold"):
                la.crease_threshold = math.radians(135)
            for flag in ("use_contour", "use_crease", "use_material", "use_intersection"):
                if hasattr(la, flag):
                    setattr(la, flag, True)
            if hasattr(la, "use_custom_camera") and hasattr(la, "source_camera"):
                la.use_custom_camera = True
                la.source_camera = cam
        ns = None
        for mod_type in ("GREASE_PENCIL_NOISE", "NOISE"):
            try:
                ns = gp_obj.modifiers.new(name="InkBoil", type=mod_type)
                break
            except Exception:
                continue
        if ns is not None:
            if hasattr(ns, "factor"):
                ns.factor = 0.08
            if hasattr(ns, "factor_thickness"):
                ns.factor_thickness = 0.14
            if hasattr(ns, "use_random"):
                ns.use_random = True
            if hasattr(ns, "step"):
                ns.step = 3
    else:
        gp_data = bpy.data.grease_pencils.new("Rico_LineArt_Data")
        gp_obj = bpy.data.objects.new("Rico_LineArt", gp_data)
        scene.collection.objects.link(gp_obj)
        gp_data.materials.append(ink_mat)
        layer = gp_data.layers.new("Lines", set_active=True)
        layer.frames.new(1)
        la = gp_obj.grease_pencil_modifiers.new(name="LineArt", type="GP_LINEART")
        la.source_type = "COLLECTION"
        la.source_collection = stage_col
        la.target_layer = getattr(layer, "info", "Lines")
        la.target_material = ink_mat
        la.thickness = 11
        la.crease_threshold = math.radians(135)
        la.use_contour = True
        la.use_crease = True
        la.use_material = True
        la.use_intersection = True
        la.use_custom_camera = True
        la.source_camera = cam
        ns = gp_obj.grease_pencil_modifiers.new(name="InkBoil", type="GP_NOISE")
        ns.factor = 0.05
        ns.factor_thickness = 0.10
        ns.use_random = True
        ns.step = 3


class RicoCharacter3D:
    """Procedural 3D Rico Bean-Stickman Rig built purely in bpy."""

    def __init__(
        self,
        name: str,
        x_pos: float,
        facing_sign: float,
        accent_hex: str,
        accessories: list[str],
        height_scale: float,
        col: bpy.types.Collection,
    ) -> None:
        self.name = name
        self.x_pos = x_pos
        self.facing_sign = facing_sign  # +1 looks right (+X), -1 looks left (-X)
        self.height_scale = height_scale
        self.col = col

        self.mat_head = make_mat(f"{name}_head_mat", "#F7F5EA")
        self.mat_torso = make_mat(f"{name}_torso_mat", normalize_rico_hex(accent_hex))
        self.mat_ink = make_mat(f"{name}_ink_mat", "#1A1A18")
        self.mat_eye = make_mat(f"{name}_eye_mat", "#FCFBF5")
        self.mat_mouth = make_mat(f"{name}_mouth_mat", "#3E1414")
        self.mat_teeth = make_mat(f"{name}_teeth_mat", "#FAF8F0")
        self.mat_tongue = make_mat(f"{name}_tongue_mat", "#C95252")
        self.mat_sweat = make_mat(f"{name}_sweat_mat", "#74B8DC")
        self.mat_shoe = make_mat(f"{name}_shoe_mat", "#262623")
        self.mat_hand = make_mat(f"{name}_hand_mat", "#F7F5EA")
        self.mat_nose = make_mat(f"{name}_nose_mat", "#ECE7D5")

        self.base_head_color = tuple(self.mat_head.diffuse_color)
        self.base_torso_color = tuple(self.mat_torso.diffuse_color)

        self.root = bpy.data.objects.new(f"{name}_Root", None)
        self.root.location = (x_pos, 0.0, 0.0)
        self.root.scale = (height_scale, height_scale, height_scale)
        col.objects.link(self.root)

        # Torso bean with skinny -> absurdly_buff_upper shape key
        self.torso = add_uv_sphere(f"{name}_Torso", 0.19, (0.0, 0.0, 0.72), (1.0, 0.74, 1.85), self.mat_torso, col)
        self.torso.parent = self.root
        sk_basis = self.torso.shape_key_add(name="Basis")
        sk_buff = self.torso.shape_key_add(name="absurdly_buff_upper")
        for v in self.torso.data.vertices:
            co = v.co
            if co.z > 0.0:
                sk_buff.data[v.index].co = Vector((co.x * 1.95, co.y * 1.35, co.z * 1.10))
            else:
                sk_buff.data[v.index].co = Vector((co.x * 0.78, co.y * 0.85, co.z))
        self.sk_buff = sk_buff

        # Legs (Bezier rubber hose) + flat-bottomed D-shoes resting on Z = 0
        self.leg_l = add_rubber_hose_curve(
            f"{name}_LegL",
            [(-0.08, 0.0, 0.44), (-0.11, 0.01, 0.24), (-0.10, -0.02, 0.05)],
            0.026, self.mat_ink, col,
        )
        self.leg_r = add_rubber_hose_curve(
            f"{name}_LegR",
            [(0.08, 0.0, 0.44), (0.11, 0.01, 0.24), (0.10, -0.02, 0.05)],
            0.026, self.mat_ink, col,
        )
        self.leg_l.parent = self.root
        self.leg_r.parent = self.root

        self.shoe_l = add_uv_sphere(f"{name}_ShoeL", 0.10, (-0.10, -0.05, 0.045), (0.85, 1.45, 0.52), self.mat_shoe, col)
        self.shoe_r = add_uv_sphere(f"{name}_ShoeR", 0.10, (0.10, -0.05, 0.045), (0.85, 1.45, 0.52), self.mat_shoe, col)
        self.shoe_l.parent = self.root
        self.shoe_r.parent = self.root

        # Arms (Bezier rubber hose) + rounded cartoon hands
        self.arm_l = add_rubber_hose_curve(
            f"{name}_ArmL",
            [(-0.17, 0.0, 0.90), (-0.28, -0.06, 0.72), (-0.24, -0.10, 0.56)],
            0.025, self.mat_ink, col,
        )
        self.arm_r = add_rubber_hose_curve(
            f"{name}_ArmR",
            [(0.17, 0.0, 0.90), (0.28, -0.08, 0.76), (0.34, -0.18, 0.68)],
            0.025, self.mat_ink, col,
        )
        self.arm_l.parent = self.root
        self.arm_r.parent = self.root

        self.hand_l = add_uv_sphere(f"{name}_HandL", 0.065, (-0.24, -0.10, 0.56), (1.0, 0.85, 1.0), self.mat_hand, col)
        self.hand_r = add_uv_sphere(f"{name}_HandR", 0.065, (0.34, -0.18, 0.68), (1.0, 0.85, 1.0), self.mat_hand, col)
        self.hand_l.parent = self.root
        self.hand_r.parent = self.root

        # Head pivot empty + pear/egg head mesh with cheek_puff shape key
        self.head_pivot = bpy.data.objects.new(f"{name}_HeadPivot", None)
        self.head_pivot.location = (0.0, 0.0, 1.24)
        self.head_pivot.parent = self.root
        col.objects.link(self.head_pivot)

        self.head = add_uv_sphere(f"{name}_Head", 0.30, (0.0, 0.0, 0.08), (1.02, 0.94, 1.06), self.mat_head, col, segs=22, rings=14)
        self.head.parent = self.head_pivot
        self.head.shape_key_add(name="Basis")
        sk_puff = self.head.shape_key_add(name="cheek_puff")
        for v in self.head.data.vertices:
            co = v.co
            if co.z < 0.02 and abs(co.x) > 0.14 and co.y < 0.08:
                sk_puff.data[v.index].co = Vector((co.x * 1.28, co.y * 1.15, co.z))
        self.sk_puff = sk_puff

        # Protruding 3D C-shaped ears
        self.ear_l = add_uv_sphere(f"{name}_EarL", 0.072, (-0.30, 0.02, 0.07), (0.62, 0.72, 1.15), self.mat_head, col)
        self.ear_r = add_uv_sphere(f"{name}_EarR", 0.072, (0.30, 0.02, 0.07), (0.62, 0.72, 1.15), self.mat_head, col)
        self.ear_l.parent = self.head_pivot
        self.ear_r.parent = self.head_pivot

        # Giant almond 3D eyes + tracking pupils
        self.eye_l = add_uv_sphere(f"{name}_EyeL", 0.095, (-0.105, -0.25, 0.11), (1.02, 0.45, 1.16), self.mat_eye, col)
        self.eye_r = add_uv_sphere(f"{name}_EyeR", 0.095, (0.105, -0.25, 0.11), (1.02, 0.45, 1.16), self.mat_eye, col)
        self.eye_l.parent = self.head_pivot
        self.eye_r.parent = self.head_pivot

        self.pupil_l = add_uv_sphere(f"{name}_PupilL", 0.026, (-0.105, -0.295, 0.11), (1.0, 0.6, 1.0), self.mat_ink, col, segs=10, rings=8)
        self.pupil_r = add_uv_sphere(f"{name}_PupilR", 0.026, (0.105, -0.295, 0.11), (1.0, 0.6, 1.0), self.mat_ink, col, segs=10, rings=8)
        self.pupil_l.parent = self.head_pivot
        self.pupil_r.parent = self.head_pivot

        # Floating 3D eyebrow capsules
        self.brow_l = add_box(f"{name}_BrowL", (0.16, 0.036, 0.034), (-0.11, -0.27, 0.255), self.mat_ink, col)
        self.brow_r = add_box(f"{name}_BrowR", (0.16, 0.036, 0.034), (0.11, -0.27, 0.255), self.mat_ink, col)
        self.brow_l.parent = self.head_pivot
        self.brow_r.parent = self.head_pivot

        # Sculpted 3-bump Rico nose (lifted & narrowed 30% so it never looks like a mustache!)
        self.nose_c = add_uv_sphere(f"{name}_NoseC", 0.032, (0.0, -0.30, 0.048), (0.95, 0.85, 0.80), self.mat_nose, col, segs=10, rings=8)
        self.nose_l = add_uv_sphere(f"{name}_NoseL", 0.020, (-0.023, -0.292, 0.043), (0.95, 0.8, 0.78), self.mat_nose, col, segs=10, rings=8)
        self.nose_r = add_uv_sphere(f"{name}_NoseR", 0.020, (0.023, -0.292, 0.043), (0.95, 0.8, 0.78), self.mat_nose, col, segs=10, rings=8)
        for nobj in (self.nose_c, self.nose_l, self.nose_r):
            nobj.parent = self.head_pivot

        # Red swelling cartoon forehead bump (hidden until phone/prop impact!)
        self.mat_bump = make_mat(f"{name}_bump_mat", "#C95249")
        self.forehead_bump = add_uv_sphere(f"{name}_ForeheadBump", 0.095, (0.02, -0.22, 0.30), (1.15, 0.72, 0.92), self.mat_bump, col, segs=12, rings=8)
        self.forehead_bump.parent = self.head_pivot
        self.forehead_bump.scale = (0.0001, 0.0001, 0.0001)

        # Swirling gold dizzy stars orbiting above head
        self.mat_star = make_mat(f"{name}_star_mat", "#E5C158")
        self.dizzy_stars: list[bpy.types.Object] = []
        for si_idx in range(3):
            st = add_box(f"{name}_DizzyStar_{si_idx}", (0.075, 0.035, 0.075), (0.0, 0.0, 0.50), self.mat_star, col, rot=(0.0, math.radians(45), 0.0))
            st.parent = self.head_pivot
            st.scale = (0.0001, 0.0001, 0.0001)
            self.dizzy_stars.append(st)

        # 9-shape articulated Rhubarb mouth controller (cavity + upper teeth + tongue)
        self.mouth = add_uv_sphere(f"{name}_Mouth", 0.080, (0.0, -0.268, -0.085), (0.72, 0.42, 0.10), self.mat_mouth, col, segs=14, rings=8)
        self.mouth.parent = self.head_pivot
        self.teeth_upper = add_box(f"{name}_TeethUpper", (0.105, 0.025, 0.024), (0.0, -0.296, -0.064), self.mat_teeth, col)
        self.teeth_upper.parent = self.head_pivot
        self.teeth_upper.hide_render = True
        self.tongue = add_uv_sphere(f"{name}_Tongue", 0.042, (0.0, -0.285, -0.105), (1.15, 0.55, 0.52), self.mat_tongue, col, segs=10, rings=8)
        self.tongue.parent = self.head_pivot
        self.tongue.hide_render = True

        # Animated cartoon sweat drop (slides down temple during staring hold / panic!)
        self.sweat_drop = add_uv_sphere(f"{name}_SweatDrop", 0.036, (0.24, -0.22, 0.24), (0.65, 0.65, 1.35), self.mat_sweat, col, segs=10, rings=8)
        self.sweat_drop.parent = self.head_pivot
        self.sweat_drop.hide_render = True

        # Modular 3D accessories
        self._build_accessories(accessories)

    def _build_accessories(self, accessories: list[str]) -> None:
        accs = [str(a).lower() for a in (accessories or [])]
        if "backward_cap" in accs or "baseball_cap" in accs:
            cap_mat = make_mat(f"{self.name}_cap_mat", "#8E6B6B")
            dome = add_uv_sphere(f"{self.name}_CapDome", 0.285, (0.0, 0.0, 0.27), (1.03, 0.99, 0.56), cap_mat, self.col)
            dome.parent = self.head_pivot
            brim_dir = -0.26 if "backward_cap" in accs else 0.26
            brim = add_box(f"{self.name}_CapBrim", (0.36, 0.26, 0.045), (brim_dir * 0.85, -0.04, 0.245), make_mat(f"{self.name}_brim_mat", "#6A4E4E"), self.col)
            brim.parent = self.head_pivot
        if "glasses" in accs:
            frame_mat = self.mat_ink
            for gx in (-0.11, 0.11):
                g_top = add_box(f"{self.name}_GlassT_{gx}", (0.19, 0.03, 0.024), (gx, -0.295, 0.185), frame_mat, self.col)
                g_bot = add_box(f"{self.name}_GlassB_{gx}", (0.19, 0.03, 0.024), (gx, -0.295, 0.035), frame_mat, self.col)
                g_out = add_box(f"{self.name}_GlassO_{gx}", (0.024, 0.03, 0.16), (gx + (-0.09 if gx < 0 else 0.09), -0.295, 0.11), frame_mat, self.col)
                for go in (g_top, g_bot, g_out):
                    go.parent = self.head_pivot
            bridge = add_box(f"{self.name}_GlassBr", (0.06, 0.03, 0.022), (0.0, -0.295, 0.12), frame_mat, self.col)
            bridge.parent = self.head_pivot
        if "ponytail_bow" in accs:
            bow_mat = make_mat(f"{self.name}_bow_mat", "#8E6B6B")
            b1 = add_box(f"{self.name}_Bow1", (0.14, 0.06, 0.09), (0.20, 0.08, 0.34), bow_mat, self.col, rot=(0.0, 0.35, 0.0))
            b2 = add_box(f"{self.name}_Bow2", (0.14, 0.06, 0.09), (0.08, 0.08, 0.34), bow_mat, self.col, rot=(0.0, -0.35, 0.0))
            b1.parent = self.head_pivot
            b2.parent = self.head_pivot
        if "necktie" in accs:
            tie_mat = make_mat(f"{self.name}_tie_mat", "#8E4B4B")
            tie = add_box(f"{self.name}_Tie", (0.08, 0.04, 0.30), (0.0, -0.15, 0.78), tie_mat, self.col)
            tie.parent = self.root
        if "sunglasses" in accs:
            for gx in (-0.11, 0.11):
                sg = add_box(f"{self.name}_Shades_{gx}", (0.19, 0.04, 0.13), (gx, -0.295, 0.11), self.mat_ink, self.col)
                sg.parent = self.head_pivot
        if "crown" in accs:
            cr_mat = make_mat(f"{self.name}_crown_mat", "#C9A84C")
            cr = add_cylinder(f"{self.name}_Crown", 0.22, 0.18, (0.0, 0.0, 0.42), cr_mat, self.col, verts=6)
            cr.parent = self.head_pivot

    def keyframe_state(
        self,
        frame: int,
        *,
        expr: str,
        action: str,
        morph: str,
        view_angle: str,
        extreme_pose: str,
        is_speaking: bool,
        mouth_open: float,
        mouth_shape: str = "X",
        silhouette: bool,
        blink: bool,
        beat_f0: int = 1,
        beat_f1: int = 24,
        base_z: float = 0.0,
        force_lying: bool = False,
        forehead_bump: float = 0.0,
        dizzy_stars: bool = False,
        show_sweat: bool = False,
        override_x: float | None = None,
        override_y: float | None = None,
    ) -> None:
        local_f = max(0, frame - beat_f0)
        beat_len = max(2, beat_f1 - beat_f0)
        u = max(0.0, min(1.0, local_f / float(beat_len)))

        # 1. Silhouette material toggle + animated walk-in over frames 0..18!
        sil_active = bool(silhouette) and local_f < 18
        if sil_active:
            self.mat_head.diffuse_color = (0.04, 0.04, 0.04, 1.0)
            self.mat_torso.diffuse_color = (0.04, 0.04, 0.04, 1.0)
        else:
            self.mat_head.diffuse_color = self.base_head_color
            self.mat_torso.diffuse_color = self.base_torso_color
        self.mat_head.keyframe_insert(data_path="diffuse_color", frame=frame)
        self.mat_torso.keyframe_insert(data_path="diffuse_color", frame=frame)

        # 2. Body morph shape key (strictly restricted by director)
        self.sk_buff.value = 1.0 if morph == "absurdly_buff_upper" else 0.0
        self.sk_buff.keyframe_insert(data_path="value", frame=frame)

        # 3. Cheek puff shape key
        puff_on = action == "stuff_cheeks_smug" or extreme_pose == "puffy_cheek_snatch"
        self.sk_puff.value = 1.0 if puff_on else 0.0
        self.sk_puff.keyframe_insert(data_path="value", frame=frame)

        # 4. Head turn + living prosody nod/tilt
        yaw = 0.0
        if not force_lying:
            if view_angle == "three_quarter":
                yaw = math.radians(24.0 if self.facing_sign > 0 else -24.0)
            elif view_angle == "side_profile":
                yaw = math.radians(52.0 if self.facing_sign > 0 else -52.0)
        nod_rad = math.radians(5.5 * mouth_open * math.sin(frame * 0.65)) if is_speaking else math.radians(1.6 * math.sin(frame * 0.14))
        pitch = nod_rad
        if action == "look_down_shock" and not force_lying:
            pitch += math.radians(-14.0)
        elif action == "facepalm_slump":
            pitch += math.radians(-18.0)
        elif expr in ("evil_looming", "smug_scheming") and not force_lying:
            pitch += math.radians(5.0)
        roll = math.radians(6.0 * math.sin(frame * 0.25)) if action == "wave_panic" else (math.radians(-7.0 * self.facing_sign) if action == "smug_shrug" else 0.0)
        self.head_pivot.rotation_euler = Euler((pitch, roll, yaw))
        self.head_pivot.keyframe_insert(data_path="rotation_euler", frame=frame)

        # 5. Eye blink / shock / smug scaling (with lively natural blink!)
        is_shock = expr in ("wide_eyed_shock", "dread_horror", "flustered_panic") or extreme_pose == "hyper_detailed_shock_face"
        is_stare = expr in ("staring_soul", "exhausted_blank")
        is_smug = expr in ("smug_scheming", "side_eye_suspicious")
        is_angry = expr in ("angry_rage", "evil_looming")

        eye_z = 0.14 if blink else (1.28 if is_shock or is_stare else (0.82 if is_smug else 1.16))
        for eo in (self.eye_l, self.eye_r):
            eo.scale = (1.05 if is_shock else 1.02, 0.45, eye_z)
            eo.keyframe_insert(data_path="scale", frame=frame)

        pup_s = 0.65 if (is_shock or is_stare) else 1.0
        for po in (self.pupil_l, self.pupil_r):
            po.scale = (0.01 if blink else pup_s, 0.6, 0.01 if blink else pup_s)
            po.keyframe_insert(data_path="scale", frame=frame)

        # 6. Eyebrows (animated bounce on speech emphasis!)
        brow_bounce = 0.016 * mouth_open if is_speaking else 0.0
        if is_angry:
            self.brow_l.rotation_euler = Euler((0.0, math.radians(-22), 0.0))
            self.brow_r.rotation_euler = Euler((0.0, math.radians(22), 0.0))
            bz = 0.24 + brow_bounce
        elif is_shock:
            self.brow_l.rotation_euler = Euler((0.0, math.radians(12), 0.0))
            self.brow_r.rotation_euler = Euler((0.0, math.radians(-12), 0.0))
            bz = 0.308 + brow_bounce
        elif is_smug:
            self.brow_l.rotation_euler = Euler((0.0, math.radians(6), 0.0))
            self.brow_r.rotation_euler = Euler((0.0, math.radians(-16), 0.0))
            bz = 0.268 + brow_bounce
        else:
            self.brow_l.rotation_euler = Euler((0.0, 0.0, 0.0))
            self.brow_r.rotation_euler = Euler((0.0, 0.0, 0.0))
            bz = 0.258 + brow_bounce
        self.brow_l.location.z = bz
        self.brow_r.location.z = bz
        for bo in (self.brow_l, self.brow_r):
            bo.keyframe_insert(data_path="rotation_euler", frame=frame)
            bo.keyframe_insert(data_path="location", frame=frame)

        # 6b. Red swelling forehead bump + swirling gold dizzy stars (EXACT tiny scale — never 1.0!)
        if forehead_bump > 0.01:
            pulse = 1.0 + 0.14 * math.sin(frame * 0.45)
            bs = forehead_bump * pulse
            self.forehead_bump.scale = (1.15 * bs, 0.72 * bs, 0.92 * bs)
            self.forehead_bump.hide_render = False
        else:
            self.forehead_bump.scale = (0.0001, 0.0001, 0.0001)
            self.forehead_bump.hide_render = True
        self.forehead_bump.keyframe_insert(data_path="scale", frame=frame)
        self.forehead_bump.keyframe_insert(data_path="hide_render", frame=frame)

        for si_idx, st in enumerate(self.dizzy_stars):
            if dizzy_stars:
                ang = frame * 0.28 + si_idx * (2.0 * math.pi / 3.0)
                st.location = (math.cos(ang) * 0.28, math.sin(ang) * 0.10 - 0.10, 0.46 + 0.03 * math.sin(ang * 2.0))
                st.scale = (0.075, 0.035, 0.075)
                st.hide_render = False
            else:
                st.scale = (0.0001, 0.0001, 0.0001)
                st.hide_render = True
            st.keyframe_insert(data_path="location", frame=frame)
            st.keyframe_insert(data_path="scale", frame=frame)
            st.keyframe_insert(data_path="hide_render", frame=frame)

        # 6c. Sliding cartoon sweat drop during staring hold / panic
        if show_sweat:
            self.sweat_drop.hide_render = False
            slide_z = 0.25 - 0.18 * (u % 1.0)
            self.sweat_drop.location = (0.24, -0.22, slide_z)
            self.sweat_drop.scale = (0.65, 0.65, 1.35)
        else:
            self.sweat_drop.hide_render = True
            self.sweat_drop.scale = (0.0001, 0.0001, 0.0001)
        self.sweat_drop.keyframe_insert(data_path="hide_render", frame=frame)
        self.sweat_drop.keyframe_insert(data_path="location", frame=frame)
        self.sweat_drop.keyframe_insert(data_path="scale", frame=frame)

        # 7. Articulated 9-shape Rhubarb mouth controller (single-speaker enforced!)
        sh_key = str(mouth_shape or "X").upper()
        if puff_on:
            sh_key = "A"
        elif (not is_speaking) and is_shock:
            # Silent reaction jaw-drop only!
            sh_key = "D"
        elif not is_speaking:
            sh_key = "X"
        if sh_key not in RHUBARB_MOUTH_PARAMS:
            sh_key = "X"

        mx, mz, show_teeth, show_tongue, tongue_z = RHUBARB_MOUTH_PARAMS[sh_key]
        self.mouth.scale = (mx, 0.42, mz)
        self.mouth.keyframe_insert(data_path="scale", frame=frame)

        self.teeth_upper.hide_render = not show_teeth
        self.teeth_upper.scale = (0.105 * mx * 0.90, 0.025, 0.024) if show_teeth else (0.0001, 0.0001, 0.0001)
        self.teeth_upper.location = (0.0, -0.292, -0.085 + mz * 0.044)
        self.teeth_upper.keyframe_insert(data_path="hide_render", frame=frame)
        self.teeth_upper.keyframe_insert(data_path="scale", frame=frame)
        self.teeth_upper.keyframe_insert(data_path="location", frame=frame)

        self.tongue.hide_render = not show_tongue
        self.tongue.scale = (1.15 * mx * 0.88, 0.55, 0.52) if show_tongue else (0.0001, 0.0001, 0.0001)
        self.tongue.location = (0.0, -0.285, -0.085 + tongue_z)
        self.tongue.keyframe_insert(data_path="hide_render", frame=frame)
        self.tongue.keyframe_insert(data_path="scale", frame=frame)
        self.tongue.keyframe_insert(data_path="location", frame=frame)

        # 8. Continuous physical trajectories & expressive living arms (NEVER frozen 45° sticks!)
        rx = self.x_pos if override_x is None else override_x
        ry = 0.0 if override_y is None else override_y
        rz = base_z
        sx = sy = sz = self.height_scale
        rot_x = rot_y = rot_z = 0.0
        sil_dx = (1.0 - min(1.0, local_f / 18.0)) * (-0.36 * self.facing_sign) if silhouette else 0.0
        pts_l = [(-0.17, 0.0, 0.90), (-0.26, -0.08, 0.72), (-0.24, -0.14, 0.58 + 0.03 * math.sin(frame * 0.22))]
        pts_r = [(0.17, 0.0, 0.90), (0.26, -0.08, 0.72), (0.24, -0.14, 0.58 - 0.03 * math.sin(frame * 0.22))]

        if force_lying:
            rx = 0.10
            ry = 0.50
            rz = 0.63
            rot_y = math.radians(-86.0)
            rot_x = math.radians(-6.0)
            tremble = 0.045 * math.sin(frame * 1.7) if action in ("phone_drop_in_bed", "scroll_drop_on_face") else 0.0
            if action == "phone_drop_in_bed":
                pts_r = [(0.16, -0.06, 0.90), (0.48 + tremble, -0.14, 1.10), (0.76 + tremble, -0.18, 1.24)]
                pts_l = [(-0.14, -0.02, 0.88), (-0.18, -0.04, 0.66), (-0.14, -0.04, 0.44)]
            elif action == "scroll_drop_on_face":
                if u < 0.30:
                    pts_r = [(0.16, -0.06, 0.90), (0.48 + tremble, -0.14, 1.10), (0.78 + tremble, -0.18, 1.24)]
                else:
                    pts_r = [(0.16, -0.06, 0.90), (0.44, -0.22, 1.00), (0.64, -0.24, 1.12)]
                pts_l = [(-0.14, -0.02, 0.88), (0.04, -0.16, 1.02), (0.20, -0.20, 1.14)]
            else:
                pts_r = [(0.16, -0.06, 0.90), (0.16, -0.12, 0.68), (0.02, -0.10, 0.46)]
                pts_l = [(-0.14, -0.02, 0.88), (-0.18, -0.04, 0.66), (-0.14, -0.04, 0.44)]
        elif action in ("sit_scroll", "type_furiously"):
            # Furious alternating keyboard typing hands + eager lean forward!
            t_tap = 0.08 * math.sin(frame * 1.6)
            rot_x = math.radians(-6.0)
            pts_l = [(-0.17, -0.02, 0.90), (-0.24, -0.22, 0.82), (-0.14, -0.38, 0.72 + t_tap)]
            pts_r = [(0.17, -0.02, 0.90), (0.24, -0.22, 0.82), (0.14, -0.38, 0.72 - t_tap)]
        elif action in ("jump_shock", "wave_panic"):
            # Both arms whipping UP in panic with trembling shoulders + subtle hop!
            trem = 0.06 * math.sin(frame * 1.8)
            rz = base_z + (0.16 * abs(math.sin(u * math.pi * 2.0)) if action == "jump_shock" else 0.03 * abs(math.sin(frame * 0.9)))
            rot_y = math.radians(5.0 * math.sin(frame * 0.8))
            pts_l = [(-0.17, -0.02, 0.92), (-0.36 + trem, -0.14, 1.24), (-0.28 - trem, -0.16, 1.50)]
            pts_r = [(0.17, -0.02, 0.92), (0.36 - trem, -0.14, 1.24), (0.28 + trem, -0.16, 1.50)]
        elif action == "smug_shrug":
            # Casual palms-up shrug + head tilt!
            lift = 0.05 * math.sin(frame * 0.32)
            pts_l = [(-0.17, -0.02, 0.92), (-0.38, -0.10, 0.88 + lift), (-0.44, -0.22, 1.08 + lift)]
            pts_r = [(0.17, -0.02, 0.92), (0.38, -0.10, 0.88 + lift), (0.44, -0.22, 1.08 + lift)]
        elif action == "facepalm_slump":
            # Hand slaps forehead, shoulders slumped!
            rot_x = math.radians(-10.0)
            rz = base_z - 0.03
            pts_r = [(0.17, -0.02, 0.90), (0.30, -0.24, 1.08), (0.04, -0.32, 1.30)]
            pts_l = [(-0.17, 0.0, 0.88), (-0.24, -0.06, 0.68), (-0.22, -0.08, 0.50)]
        elif action == "sleep_in_bed":
            rx = 0.08 + sil_dx * 0.25
            ry = 0.50
            rz = 0.66
            rot_y = math.radians(-82.0 * self.facing_sign)
            reach = 0.35 + 0.35 * max(0.0, math.sin(u * math.pi * 2.5))
            pts_r = [(0.16, -0.02, 0.88), (0.34, -0.18, 0.96), (0.28 + reach, -0.22, 0.72)]
        elif action == "spring_out_of_bed":
            ry = -0.28
            if u < 0.20:
                k = 0.72
            elif u < 0.65:
                k = 1.32
                rz = base_z + math.sin(((u - 0.20) / 0.45) * math.pi) * 0.55
            else:
                k = 1.0
            sx = sy = self.height_scale / math.sqrt(k)
            sz = self.height_scale * k
            rot_y = math.radians(-8.0 * self.facing_sign)
            pts_r = [(0.17, -0.02, 0.92), (0.34, -0.12, 1.18), (0.42, -0.18, 1.38)]
        elif action == "slam_prop":
            if u < 0.25:
                rot_y = math.radians(-14.0 * self.facing_sign)
                pts_r = [(0.16, -0.04, 0.92), (0.04, -0.10, 1.24), (-0.08, -0.14, 1.48)]
            else:
                rot_y = math.radians(16.0 * self.facing_sign)
                pts_r = [(0.16, -0.04, 0.90), (0.42, -0.26, 0.88), (0.62, -0.24, 0.68)]
        elif action == "stumble_recoil":
            rx = (self.x_pos if override_x is None else override_x) + (-0.34 * self.facing_sign * math.sin(min(1.0, u * 1.4) * math.pi * 0.5))
            rot_y = math.radians(-18.0 * self.facing_sign)
            pts_r = [(0.16, -0.02, 0.90), (0.38, -0.18, 1.02), (0.44, -0.24, 0.92)]
        elif action == "sneak_grab_across" or extreme_pose == "puffy_cheek_snatch":
            reach_x = -self.x_pos - 0.35 if self.facing_sign < 0 else 0.35 - self.x_pos
            rot_y = math.radians(8.0 * self.facing_sign)
            pts_r = [(self.facing_sign * 0.16, -0.02, 0.88), (reach_x * 0.55, -0.36, 0.84), (reach_x, -0.30, 0.74)]
        elif action == "stuff_cheeks_smug":
            rot_y = math.radians(-4.0 * self.facing_sign)
            pts_r = [(0.16, -0.04, 0.88), (0.28, -0.26, 0.96), (0.14, -0.32, 1.14)]
        elif action == "look_down_shock":
            rot_x = math.radians(-6.0)
            pts_r = [(0.16, -0.02, 0.88), (0.28, -0.18, 0.78), (0.22, -0.28, 0.68)]
        elif action == "point_roast":
            s = self.facing_sign
            rot_y = math.radians(4.0 * s)
            if s < 0:
                pts_l = [(-0.17, -0.02, 0.90), (-0.36, -0.18, 0.88), (-0.54, -0.24, 0.84)]
                pts_r = [(0.17, 0.0, 0.90), (0.25, -0.08, 0.74), (0.24, -0.14, 0.60)]
            else:
                pts_r = [(0.17, -0.02, 0.90), (0.36, -0.18, 0.88), (0.54, -0.24, 0.84)]
        elif is_speaking:
            # Lively conversational gesture wave while speaking!
            g = 0.09 * math.sin(frame * 0.45)
            pts_r = [(0.17, 0.0, 0.90), (0.30, -0.16, 0.84 + g * 0.5), (0.34, -0.26, 0.96 + g)]
            pts_l = [(-0.17, 0.0, 0.90), (-0.28, -0.10, 0.76 - g * 0.4), (-0.26, -0.18, 0.68 - g * 0.4)]
        else:
            rx = (self.x_pos if override_x is None else override_x) + sil_dx

        update_curve_points(self.arm_r, pts_r, frame)
        update_curve_points(self.arm_l, pts_l, frame)
        self.hand_r.location = pts_r[-1]
        self.hand_l.location = pts_l[-1]

        self.root.location = (rx, ry, rz)
        self.root.rotation_euler = Euler((rot_x, rot_y, rot_z))
        self.root.scale = (sx, sy, sz)
        self.root.keyframe_insert(data_path="location", frame=frame)
        self.root.keyframe_insert(data_path="rotation_euler", frame=frame)
        self.root.keyframe_insert(data_path="scale", frame=frame)
        self.hand_r.keyframe_insert(data_path="location", frame=frame)
        self.hand_l.keyframe_insert(data_path="location", frame=frame)

    def finalize_stepped_12fps(self) -> None:
        objs = [
            self.root, self.head_pivot, self.eye_l, self.eye_r, self.pupil_l, self.pupil_r,
            self.brow_l, self.brow_r, self.mouth, self.teeth_upper, self.tongue,
            self.sweat_drop, self.hand_r, self.hand_l, self.forehead_bump,
            *self.dizzy_stars,
        ]
        for obj in objs:
            set_keyframe_interp_constant(obj)
        if self.torso.data.shape_keys:
            set_keyframe_interp_constant(self.torso.data.shape_keys)
        if self.head.data.shape_keys:
            set_keyframe_interp_constant(self.head.data.shape_keys)


def build_room_and_props(
    room: str,
    palette_key: str,
    watermark: str,
    stage_col: bpy.types.Collection,
    env_col: bpy.types.Collection,
    needed_props: set[str] | None = None,
    alarm_times: list[str] | None = None,
    has_hero_phone: bool = False,
) -> dict[str, Any]:
    needed = set(p.lower() for p in (needed_props or set()))
    pal = PALETTES.get(palette_key, PALETTES["interior_olive"])
    mat_wall = make_mat("Env_Wall", pal["wall"])
    mat_floor = make_mat("Env_Floor", pal["floor"])
    mat_trim = make_mat("Env_Trim", pal["trim"])
    mat_win = make_mat("Env_Window", pal["window"])
    mat_frame = make_mat("Env_Frame", "#7D5B3E")
    mat_canvas = make_mat("Env_Canvas", "#ECE7CF")

    # Floor & enclosed tall walls (cover steep 16mm worm's-eye & swung side vantages with zero void!)
    add_box("Floor_Plane", (18.0, 18.0, 0.08), (0.0, 0.0, -0.04), mat_floor, env_col)
    add_box("Back_Wall", (18.0, 0.20, 10.5), (0.0, 1.55, 5.1), mat_wall, env_col)
    add_box("Left_Wall", (0.20, 12.0, 10.5), (-3.8, -1.5, 5.1), mat_wall, env_col)
    add_box("Right_Wall", (0.20, 12.0, 10.5), (3.8, -1.5, 5.1), mat_wall, env_col)
    add_box("Baseboard", (18.0, 0.24, 0.16), (0.0, 1.43, 0.08), mat_trim, env_col)
    if bpy.context.scene.world is None:
        bpy.context.scene.world = bpy.data.worlds.new("Rico_World")
    bpy.context.scene.world.color = hex_to_linear_rgba(pal["wall"])[:3]

    # Diegetic 22%-opacity watermark on upper back wall (skip if empty / disabled!)
    if watermark:
        tcurve = bpy.data.curves.new(name="Watermark_Data", type="FONT")
        tcurve.body = watermark
        tcurve.size = 0.24
        tcurve.align_x = "CENTER"
        tobj = bpy.data.objects.new("Watermark_Text", tcurve)
        tobj.location = (0.0, 1.40, 2.95)
        tobj.rotation_euler = Euler((math.radians(90), 0.0, 0.0))
        tobj.data.materials.append(make_mat("Watermark_Mat", "#525447"))
        env_col.objects.link(tobj)

    is_outdoor = room in ("front_door_porch", "street_sidewalk", "outdoor_park", "bus_stop_rain")
    is_bedroom = room == "bedroom_morning"
    show_table = room in TABLE_ROOMS

    env_objs: dict[str, Any] = {
        "fries_bars": [],
        "pillow": None,
        "duvet": None,
        "alarm_texts": {},
        "alarm_body": None,
        "nightstand_objs": [],
        "bedside_phone": None,
        "phone_hero": None,
        "phone_hero_screen": None,
        "impact_flash": None,
    }

    if is_outdoor:
        mat_trunk = make_mat("Tree_Trunk", "#6B4E37")
        mat_leaf = make_mat("Tree_Leaf", "#6E8260")
        for tx in (-2.0, 2.1):
            add_cylinder(f"TreeTrunk_{tx}", 0.14, 1.8, (tx, 0.85, 0.9), mat_trunk, stage_col)
            add_uv_sphere(f"TreeCanopy_{tx}", 0.88, (tx, 0.85, 2.2), (1.2, 0.95, 0.85), mat_leaf, stage_col)
        if room == "front_door_porch":
            add_box("Porch_Door", (1.25, 0.10, 2.25), (0.0, 1.42, 1.12), mat_frame, stage_col)
            add_box("Porch_Step1", (1.75, 0.65, 0.18), (0.0, 1.05, 0.09), make_mat("Step_Mat", "#A4A394"), stage_col)
        else:
            add_box("Park_Bench_Seat", (1.85, 0.45, 0.09), (0.0, 0.45, 0.48), mat_frame, stage_col)
            add_box("Park_Bench_Back", (1.85, 0.09, 0.42), (0.0, 0.66, 0.78), mat_frame, stage_col)
    else:
        # Angled morning/night window with mullions on back wall
        add_box("Window_Glass", (1.55, 0.06, 1.15), (-1.20, 1.44, 2.05), mat_win, stage_col)
        add_box("Window_MullionV", (0.05, 0.09, 1.18), (-1.20, 1.41, 2.05), mat_trim, stage_col)
        add_box("Window_MullionH", (1.58, 0.09, 0.05), (-1.20, 1.41, 2.05), mat_trim, stage_col)
        add_box("Window_Sill", (1.72, 0.16, 0.07), (-1.20, 1.40, 1.46), mat_trim, stage_col)

        # Bedroom opposite-wall doorway (visible on vantage_ots_doorway & vantage_side_action!)
        door_mat = make_mat("Door_Wood", "#6B4F39")
        add_box("Door_Frame", (1.12, 0.10, 2.25), (1.85, 1.43, 1.12), door_mat, stage_col)
        add_box("Door_Panel", (0.94, 0.12, 2.12), (1.85, 1.41, 1.06), make_mat("Door_Inner", "#8B6C52"), stage_col)
        add_uv_sphere("Door_Knob", 0.05, (1.48, 1.32, 1.00), (1.0, 1.0, 1.0), make_mat("Knob_Brass", "#C9A84C"), stage_col)

    if is_bedroom:
        # Real 3D Bed + Headboard + Mattress + Pillow + Draped Duvet + Nightstand + Readable Digital Alarm Clock!
        mat_wood = make_mat("Bed_Wood", "#6E4B35")
        mat_mattress = make_mat("Bed_Mattress", "#EAE5CF")
        mat_duvet = make_mat("Bed_Duvet", "#687A86")
        mat_pillow = make_mat("Bed_Pillow", "#F5F3E8")
        add_box("Bed_Headboard", (0.14, 1.05, 1.15), (-1.45, 0.52, 0.58), mat_wood, stage_col)
        add_box("Bed_Frame", (1.88, 1.00, 0.24), (-0.56, 0.52, 0.16), mat_wood, stage_col)
        add_box("Bed_Mattress", (1.80, 0.94, 0.18), (-0.56, 0.52, 0.36), mat_mattress, stage_col)
        pillow = add_uv_sphere("Bed_Pillow", 0.22, (-1.12, 0.52, 0.52), (1.05, 1.45, 0.42), mat_pillow, stage_col)
        duvet = add_box("Bed_Duvet", (1.12, 0.98, 0.11), (-0.22, 0.52, 0.49), mat_duvet, stage_col)
        env_objs["pillow"] = pillow
        env_objs["duvet"] = duvet

        # Bedside nightstand & children (hidden automatically on vantage_ots_doorway!)
        ns_body = add_box("Nightstand", (0.62, 0.52, 0.62), (1.02, 0.40, 0.31), mat_wood, stage_col)
        ns_drawer = add_box("Nightstand_Drawer", (0.50, 0.05, 0.22), (1.02, 0.12, 0.40), make_mat("Drawer_Dark", "#543827"), stage_col)
        ns_knob = add_uv_sphere("Nightstand_Knob", 0.032, (1.02, 0.08, 0.40), (1.0, 0.8, 1.0), make_mat("Knob_Brass", "#C9A84C"), stage_col)
        alarm_body = add_box("Alarm_Clock_Body", (0.38, 0.18, 0.22), (0.94, 0.28, 0.73), make_mat("Alarm_Red", "#8E4B4B"), stage_col)
        alarm_face = add_box("Alarm_Clock_Face", (0.32, 0.02, 0.15), (0.94, 0.185, 0.73), make_mat("Alarm_Face", "#1A1C19"), stage_col)
        bell_l = add_uv_sphere("Alarm_Bell_L", 0.058, (0.80, 0.28, 0.87), (1.0, 0.7, 0.8), make_mat("Knob_Brass", "#C9A84C"), stage_col)
        bell_r = add_uv_sphere("Alarm_Bell_R", 0.058, (1.08, 0.28, 0.87), (1.0, 0.7, 0.8), make_mat("Knob_Brass", "#C9A84C"), stage_col)
        env_objs["alarm_body"] = alarm_body
        env_objs["nightstand_objs"] = [ns_body, ns_drawer, ns_knob, alarm_body, alarm_face, bell_l, bell_r]

        # Dynamic crisp 3D LED clock text meshes for all times appearing in episode
        unique_times = list(dict.fromkeys([t for t in (alarm_times or []) if t])) or ["7:00", "8:52"]
        for t_idx, label in enumerate(unique_times):
            is_urgent = (t_idx == len(unique_times) - 1 and len(unique_times) > 1) or label.startswith("8") or label.startswith("9")
            col_hx = "#E06055" if is_urgent else "#A9D69A"
            safe_lbl = label.replace(":", "_")
            tc = bpy.data.curves.new(name=f"AlarmText_{safe_lbl}", type="FONT")
            tc.body = label
            tc.size = 0.105
            tc.align_x = "CENTER"
            tc.align_y = "CENTER"
            to = bpy.data.objects.new(f"AlarmTextObj_{safe_lbl}", tc)
            to.location = (0.94, 0.168, 0.73)
            to.rotation_euler = Euler((math.radians(90), 0.0, 0.0))
            to.data.materials.append(make_mat(f"AlarmLED_{safe_lbl}", col_hx))
            env_col.objects.link(to)
            env_objs["alarm_texts"][label] = to

        if not has_hero_phone:
            bs_phone = add_box("Bedside_Phone", (0.11, 0.20, 0.025), (1.22, 0.36, 0.635), make_mat("Phone_Body", "#2A2A26"), stage_col)
            env_objs["bedside_phone"] = bs_phone
            env_objs["nightstand_objs"].append(bs_phone)

        if has_hero_phone:
            # Movable 3D hero smartphone held directly above Sam's nose -> gravity drop onto forehead!
            ph = add_box("Phone_Hero", (0.18, 0.032, 0.30), (-1.09, 0.28, 1.48), make_mat("PhoneHero_Body", "#232629"), stage_col)
            ph_scr = add_box("Phone_Hero_Screen", (0.145, 0.015, 0.25), (0.0, -0.014, 0.0), make_mat("PhoneHero_Glow", "#9EC8DF"), stage_col)
            ph_scr.parent = ph
            env_objs["phone_hero"] = ph
            env_objs["phone_hero_screen"] = ph_scr

            # Crisp impact starburst flash right at forehead contact point (hidden except 4 impact frames!)
            imp = add_uv_sphere("Impact_Flash", 0.18, (-1.09, 0.18, 0.88), (1.25, 0.25, 0.95), make_mat("Impact_Gold", "#F5D97E"), stage_col, segs=10, rings=6)
            imp.scale = (0.0001, 0.0001, 0.0001)
            env_objs["impact_flash"] = imp
    elif room == "living_room_couch":
        mat_couch = make_mat("Couch_Fabric", "#7B6A58")
        add_box("Couch_Base", (2.25, 0.85, 0.42), (0.0, 0.35, 0.21), mat_couch, stage_col)
        add_box("Couch_Back", (2.25, 0.24, 0.56), (0.0, 0.66, 0.66), mat_couch, stage_col)
        add_box("Coffee_Table", (1.35, 0.62, 0.08), (0.0, -0.58, 0.34), make_mat("Table_Top", pal["table_top"]), stage_col)
        add_box("Wall_TV", (1.45, 0.06, 0.84), (1.05, 1.42, 1.98), make_mat("TV_Bezel", "#2D3236"), stage_col)
    elif room in ("office_cubicle", "server_room", "startup_stage"):
        # Grounded office desk: 4 solid legs reaching Z=0 + underside apron + keyboard + mouse + office chairs!
        mat_dt = make_mat("Desk_Top", pal["table_top"])
        mat_dl = make_mat("Desk_Leg", pal["table_leg"])
        desk_z = 0.68
        desk_top = add_box("Cubicle_Desk", (2.64, 0.86, 0.08), (0.0, -0.34, desk_z - 0.04), mat_dt, stage_col)
        desk_apron = add_box("Cubicle_Desk_Apron", (2.48, 0.72, 0.10), (0.0, -0.34, desk_z - 0.13), mat_dl, stage_col)
        desk_objs: list[bpy.types.Object] = [desk_top, desk_apron]
        for lx in (-1.16, 1.16):
            for ly in (-0.68, 0.0):
                leg = add_box(f"Desk_Leg_{lx}_{ly}", (0.09, 0.09, desk_z - 0.08), (lx, ly, (desk_z - 0.08) * 0.5), mat_dl, stage_col)
                desk_objs.append(leg)
        # Seated office swivel chairs behind both characters (grounded to Z=0!)
        mat_chair = make_mat("Chair_Fabric", "#4F5B66")
        mat_metal = make_mat("Chair_Metal", "#3B3E40")
        for cx in (-0.70, 0.62):
            desk_objs.append(add_cylinder(f"OfficeChair_Pole_{cx}", 0.035, 0.44, (cx, 0.34, 0.22), mat_metal, stage_col, verts=10))
            desk_objs.append(add_cylinder(f"OfficeChair_Base_{cx}", 0.22, 0.04, (cx, 0.34, 0.02), mat_metal, stage_col, verts=10))
            desk_objs.append(add_box(f"OfficeChair_Seat_{cx}", (0.46, 0.42, 0.07), (cx, 0.34, 0.46), mat_chair, stage_col))
            desk_objs.append(add_box(f"OfficeChair_Back_{cx}", (0.44, 0.07, 0.48), (cx, 0.54, 0.76), mat_chair, stage_col))

        # Keyboard + mouse + low sleek glowing monitor (clears both faces cleanly! green code -> RED ERROR 500)
        desk_objs.append(add_box("Desk_Keyboard", (0.46, 0.17, 0.024), (0.0, -0.56, desk_z + 0.012), make_mat("KB_Mat", "#383B3D"), stage_col))
        desk_objs.append(add_uv_sphere("Desk_Mouse", 0.042, (0.34, -0.56, desk_z + 0.018), (0.85, 1.35, 0.48), make_mat("Mouse_Mat", "#44484A"), stage_col))
        desk_objs.append(add_box("Monitor_Stand", (0.08, 0.08, 0.10), (0.0, -0.34, desk_z + 0.05), mat_metal, stage_col))
        desk_objs.append(add_box("Monitor_Base", (0.24, 0.15, 0.025), (0.0, -0.34, desk_z + 0.012), mat_metal, stage_col))
        mon_z = desk_z + 0.24
        desk_objs.append(add_box("Office_Monitor", (0.58, 0.055, 0.34), (0.0, -0.32, mon_z), make_mat("Monitor_Mat", "#2C3033"), stage_col))
        # Dual screen planes toggled cleanly between green code & red ERROR 500!
        scr_ok = add_box("Monitor_Screen_OK", (0.50, 0.02, 0.26), (0.0, -0.352, mon_z), make_mat("Scr_Green", "#265947"), stage_col)
        scr_err = add_box("Monitor_Screen_ERR", (0.50, 0.02, 0.26), (0.0, -0.352, mon_z), make_mat("Scr_Red", "#C83228"), stage_col)
        # Tiny bright code bars on green screen + bold X / 500 bar on red screen
        code_bars: list[bpy.types.Object] = [scr_ok]
        for ci, (cw, cz) in enumerate(((0.32, 0.075), (0.40, 0.022), (0.26, -0.032), (0.36, -0.082))):
            code_bars.append(add_box(f"Code_Bar_{ci}", (cw, 0.022, 0.024), (-0.04, -0.366, mon_z + cz), make_mat("Code_Glow", "#7BE3A5"), stage_col))
        err_objs: list[bpy.types.Object] = [scr_err]
        err_objs.append(add_box("Err_Bar_1", (0.36, 0.022, 0.048), (0.0, -0.366, mon_z + 0.055), make_mat("Err_Glow", "#FDE047"), stage_col))
        err_objs.append(add_box("Err_Bar_2", (0.28, 0.022, 0.032), (0.0, -0.366, mon_z - 0.055), make_mat("Err_White", "#FAF8F0"), stage_col))
        for eo in err_objs:
            eo.hide_render = True

        # Tall 3D Server Rack in background with 6 blinking LED cubes + rising steam puffs!
        rack_body = add_box("Server_Rack", (0.94, 0.56, 2.38), (1.02, 0.92, 1.19), make_mat("Rack_Mat", "#2C333A"), stage_col)
        rack_objs: list[bpy.types.Object] = [rack_body]
        rack_leds_green: list[bpy.types.Object] = []
        rack_leds_red: list[bpy.types.Object] = []
        for slot_i in range(6):
            sz_pos = 0.48 + slot_i * 0.30
            rack_objs.append(add_box(f"Rack_Slot_{slot_i}", (0.82, 0.05, 0.21), (1.02, 0.62, sz_pos), make_mat("Rack_Face", "#3E4752"), stage_col))
            lg = add_box(f"Rack_LED_G_{slot_i}", (0.09, 0.04, 0.06), (1.28, 0.59, sz_pos), make_mat("LED_Green", "#22C55E"), stage_col)
            lr = add_box(f"Rack_LED_R_{slot_i}", (0.09, 0.04, 0.06), (1.28, 0.59, sz_pos), make_mat("LED_Red", "#EF4444"), stage_col)
            lr.hide_render = True
            rack_leds_green.append(lg)
            rack_leds_red.append(lr)

        # Rising cartoon white/grey steam puffs above server rack
        steam_puffs: list[bpy.types.Object] = []
        mat_steam = make_mat("Steam_Puff", "#EFEFE8")
        for sp_i in range(4):
            pf = add_uv_sphere(f"Server_Steam_{sp_i}", 0.16, (0.96 + (sp_i % 2) * 0.18, 0.85, 2.48 + sp_i * 0.22), (1.15, 0.78, 0.92), mat_steam, stage_col, segs=10, rings=8)
            pf.hide_render = True
            steam_puffs.append(pf)

        # Red Fire Extinguisher beside rack (grounded cleanly at Z=0!)
        ext_body = add_cylinder("Fire_Ext_Body", 0.11, 0.56, (1.68, 0.62, 0.28), make_mat("Ext_Red", "#C83228"), stage_col, verts=14)
        ext_top = add_uv_sphere("Fire_Ext_Top", 0.11, (1.68, 0.62, 0.56), (1.0, 1.0, 0.75), make_mat("Ext_Red", "#C83228"), stage_col, segs=12, rings=8)
        ext_noz = add_box("Fire_Ext_Noz", (0.14, 0.05, 0.06), (1.68, 0.62, 0.66), mat_metal, stage_col)

        env_objs["desk_objs"] = desk_objs
        env_objs["code_screen_objs"] = code_bars
        env_objs["err_screen_objs"] = err_objs
        env_objs["rack_objs"] = rack_objs
        env_objs["rack_leds_green"] = rack_leds_green
        env_objs["rack_leds_red"] = rack_leds_red
        env_objs["steam_puffs"] = steam_puffs
        env_objs["ext_objs"] = [ext_body, ext_top, ext_noz]
    elif room == "gym_floor":
        add_box("Gym_Bench", (1.45, 0.48, 0.42), (0.0, 0.22, 0.21), make_mat("Bench_Mat", "#3E4140"), stage_col)
        add_cylinder("Gym_Barbell", 0.03, 2.2, (0.0, 0.22, 1.12), make_mat("Bar_Metal", "#909494"), stage_col, rot=(0.0, math.radians(90), 0.0))
        for px in (-1.0, 1.0):
            add_cylinder(f"Gym_Plate_{px}", 0.24, 0.07, (px, 0.22, 1.12), make_mat("Plate_Dark", "#262826"), stage_col, rot=(0.0, math.radians(90), 0.0))
    elif show_table:
        # Dining/kitchen table + framed wall art + chairs
        add_box("Wall_Frame", (1.28, 0.08, 0.96), (1.15, 1.44, 2.00), mat_frame, stage_col)
        add_box("Wall_Canvas", (1.06, 0.09, 0.76), (1.15, 1.42, 2.00), mat_canvas, stage_col)
        add_uv_sphere("Frame_Doodle_Plate", 0.24, (1.15, 1.37, 1.92), (1.0, 0.2, 0.35), make_mat("Doodle_Gold", "#C99642"), stage_col)

        table_top_z = 0.68
        mat_tt = make_mat("Table_Top", pal["table_top"])
        mat_tl = make_mat("Table_Leg", pal["table_leg"])
        add_box("Table_Top", (2.35, 0.82, 0.075), (0.0, -0.34, table_top_z - 0.037), mat_tt, stage_col)
        add_box("Table_Apron", (2.28, 0.72, 0.09), (0.0, -0.34, table_top_z - 0.11), mat_tl, stage_col)
        for lx in (-0.98, 0.98):
            for ly in (-0.64, -0.04):
                add_box(f"Table_Leg_{lx}_{ly}", (0.09, 0.09, table_top_z - 0.08), (lx, ly, (table_top_z - 0.08) * 0.5), mat_tl, stage_col)
        for cx in (-0.62, 0.62):
            add_box(f"Chair_Back_{cx}", (0.48, 0.06, 0.16), (cx, 0.28, 0.96), mat_tl, stage_col)
            for ox in (-0.19, 0.19):
                add_box(f"Chair_Post_{cx}_{ox}", (0.06, 0.06, 0.90), (cx + ox, 0.28, 0.45), mat_tl, stage_col)

        if "fries_tray" in needed:
            tray_mat = make_mat("Prop_TrayRed", "#9E4742")
            fry_mat = make_mat("Prop_FryGold", "#D6B24C")
            add_box("Fries_Tray", (0.36, 0.24, 0.11), (-0.34, -0.32, table_top_z + 0.055), tray_mat, stage_col)
            for i in range(7):
                fx = -0.34 + (i - 3) * 0.044
                fb = add_box(f"Fry_Bar_{i}", (0.032, 0.032, 0.22), (fx, -0.32, table_top_z + 0.17), fry_mat, stage_col, rot=(0.0, math.radians((i - 3) * 6), 0.0))
                env_objs["fries_bars"].append(fb)
        if "burger_box" in needed:
            add_box("Burger_Box", (0.34, 0.28, 0.16), (0.30, -0.32, table_top_z + 0.08), make_mat("Prop_BurgerBox", "#C99642"), stage_col)

    # Zero black dome foreground blobs! (Clean eyeless architectural framing only.)
    return env_objs


def aim_camera(cam: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - cam.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam.rotation_euler = rot_quat.to_euler()


def main() -> int:
    args = parse_cli_args()
    shots_path = Path(args.shot_json)
    shots_data = json.loads(shots_path.read_text(encoding="utf-8"))
    cast_path = Path(args.cast_json)
    cast_data = json.loads(cast_path.read_text(encoding="utf-8")) if cast_path.is_file() else {}
    chars_reg = cast_data.get("characters") or {}

    prosody_frames: list[dict[str, Any]] = []
    if args.prosody_json and Path(args.prosody_json).is_file():
        p_doc = json.loads(Path(args.prosody_json).read_text(encoding="utf-8"))
        prosody_frames = list(p_doc.get("frames") or [])
        if not prosody_frames and isinstance(p_doc.get("scenes"), dict):
            for sc_rows in p_doc["scenes"].values():
                if isinstance(sc_rows, list):
                    prosody_frames.extend(sc_rows)

    lipsync_dense_by_char: dict[str, list[str]] = {}
    if args.lipsync_json and Path(args.lipsync_json).is_file():
        ls_doc = json.loads(Path(args.lipsync_json).read_text(encoding="utf-8"))
        ls_total = max(1, int(ls_doc.get("total_frames") or 1))
        for cid, kfs in (ls_doc.get("characters") or {}).items():
            arr = ["X"] * (ls_total + 4)
            sorted_kfs = sorted((kfs or []), key=lambda r: int(r.get("frame", 0)))
            cur_sh = "X"
            ki = 0
            for fi in range(len(arr)):
                while ki < len(sorted_kfs) and int(sorted_kfs[ki].get("frame", 0)) <= fi:
                    cur_sh = str(sorted_kfs[ki].get("shape") or "X").upper()
                    ki += 1
                arr[fi] = cur_sh
            lipsync_dense_by_char[str(cid).strip().lower()] = arr

    def _lipsync_shape_at(char_id: str, frame_1based: int) -> str:
        arr = lipsync_dense_by_char.get(str(char_id or "").strip().lower())
        if not arr:
            return "X"
        idx = max(0, min(len(arr) - 1, frame_1based - 1))
        return arr[idx]

    physics_events: list[dict[str, Any]] = []
    if args.physics_events and Path(args.physics_events).is_file():
        pe_doc = json.loads(Path(args.physics_events).read_text(encoding="utf-8"))
        if isinstance(pe_doc, list):
            physics_events = pe_doc

    clear_scene()
    scene = bpy.context.scene
    width, height = (540, 960) if args.aspect == "9:16" else (960, 540)
    target_w, target_h = (1080, 1920) if args.aspect == "9:16" else (1920, 1080)
    fps = int(args.fps)
    setup_workbench_and_gp(scene, width, height, fps)

    stage_col = bpy.data.collections.new("Stage")
    env_col = bpy.data.collections.new("Environment")
    scene.collection.children.link(stage_col)
    scene.collection.children.link(env_col)

    # Flatten beats across all shots with exact frame ranges locked to WAV durations
    shots = shots_data.get("shots") or []
    timeline_beats: list[dict[str, Any]] = []
    cur_frame = 1
    for sh in shots:
        dur_s = float(sh.get("duration_sec") or 2.0)
        n_f = max(24, int(math.ceil(dur_s * fps)))
        cb = sh.get("comedy_blueprint") if isinstance(sh.get("comedy_blueprint"), dict) else {}
        beats = cb.get("beats") or []
        if not beats:
            cur_frame += n_f
            continue
        for b in beats:
            sf = float(b.get("start_frac") or 0.0)
            ef = float(b.get("end_frac") or 1.0)
            f0 = cur_frame + int(round(sf * n_f))
            f1 = max(f0 + 2, cur_frame + int(round(ef * n_f)))
            timeline_beats.append({**b, "_f0": f0, "_f1": f1})
        cur_frame += n_f

    total_frames = max(24, cur_frame - 1)
    scene.frame_start = 1
    scene.frame_end = total_frames
    scene.frame_step = max(1, int(args.frame_step))

    first_room = str((timeline_beats[0].get("room") if timeline_beats else None) or "dining_table")
    first_pal = str(shots_data.get("palette") or "interior_olive")
    if first_room in ("office_cubicle", "server_room", "startup_stage") and first_pal in ("night_dread", "interior_olive"):
        first_pal = "office_warm"
    needed_props: set[str] = set()
    for tb in timeline_beats:
        for pn in (tb.get("exact_props") or []):
            needed_props.add(str(pn).lower())
        if tb.get("prop"):
            needed_props.add(str(tb.get("prop")).lower())
    choreo_id = str(shots_data.get("choreography_id") or "").strip().lower()
    if not choreo_id and timeline_beats:
        choreo_id = str(timeline_beats[0].get("choreography_id") or "").strip().lower()
    is_phone_drop = (choreo_id == "phone_drop_in_bed") or any(
        str(tb.get("action_choreography") or tb.get("action") or "") in ("phone_drop_in_bed", "scroll_drop_on_face")
        for tb in timeline_beats
    )
    alarm_times = [str(tb.get("alarm_time") or "").strip() for tb in timeline_beats if str(tb.get("alarm_time") or "").strip()]
    if is_phone_drop and not alarm_times:
        alarm_times = ["1:12", "1:13"]
    env = build_room_and_props(
        first_room,
        first_pal,
        args.watermark,
        stage_col,
        env_col,
        needed_props=needed_props,
        alarm_times=alarm_times,
        has_hero_phone=is_phone_drop,
    )

    # Create cast characters (left & right anchored consistently!)
    left_id = "sam_sarcastic"
    right_id = "dev_chaotic_friend" if is_phone_drop else "maya_spouse"
    if timeline_beats:
        tb0 = timeline_beats[0]
        if tb0.get("speaker") == "left":
            left_id = str(tb0.get("speaker_id") or left_id)
            right_id = str(tb0.get("listener_id") or right_id)
        else:
            right_id = str(tb0.get("speaker_id") or right_id)
            left_id = str(tb0.get("listener_id") or left_id)

    l_meta = chars_reg.get(left_id) or {}
    r_meta = chars_reg.get(right_id) or {}
    l_hex = normalize_rico_hex(str((l_meta.get("colors") or {}).get("primary") or "#8E6B6B"))
    r_hex = normalize_rico_hex(str((r_meta.get("colors") or {}).get("primary") or "#58636D"))
    if r_hex == l_hex:
        r_hex = "#58636D" if l_hex != "#58636D" else "#5C6F5B"
    char_l = RicoCharacter3D(
        "Sam", -0.70, 1.0,
        l_hex,
        list(l_meta.get("accessories") or ["backward_cap"]),
        float(l_meta.get("height_scale") or 1.0),
        stage_col,
    )
    char_r = RicoCharacter3D(
        "RightChar", 1.52 if is_phone_drop else 0.62, -1.0,
        r_hex,
        list(r_meta.get("accessories") or (["headphones"] if is_phone_drop else ["glasses", "ponytail_bow"])),
        float(r_meta.get("height_scale") or 0.96),
        stage_col,
    )

    # Create active 3D camera
    cam_data = bpy.data.cameras.new(name="Rico_Cam_Data")
    cam_data.lens = 35.0
    cam_obj = bpy.data.objects.new(name="Rico_Cam", object_data=cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    # Attach global Grease Pencil Line Art + 8fps Noise boil!
    build_grease_pencil_lineart(scene, stage_col, cam_obj)

    vantages_rendered: set[str] = set()
    phone_dropped_yet = False
    # Keyframe beats + 12fps stepped acting + mouth lip-sync + multi-vantage 3D cameras
    for b_idx, b in enumerate(timeline_beats):
        f0, f1 = int(b["_f0"]), int(b["_f1"])
        cam_mode = str(b.get("rico_camera_mode") or b.get("camera_mode") or "wide_tiny_stage")
        vantage = str(b.get("camera_vantage") or "")
        if not vantage:
            if cam_mode in ("staring_cu_hold", "snap_reaction_cu"):
                vantage = "vantage_closeup_reaction"
            elif cam_mode == "worms_eye_looming":
                vantage = "vantage_low_prop_worms_eye"
            elif cam_mode == "crowd_silhouette_ots":
                vantage = "vantage_ots_doorway"
            elif cam_mode == "rack_focus_prop_to_face":
                vantage = "vantage_side_action"
            else:
                vantage = "vantage_wide_establishing"
        vantages_rendered.add(vantage)

        speaker = "right" if b.get("speaker") == "right" else "left"
        target_char = char_r if speaker == "right" else char_l
        other_char = char_l if speaker == "right" else char_r
        expr_l = str(b.get("expression_left") or "neutral_deadpan")
        expr_r = str(b.get("expression_right") or "smug_scheming")
        morph_l = str(b.get("body_morph_left") or "skinny_bean")
        morph_r = str(b.get("body_morph_right") or "skinny_bean")
        act = str(b.get("action_choreography") or b.get("action") or "idle")
        view_l = str(b.get("view_angle_left") or ("front" if cam_mode in ("staring_cu_hold", "snap_reaction_cu") else "three_quarter"))
        view_r = str(b.get("view_angle_right") or ("front" if cam_mode in ("staring_cu_hold", "snap_reaction_cu") else "three_quarter"))
        ex_pose = str(b.get("extreme_pose") or "none")
        sil_l = bool(b.get("silhouette")) and speaker == "left"
        sil_r = bool(b.get("silhouette")) and speaker == "right"
        speaking_text = bool(str(b.get("line_text") or "").strip())

        # Hide nightstand & its child props on doorway cuts (strict parent-furniture binding!)
        show_nightstand = vantage != "vantage_ots_doorway"
        for nobj in env.get("nightstand_objs") or []:
            nobj.hide_render = not show_nightstand
            nobj.hide_viewport = not show_nightstand
            nobj.keyframe_insert(data_path="hide_render", frame=f0)

        # State-driven 3D fries_tray visibility (only when fries_tray exists)
        if env["fries_bars"]:
            ps = b.get("prop_state") or {}
            ft = ps.get("fries_tray") if isinstance(ps, dict) else None
            fill = ft.get("fillLevel") if isinstance(ft, dict) else ft
            if fill not in ("full", "half", "empty"):
                fill = "empty" if cam_mode in ("snap_reaction_cu", "worms_eye_looming", "staring_cu_hold") else ("half" if cam_mode == "rack_focus_prop_to_face" else "full")
            keep_n = 7 if fill == "full" else (3 if fill == "half" else 0)
            for fi, fbar in enumerate(env["fries_bars"]):
                fbar.scale = (0.032, 0.032, 0.22) if fi < keep_n else (0.0001, 0.0001, 0.0001)
                fbar.keyframe_insert(data_path="scale", frame=f0)

        # Toggle dynamic bedroom alarm LED display times (hide all on doorway cuts!)
        alarm_texts_map = env.get("alarm_texts") or {}
        if alarm_texts_map:
            desired_t = str(b.get("alarm_time") or "").strip()
            if desired_t not in alarm_texts_map:
                desired_t = list(alarm_texts_map.keys())[-1 if (b_idx >= len(timeline_beats) - 2) else 0]
            for lbl, tobj in alarm_texts_map.items():
                vis = show_nightstand and (lbl == desired_t)
                tobj.scale = (1.0, 1.0, 1.0) if vis else (0.0001, 0.0001, 0.0001)
                tobj.keyframe_insert(data_path="scale", frame=f0)

        # Animate bedroom pillow & duvet toss behind/aside on spring_out_of_bed so faces are 100% clear!
        if env.get("pillow") and env.get("duvet"):
            if act == "spring_out_of_bed":
                env["pillow"].location = (-1.32, 0.78, 1.02)
                env["pillow"].rotation_euler = Euler((0.0, math.radians(-32), 0.0))
                env["duvet"].location = (-0.95, 0.85, 0.68)
                env["duvet"].rotation_euler = Euler((0.0, math.radians(-18), 0.0))
            else:
                env["pillow"].location = (-1.12, 0.52, 0.52)
                env["pillow"].rotation_euler = Euler((0.0, 0.0, 0.0))
                env["duvet"].location = (-0.22, 0.52, 0.49)
                env["duvet"].rotation_euler = Euler((0.0, 0.0, 0.0))
            for bo in (env["pillow"], env["duvet"]):
                bo.keyframe_insert(data_path="location", frame=f0)
                bo.keyframe_insert(data_path="rotation_euler", frame=f0)

        # Detect story-specific tech/deploy panic beats for animated server rack + ERROR 500 monitor + steam!
        line_low = str(b.get("line_text") or "").lower()
        sc_id_low = str(b.get("_scene_id") or b.get("scene_id") or "").lower()
        is_scene_1 = sc_id_low.endswith("_1") or sc_id_low == "scene_1"
        is_server_panic = (not is_scene_1) and (
            any(k in line_low for k in ("blinking", "red", "screaming", "kettle", "crash", "down", "error", "weekend", "canceled", "worked completely fine"))
            or str(b.get("room") or "") == "server_room"
            or cam_mode in ("snap_reaction_cu", "worms_eye_looming", "staring_cu_hold")
        ) and bool(env.get("rack_leds_red"))
        is_steam_beat = (not is_scene_1) and (
            any(k in line_low for k in ("kettle", "screaming", "blinking", "red", "server"))
            or str(b.get("room") or "") == "server_room"
        )

        # Toggle glowing monitor green code -> blazing RED ERROR 500!
        if env.get("code_screen_objs") and env.get("err_screen_objs"):
            for co in env["code_screen_objs"]:
                co.hide_render = is_server_panic
                co.keyframe_insert(data_path="hide_render", frame=f0)
            for eo in env["err_screen_objs"]:
                eo.hide_render = not is_server_panic
                eo.keyframe_insert(data_path="hide_render", frame=f0)

        # True 3D Multi-Vantage Camera Rig — ALWAYS locks speaking close-ups/OTS onto active speaker_id!
        cam_data.dof.use_dof = False
        if is_phone_drop:
            if vantage == "vantage_ots_doorway":
                cam_obj.location = (0.35, -3.25, 1.32)
                cam_data.lens = 42.0
                aim_camera(cam_obj, (1.58, 0.78, 1.15))
            elif vantage == "vantage_side_action" or act == "scroll_drop_on_face":
                cam_obj.location = (-0.82, -3.25, 1.12)
                cam_data.lens = 38.0
                aim_camera(cam_obj, (-0.96, 0.44, 0.98))
            elif vantage == "vantage_closeup_reaction" or cam_mode == "staring_cu_hold":
                cam_obj.location = (-1.14, -2.75, 0.90)
                cam_data.lens = 52.0
                aim_camera(cam_obj, (-1.14, 0.42, 0.78))
            else:
                cam_obj.location = (0.12, -5.85, 1.52)
                cam_data.lens = 26.0
                aim_camera(cam_obj, (0.05, 0.46, 0.96))
        elif cam_mode == "staring_cu_hold":
            # Dead-center close-up on reacting character's head (silent punchline hold!)
            cam_obj.location = (target_char.x_pos, -2.85, 1.28)
            cam_data.lens = 68.0
            aim_camera(cam_obj, (target_char.x_pos, -0.25, 1.26))
        elif cam_mode == "snap_reaction_cu" or vantage == "vantage_closeup_reaction":
            # Lock tightly onto ACTIVE SPEAKER's head (never off-screen!)
            cam_obj.location = (target_char.x_pos, -3.05, 1.30)
            cam_data.lens = 62.0
            aim_camera(cam_obj, (target_char.x_pos, -0.20, 1.24))
        elif vantage == "vantage_ots_doorway":
            # Over-the-shoulder strictly aimed at ACTIVE SPEAKER's head + background rack/desk!
            cam_x = target_char.x_pos - 0.85 if speaker == "right" else target_char.x_pos + 0.85
            cam_obj.location = (cam_x, -3.25, 1.28)
            cam_data.lens = 38.0
            aim_camera(cam_obj, (target_char.x_pos, 0.10, 1.16))
        elif vantage == "vantage_low_prop_worms_eye":
            if env.get("alarm_body") and not env.get("rack_objs"):
                cam_obj.location = (0.48, -2.55, 0.52)
                cam_data.lens = 18.0
                aim_camera(cam_obj, (0.05, 0.12, 1.06))
            else:
                # Wide low-angle aimed at active speaker + background rack/props!
                cam_obj.location = (target_char.x_pos * 0.45, -3.05, 0.42)
                cam_data.lens = 22.0
                aim_camera(cam_obj, (target_char.x_pos * 0.55 + (0.28 if env.get("rack_objs") else 0.0), 0.18, 1.18))
        elif vantage == "vantage_side_action":
            cam_obj.location = (-1.65 if target_char.x_pos <= 0 else 1.65, -3.85, 1.28)
            cam_data.lens = 30.0
            aim_camera(cam_obj, (target_char.x_pos * 0.35 + (0.22 if env.get("rack_objs") else 0.0), 0.16, 1.04))
        elif cam_mode == "rack_focus_prop_to_face":
            cam_obj.location = (0.18, -4.65, 1.36)
            cam_data.lens = 28.0
            aim_camera(cam_obj, (target_char.x_pos * 0.45 + (0.18 if env.get("rack_objs") else 0.0), 0.10, 1.08))
            cam_data.dof.use_dof = True
            cam_data.dof.aperture_fstop = 2.0
            cam_data.dof.focus_distance = 3.8
            cam_data.dof.keyframe_insert(data_path="focus_distance", frame=f0)
            cam_data.dof.focus_distance = 4.6
            cam_data.dof.keyframe_insert(data_path="focus_distance", frame=min(f1, f0 + 8))
        else:
            # vantage_wide_establishing: full grounded desk + BOTH characters + server rack in frame!
            cam_obj.location = (0.12, -5.65, 1.50)
            cam_data.lens = 26.0
            aim_camera(cam_obj, (0.10, 0.22, 1.00))

        cam_obj.keyframe_insert(data_path="location", frame=f0)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=f0)
        cam_data.keyframe_insert(data_path="lens", frame=f0)
        cam_data.dof.keyframe_insert(data_path="use_dof", frame=f0)

        # Pick story-matched expressive action for active speaker (never frozen 45° sticks!)
        spk_act = act
        if "worked completely fine" in line_low or "dark mode" in line_low:
            spk_act = "smug_shrug"
        elif "css" in line_low or "4:59" in line_low or "pushing straight" in line_low:
            spk_act = "type_furiously"
        elif "weekend" in line_low or "canceled" in line_low:
            spk_act = "facepalm_slump"
        elif "blinking" in line_low or "kettle" in line_low or "screaming" in line_low:
            spk_act = "wave_panic"

        # Stepped 12fps acting + Rhubarb lip-sync + animated 6Hz red server rack LEDs + rising steam puffs!
        blink_f = f0 + int((f1 - f0) * 0.55)
        beat_len = max(2, f1 - f0)
        phone_hero = env.get("phone_hero")
        impact_flash = env.get("impact_flash")
        for ff in range(f0, f1 + 1, 2):
            u = max(0.0, min(1.0, (ff - f0) / float(beat_len)))
            p_idx = min(max(0, len(prosody_frames) - 1), ff - 1)
            rms = float(prosody_frames[p_idx].get("rms", 0.3)) if prosody_frames else 0.35
            is_blink_now = (cam_mode == "staring_cu_hold" and blink_f <= ff < blink_f + 4)

            # Blinking server rack LEDs (calm green -> 6Hz flashing bright red!)
            if env.get("rack_leds_green") and env.get("rack_leds_red"):
                flash_on = ((ff // 2) % 2 == 0)  # 6Hz at 24fps!
                for si_i, (lg, lr) in enumerate(zip(env["rack_leds_green"], env["rack_leds_red"])):
                    if is_server_panic:
                        red_vis = flash_on if (si_i % 2 == 0) else (not flash_on)
                        lg.hide_render = True
                        lr.hide_render = not red_vis
                    else:
                        calm_vis = ((ff // 6 + si_i) % 3 != 0)
                        lg.hide_render = not calm_vis
                        lr.hide_render = True
                    lg.keyframe_insert(data_path="hide_render", frame=ff)
                    lr.keyframe_insert(data_path="hide_render", frame=ff)

            # Rising cartoon steam puffs above server rack on panic/kettle lines!
            if env.get("steam_puffs"):
                for sp_i, pf in enumerate(env["steam_puffs"]):
                    if is_steam_beat:
                        cycle = ((ff * 0.08) + sp_i * 0.25) % 1.0
                        pf.hide_render = False
                        pf.location = (0.98 + math.sin(ff * 0.25 + sp_i * 1.3) * 0.20 + cycle * 0.14, 0.85, 2.40 + cycle * 1.05)
                        s_pf = 0.45 + 0.58 * cycle
                        pf.scale = (1.10 * s_pf, 0.72 * s_pf, 0.82 * s_pf)
                    else:
                        pf.hide_render = True
                        pf.scale = (0.0001, 0.0001, 0.0001)
                    pf.keyframe_insert(data_path="hide_render", frame=ff)
                    pf.keyframe_insert(data_path="location", frame=ff)
                    pf.keyframe_insert(data_path="scale", frame=ff)

            sam_bump = 0.0
            sam_stars = False
            sam_act = spk_act if speaker == "left" else ("look_down_shock" if expr_l == "wide_eyed_shock" else "idle")
            right_act = spk_act if speaker == "right" else ("look_down_shock" if expr_r == "wide_eyed_shock" else "idle")
            if is_phone_drop:
                if act == "scroll_drop_on_face" or (b_idx == 2):
                    phone_dropped_yet = True
                    if u < 0.30:
                        trem = 0.045 * math.sin(ff * 1.7)
                        if phone_hero:
                            phone_hero.location = (-1.09 + trem, 0.28, 1.50)
                            phone_hero.rotation_euler = Euler((math.radians(-24), math.radians(trem * 180), 0.0))
                        if impact_flash:
                            impact_flash.scale = (0.0001, 0.0001, 0.0001)
                    elif u < 0.52:
                        ft_n = (u - 0.30) / 0.22
                        drop_z = 1.50 - 0.64 * (ft_n * ft_n)
                        if phone_hero:
                            phone_hero.location = (-1.09, 0.24, drop_z)
                            phone_hero.rotation_euler = Euler((math.radians(-24 + ft_n * 22), math.radians(ft_n * 18), 0.0))
                        if impact_flash:
                            impact_flash.scale = (0.0001, 0.0001, 0.0001)
                    else:
                        bt_n = min(1.0, (u - 0.52) / 0.35)
                        bounce_z = 0.86 - 0.28 * bt_n + 0.24 * math.sin(bt_n * math.pi)
                        if phone_hero:
                            phone_hero.location = (-1.09 + bt_n * 0.72, 0.34, bounce_z)
                            phone_hero.rotation_euler = Euler((math.radians(-46 + bt_n * 135), math.radians(bt_n * 65), 0.0))
                        if impact_flash:
                            flash_on = u < 0.64
                            fs = 1.25 if flash_on else 0.0001
                            impact_flash.scale = (fs, 0.25 if flash_on else 0.0001, fs * 0.85)
                        sam_bump = min(1.0, (u - 0.52) / 0.16)
                        sam_stars = True
                    sam_act = "scroll_drop_on_face"
                elif phone_dropped_yet or cam_mode == "staring_cu_hold":
                    if phone_hero:
                        phone_hero.location = (-0.37, 0.36, 0.58)
                        phone_hero.rotation_euler = Euler((math.radians(89), math.radians(40), 0.0))
                    if impact_flash:
                        impact_flash.scale = (0.0001, 0.0001, 0.0001)
                    sam_bump = 1.0
                    sam_stars = True
                    sam_act = "idle"
                else:
                    trem = 0.045 * math.sin(ff * 1.7)
                    if phone_hero:
                        phone_hero.location = (-1.09 + trem, 0.28, 1.50)
                        phone_hero.rotation_euler = Euler((math.radians(-24), math.radians(trem * 180), 0.0))
                    if impact_flash:
                        impact_flash.scale = (0.0001, 0.0001, 0.0001)
                    sam_act = "phone_drop_in_bed"
                if phone_hero:
                    phone_hero.keyframe_insert(data_path="location", frame=ff)
                    phone_hero.keyframe_insert(data_path="rotation_euler", frame=ff)
                if impact_flash:
                    impact_flash.keyframe_insert(data_path="scale", frame=ff)

            # Frame-accurate per-character Rhubarb mouth shapes (strictly single active speaker!)
            shape_l = _lipsync_shape_at(left_id, ff) if (speaking_text and speaker == "left") else "X"
            shape_r = _lipsync_shape_at(right_id, ff) if (speaking_text and speaker == "right") else "X"
            show_sweat_l = (cam_mode == "staring_cu_hold" and speaker == "left") or (is_server_panic and speaker == "left")
            show_sweat_r = (cam_mode == "staring_cu_hold" and speaker == "right")

            char_l.keyframe_state(
                ff,
                expr=expr_l,
                action=sam_act,
                morph=morph_l,
                view_angle=view_l,
                extreme_pose=(ex_pose if speaker == "left" else "none"),
                is_speaking=(speaking_text and speaker == "left"),
                mouth_open=rms,
                mouth_shape=shape_l,
                silhouette=sil_l,
                blink=(is_blink_now and (speaker == "left" or is_phone_drop)),
                beat_f0=f0,
                beat_f1=f1,
                force_lying=is_phone_drop,
                forehead_bump=sam_bump,
                dizzy_stars=sam_stars,
                show_sweat=show_sweat_l,
            )
            char_r.keyframe_state(
                ff,
                expr=expr_r,
                action=right_act,
                morph=morph_r,
                view_angle=view_r,
                extreme_pose=(ex_pose if speaker == "right" else "none"),
                is_speaking=(speaking_text and speaker == "right"),
                mouth_open=rms,
                mouth_shape=shape_r,
                silhouette=sil_r,
                blink=(is_blink_now and speaker == "right" and not is_phone_drop),
                beat_f0=f0,
                beat_f1=f1,
                show_sweat=show_sweat_r,
                override_x=(1.58 if is_phone_drop else None),
            )

    # Hard cuts between camera angles (CONSTANT interpolation)
    set_keyframe_interp_constant(cam_obj)
    set_keyframe_interp_constant(cam_data)
    char_l.finalize_stepped_12fps()
    char_r.finalize_stepped_12fps()
    for fbar in env["fries_bars"]:
        set_keyframe_interp_constant(fbar)
    for tobj in (env.get("alarm_texts") or {}).values():
        set_keyframe_interp_constant(tobj)
    for nobj in env.get("nightstand_objs") or []:
        set_keyframe_interp_constant(nobj)
    for group_k in ("code_screen_objs", "err_screen_objs", "rack_leds_green", "rack_leds_red", "steam_puffs"):
        for obj in env.get(group_k) or []:
            set_keyframe_interp_constant(obj)
    for k_obj in ("pillow", "duvet", "phone_hero", "impact_flash"):
        if env.get(k_obj):
            set_keyframe_interp_constant(env[k_obj])

    # Render PNG sequence to temp dir, then crisp Lanczos + gentle unsharp encode to 1080x1920!
    out_mp4 = Path(args.out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="rico_gp_") as td:
        frame_pattern = str(Path(td) / "frame_####")
        scene.render.filepath = frame_pattern
        bpy.ops.render.render(animation=True)

        pngs = sorted(Path(td).glob("frame_*.png"))
        if not pngs:
            raise RuntimeError("Blender rendered zero PNG frames!")

        # Build exact-duration concat list so ANY frame_step (1, 2, 3...) stays 100% locked to audio!
        frame_dur = max(1, int(args.frame_step)) / float(fps)
        list_path = Path(td) / "frames.txt"
        lines = []
        for p in pngs:
            safe_p = p.resolve().as_posix().replace("'", "'\\''")
            lines.append(f"file '{safe_p}'")
            lines.append(f"duration {frame_dur:.6f}")
        safe_last = pngs[-1].resolve().as_posix().replace("'", "'\\''")
        lines.append(f"file '{safe_last}'")
        list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

        cmd = [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0",
            "-i", str(list_path),
            "-vf", f"scale={target_w}:{target_h}:flags=lanczos,unsharp=3:3:0.45:3:3:0.0,format=yuv420p",
            "-r", str(fps),
            "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-an",
            str(out_mp4),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg encode failed: {proc.stderr[-1500:]}")

    meta = {
        "renderer_backend": "blender_gp_3d2d",
        "blender_version": ".".join(str(x) for x in bpy.app.version),
        "gp_mode": "v3_4.3+" if IS_BLENDER_43 else "legacy_gpencil_4.0",
        "render_engine": "BLENDER_WORKBENCH",
        "internal_resolution": f"{width}x{height}",
        "output_resolution": f"{target_w}x{target_h}",
        "fps": fps,
        "total_frames": total_frames,
        "frame_step": int(args.frame_step),
        "beats_count": len(timeline_beats),
        "vantages": sorted(vantages_rendered),
        "physics_events_count": len(physics_events),
        "duration_s": round(total_frames / float(fps), 3),
    }
    if args.meta_out:
        mp = Path(args.meta_out)
        mp.parent.mkdir(parents=True, exist_ok=True)
        mp.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(meta, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
