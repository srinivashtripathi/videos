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
        "wall": "#ECE8CE",
        "floor": "#D2CCA4",
        "trim": "#B7B18C",
        "table_top": "#8C6245",
        "table_leg": "#5C3E2A",
        "window": "#CFE0E6",
    },
    "interior_olive": {
        "wall": "#989A86",
        "floor": "#6A6C5B",
        "trim": "#7F826E",
        "table_top": "#8B6042",
        "table_leg": "#533724",
        "window": "#C6D6DC",
    },
    "night_dread": {
        "wall": "#464D55",
        "floor": "#25292E",
        "trim": "#343A41",
        "table_top": "#564E49",
        "table_leg": "#2D2825",
        "window": "#5C6B78",
    },
    "gym_muted": {
        "wall": "#C2C1B0",
        "floor": "#8E8D7E",
        "trim": "#A7A696",
        "table_top": "#84664F",
        "table_leg": "#523D2D",
        "window": "#CBD7DC",
    },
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


def make_mat(name: str, hx: str, alpha: float = 1.0) -> bpy.types.Material:
    existing = bpy.data.materials.get(name)
    if existing is not None:
        return existing
    mat = bpy.data.materials.new(name=name)
    rgba = hex_to_linear_rgba(hx, alpha)
    mat.diffuse_color = rgba
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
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
    for fc in ad.action.fcurves:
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


def add_rubber_hose_curve(name: str, pts: list[tuple[float, float, float]], bevel: float, mat: bpy.types.Material, col: bpy.types.Collection) -> bpy.types.Object:
    curve_data = bpy.data.curves.new(name=f"{name}_data", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = bevel
    curve_data.bevel_resolution = 3
    curve_data.use_fill_caps = True
    spline = curve_data.splines.new(type="BEZIER")
    spline.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        bp = spline.bezier_points[i]
        bp.co = Vector(p)
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve_data)
    obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj


def update_curve_points(curve_obj: bpy.types.Object, pts: list[tuple[float, float, float]], frame: int) -> None:
    spline = curve_obj.data.splines[0]
    for i, p in enumerate(pts):
        bp = spline.bezier_points[i]
        bp.co = Vector(p)
        bp.keyframe_insert(data_path="co", frame=frame)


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
    scene.view_settings.exposure = 0.0

    sh = scene.display.shading
    sh.light = "STUDIO"
    sh.color_type = "MATERIAL"
    sh.show_shadows = True
    sh.shadow_intensity = 0.18
    sh.show_object_outline = False
    sh.show_cavity = False
    if hasattr(sh, "show_specular_highlight"):
        sh.show_specular_highlight = False


def build_grease_pencil_lineart(scene: bpy.types.Scene, stage_col: bpy.types.Collection, cam: bpy.types.Object) -> None:
    """Attach global Line Art + 8fps Noise line-boil modifier (Blender 3.x/4.0-4.2 and 4.3+ safe)."""
    ink_mat = bpy.data.materials.new(name="Rico_GP_Ink")
    bpy.data.materials.create_gpencil_data(ink_mat)
    ink_mat.grease_pencil.color = hex_to_linear_rgba("#1A1A18", 1.0)
    ink_mat.grease_pencil.show_stroke = True
    ink_mat.grease_pencil.show_fill = False

    if IS_BLENDER_43:
        gp_data = bpy.data.grease_pencils_v3.new("Rico_LineArt_Data")
        gp_obj = bpy.data.objects.new("Rico_LineArt", gp_data)
        scene.collection.objects.link(gp_obj)
        gp_data.materials.append(ink_mat)
        layer = gp_data.layers.new("Lines")
        la = gp_obj.modifiers.new(name="LineArt", type="GREASE_PENCIL_LINEART")
        la.source_type = "COLLECTION"
        la.source_collection = stage_col
        la.target_layer = layer.name
        la.target_material = ink_mat
        la.thickness = 14
        la.crease_threshold = math.radians(135)
        la.use_contour = True
        la.use_crease = True
        la.use_material = True
        la.use_intersection = True
        ns = gp_obj.modifiers.new(name="InkBoil", type="GREASE_PENCIL_NOISE")
        ns.factor = 0.14
        ns.factor_thickness = 0.18
        ns.use_random = True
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

        self.mat_head = make_mat(f"{name}_head_mat", "#EFECE0")
        self.mat_torso = make_mat(f"{name}_torso_mat", normalize_rico_hex(accent_hex))
        self.mat_ink = make_mat(f"{name}_ink_mat", "#1A1A18")
        self.mat_eye = make_mat(f"{name}_eye_mat", "#FBFBF4")
        self.mat_mouth = make_mat(f"{name}_mouth_mat", "#451A1A")
        self.mat_tongue = make_mat(f"{name}_tongue_mat", "#A34040")
        self.mat_shoe = make_mat(f"{name}_shoe_mat", "#262623")
        self.mat_hand = make_mat(f"{name}_hand_mat", "#F5F3E8")
        self.mat_nose = make_mat(f"{name}_nose_mat", "#E5E0CE")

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

        # Sculpted 3-bump bulbous Rico nose
        self.nose_c = add_uv_sphere(f"{name}_NoseC", 0.042, (0.0, -0.30, 0.015), (1.0, 0.85, 0.85), self.mat_nose, col, segs=10, rings=8)
        self.nose_l = add_uv_sphere(f"{name}_NoseL", 0.028, (-0.034, -0.29, 0.01), (1.0, 0.8, 0.8), self.mat_nose, col, segs=10, rings=8)
        self.nose_r = add_uv_sphere(f"{name}_NoseR", 0.028, (0.034, -0.29, 0.01), (1.0, 0.8, 0.8), self.mat_nose, col, segs=10, rings=8)
        for nobj in (self.nose_c, self.nose_l, self.nose_r):
            nobj.parent = self.head_pivot

        # Animated mouth cavity
        self.mouth = add_uv_sphere(f"{name}_Mouth", 0.075, (0.0, -0.268, -0.09), (1.35, 0.42, 0.24), self.mat_mouth, col, segs=12, rings=8)
        self.mouth.parent = self.head_pivot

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
        silhouette: bool,
        blink: bool,
        beat_f0: int = 1,
        beat_f1: int = 24,
        base_z: float = 0.0,
    ) -> None:
        local_f = max(0, frame - beat_f0)
        beat_len = max(2, beat_f1 - beat_f0)
        u = max(0.0, min(1.0, local_f / float(beat_len)))

        # 1. Silhouette material toggle + animated walk-in over frames 0..18!
        sil_active = bool(silhouette) and local_f < 18
        if sil_active:
            self.mat_head.diffuse_color = (0.02, 0.02, 0.02, 1.0)
            self.mat_torso.diffuse_color = (0.02, 0.02, 0.02, 1.0)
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

        # 4. Head turn angle (true 3D turn — NEVER flip midground away from partner!)
        yaw = 0.0
        if view_angle == "three_quarter":
            yaw = math.radians(-26.0 if self.facing_sign > 0 else 26.0)
        elif view_angle == "side_profile":
            yaw = math.radians(-62.0 if self.facing_sign > 0 else 62.0)
        pitch = 0.0
        if action == "look_down_shock":
            pitch = math.radians(-16.0)
        elif expr in ("evil_looming", "smug_scheming"):
            pitch = math.radians(5.0)
        self.head_pivot.rotation_euler = Euler((pitch, 0.0, yaw))
        self.head_pivot.keyframe_insert(data_path="rotation_euler", frame=frame)

        # 5. Eye blink / shock / smug scaling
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

        # 6. Eyebrows
        if is_angry:
            self.brow_l.rotation_euler = Euler((0.0, math.radians(-22), 0.0))
            self.brow_r.rotation_euler = Euler((0.0, math.radians(22), 0.0))
            bz = 0.24
        elif is_shock:
            self.brow_l.rotation_euler = Euler((0.0, math.radians(12), 0.0))
            self.brow_r.rotation_euler = Euler((0.0, math.radians(-12), 0.0))
            bz = 0.305
        elif is_smug:
            self.brow_l.rotation_euler = Euler((0.0, math.radians(6), 0.0))
            self.brow_r.rotation_euler = Euler((0.0, math.radians(-16), 0.0))
            bz = 0.265
        else:
            self.brow_l.rotation_euler = Euler((0.0, 0.0, 0.0))
            self.brow_r.rotation_euler = Euler((0.0, 0.0, 0.0))
            bz = 0.255
        self.brow_l.location.z = bz
        self.brow_r.location.z = bz
        for bo in (self.brow_l, self.brow_r):
            bo.keyframe_insert(data_path="rotation_euler", frame=frame)
            bo.keyframe_insert(data_path="location", frame=frame)

        # 7. Mouth open synced to prosody RMS / shock
        if puff_on:
            mz = 0.14
        elif is_shock:
            mz = 1.45
        elif is_speaking:
            mz = 0.28 + max(0.0, min(1.0, mouth_open)) * 1.15
        else:
            mz = 0.22
        self.mouth.scale = (1.35, 0.42, mz)
        self.mouth.keyframe_insert(data_path="scale", frame=frame)

        # 8. Continuous physical trajectories & expressive rubber-hose arms!
        rx = self.x_pos
        ry = 0.0
        rz = base_z
        sx = sy = sz = self.height_scale
        rot_x = rot_y = rot_z = 0.0
        sil_dx = (1.0 - min(1.0, local_f / 18.0)) * (-0.36 * self.facing_sign) if silhouette else 0.0

        if action == "sleep_in_bed":
            # Lying cleanly ON TOP of the mattress (head on pillow, full body inside 9:16 frame!)
            rx = 0.08 + sil_dx * 0.25
            ry = 0.22
            rz = 0.68
            rot_y = math.radians(-82.0 * self.facing_sign)
            reach = 0.35 + 0.35 * max(0.0, math.sin(u * math.pi * 2.5))
            pts = [(0.16, -0.02, 0.88), (0.34, -0.18, 0.96), (0.28 + reach, -0.22, 0.72)]
            update_curve_points(self.arm_r, pts, frame)
            self.hand_r.location = pts[-1]
        elif action == "spring_out_of_bed":
            # Explosive squash-and-stretch upward launch (0.72 -> 1.32 -> 1.0)!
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
            pts = [(0.17, -0.02, 0.92), (0.34, -0.12, 1.18), (0.42, -0.18, 1.38)]
            update_curve_points(self.arm_r, pts, frame)
            self.hand_r.location = pts[-1]
        elif action == "slam_prop":
            # Wind-up anticipation -> fast downward slam toward nightstand/table!
            if u < 0.25:
                rot_y = math.radians(-14.0 * self.facing_sign)
                pts = [(0.16, -0.04, 0.92), (0.04, -0.10, 1.24), (-0.08, -0.14, 1.48)]
            else:
                rot_y = math.radians(16.0 * self.facing_sign)
                pts = [(0.16, -0.04, 0.90), (0.42, -0.26, 0.88), (0.62, -0.24, 0.68)]
            update_curve_points(self.arm_r, pts, frame)
            self.hand_r.location = pts[-1]
        elif action == "stumble_recoil":
            # Knockback sliding feet backward with lean
            rx = self.x_pos + (-0.34 * self.facing_sign * math.sin(min(1.0, u * 1.4) * math.pi * 0.5))
            rot_y = math.radians(-18.0 * self.facing_sign)
            pts = [(0.16, -0.02, 0.90), (0.38, -0.18, 1.02), (0.44, -0.24, 0.92)]
            update_curve_points(self.arm_r, pts, frame)
            self.hand_r.location = pts[-1]
        elif action == "sneak_grab_across" or extreme_pose == "puffy_cheek_snatch":
            reach_x = -self.x_pos - 0.35 if self.facing_sign < 0 else 0.35 - self.x_pos
            rot_y = math.radians(8.0 * self.facing_sign)
            pts = [(self.facing_sign * 0.16, -0.02, 0.88), (reach_x * 0.55, -0.36, 0.84), (reach_x, -0.30, 0.74)]
            update_curve_points(self.arm_r, pts, frame)
            self.hand_r.location = pts[-1]
        elif action == "stuff_cheeks_smug":
            rot_y = math.radians(-4.0 * self.facing_sign)
            pts = [(0.16, -0.04, 0.88), (0.28, -0.26, 0.96), (0.14, -0.32, 1.14)]
            update_curve_points(self.arm_r, pts, frame)
            self.hand_r.location = pts[-1]
        elif action == "look_down_shock":
            rot_x = math.radians(-6.0)
            pts = [(0.16, -0.02, 0.88), (0.28, -0.18, 0.78), (0.22, -0.28, 0.68)]
            update_curve_points(self.arm_r, pts, frame)
            self.hand_r.location = pts[-1]
        elif action == "point_roast":
            rot_y = math.radians(4.0 * self.facing_sign)
            pts = [(0.17, -0.02, 0.90), (0.34, -0.22, 0.86), (0.50, -0.32, 0.78)]
            update_curve_points(self.arm_r, pts, frame)
            self.hand_r.location = pts[-1]
        else:
            rx = self.x_pos + sil_dx
            pts = [(0.17, 0.0, 0.90), (0.26, -0.10, 0.74), (0.28, -0.20, 0.62)]
            update_curve_points(self.arm_r, pts, frame)
            self.hand_r.location = pts[-1]

        self.root.location = (rx, ry, rz)
        self.root.rotation_euler = Euler((rot_x, rot_y, rot_z))
        self.root.scale = (sx, sy, sz)
        self.root.keyframe_insert(data_path="location", frame=frame)
        self.root.keyframe_insert(data_path="rotation_euler", frame=frame)
        self.root.keyframe_insert(data_path="scale", frame=frame)
        self.hand_r.keyframe_insert(data_path="location", frame=frame)

    def finalize_stepped_12fps(self) -> None:
        for obj in (self.root, self.head_pivot, self.eye_l, self.eye_r, self.pupil_l, self.pupil_r, self.brow_l, self.brow_r, self.mouth, self.hand_r):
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
) -> dict[str, Any]:
    needed = set(p.lower() for p in (needed_props or set()))
    pal = PALETTES.get(palette_key, PALETTES["interior_olive"])
    mat_wall = make_mat("Env_Wall", pal["wall"])
    mat_floor = make_mat("Env_Floor", pal["floor"])
    mat_trim = make_mat("Env_Trim", pal["trim"])
    mat_win = make_mat("Env_Window", pal["window"])
    mat_frame = make_mat("Env_Frame", "#7D5B3E")
    mat_canvas = make_mat("Env_Canvas", "#ECE7CF")
    mat_sil = make_mat("Env_Sil", "#161816")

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
        "alarm_text_700": None,
        "alarm_text_852": None,
        "alarm_body": None,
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
        # Angled morning window with mullions on back wall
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

        # Bedside nightstand positioned cleanly to the right of Maya so zero clipping!
        add_box("Nightstand", (0.62, 0.52, 0.62), (1.02, 0.40, 0.31), mat_wood, stage_col)
        add_box("Nightstand_Drawer", (0.50, 0.05, 0.22), (1.02, 0.12, 0.40), make_mat("Drawer_Dark", "#543827"), stage_col)
        add_uv_sphere("Nightstand_Knob", 0.032, (1.02, 0.08, 0.40), (1.0, 0.8, 1.0), make_mat("Knob_Brass", "#C9A84C"), stage_col)

        alarm_body = add_box("Alarm_Clock_Body", (0.38, 0.18, 0.22), (0.94, 0.28, 0.73), make_mat("Alarm_Red", "#8E4B4B"), stage_col)
        add_box("Alarm_Clock_Face", (0.32, 0.02, 0.15), (0.94, 0.185, 0.73), make_mat("Alarm_Face", "#1A1C19"), stage_col)
        add_uv_sphere("Alarm_Bell_L", 0.058, (0.80, 0.28, 0.87), (1.0, 0.7, 0.8), make_mat("Knob_Brass", "#C9A84C"), stage_col)
        add_uv_sphere("Alarm_Bell_R", 0.058, (1.08, 0.28, 0.87), (1.0, 0.7, 0.8), make_mat("Knob_Brass", "#C9A84C"), stage_col)
        env_objs["alarm_body"] = alarm_body

        # Two crisp 3D LED clock text meshes toggled cleanly between 7:00 and 8:52!
        for key, label, col_hx in (("alarm_text_700", "7:00", "#A9D69A"), ("alarm_text_852", "8:52", "#E06055")):
            tc = bpy.data.curves.new(name=f"AlarmText_{key}", type="FONT")
            tc.body = label
            tc.size = 0.105
            tc.align_x = "CENTER"
            tc.align_y = "CENTER"
            to = bpy.data.objects.new(f"AlarmTextObj_{key}", tc)
            to.location = (0.94, 0.168, 0.73)
            to.rotation_euler = Euler((math.radians(90), 0.0, 0.0))
            to.data.materials.append(make_mat(f"AlarmLED_{key}", col_hx))
            env_col.objects.link(to)
            env_objs[key] = to

        if "phone" in needed or True:
            add_box("Bedside_Phone", (0.11, 0.20, 0.025), (1.22, 0.36, 0.635), make_mat("Phone_Body", "#2A2A26"), stage_col)
    elif room == "living_room_couch":
        mat_couch = make_mat("Couch_Fabric", "#7B6A58")
        add_box("Couch_Base", (2.25, 0.85, 0.42), (0.0, 0.35, 0.21), mat_couch, stage_col)
        add_box("Couch_Back", (2.25, 0.24, 0.56), (0.0, 0.66, 0.66), mat_couch, stage_col)
        add_box("Coffee_Table", (1.35, 0.62, 0.08), (0.0, -0.58, 0.34), make_mat("Table_Top", pal["table_top"]), stage_col)
        add_box("Wall_TV", (1.45, 0.06, 0.84), (1.05, 1.42, 1.98), make_mat("TV_Bezel", "#2D3236"), stage_col)
    elif room == "office_cubicle":
        add_box("Cubicle_Desk", (2.35, 0.82, 0.08), (0.0, -0.32, 0.68), make_mat("Table_Top", pal["table_top"]), stage_col)
        add_box("Office_Monitor", (0.68, 0.08, 0.44), (0.0, -0.05, 1.02), make_mat("Monitor_Mat", "#363A3D"), stage_col)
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

    # Dark foreground silhouette framing heads at bottom corners
    env_objs["fg_sil_l"] = add_uv_sphere("FG_Sil_L", 0.34, (-0.82, -2.15, 0.15), (0.95, 0.8, 1.35), mat_sil, env_col)
    env_objs["fg_sil_r"] = add_uv_sphere("FG_Sil_R", 0.34, (0.98, -2.20, 0.12), (0.95, 0.8, 1.35), mat_sil, env_col)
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
    needed_props: set[str] = set()
    for tb in timeline_beats:
        for pn in (tb.get("exact_props") or []):
            needed_props.add(str(pn).lower())
        if tb.get("prop"):
            needed_props.add(str(tb.get("prop")).lower())
    env = build_room_and_props(first_room, first_pal, args.watermark, stage_col, env_col, needed_props=needed_props)

    # Create cast characters (left & right anchored consistently!)
    left_id = "sam_sarcastic"
    right_id = "maya_spouse"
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
    char_l = RicoCharacter3D(
        "Sam", -0.62, 1.0,
        str((l_meta.get("colors") or {}).get("primary") or "#8E6B6B"),
        list(l_meta.get("accessories") or ["backward_cap"]),
        float(l_meta.get("height_scale") or 1.0),
        stage_col,
    )
    char_r = RicoCharacter3D(
        "Maya", 0.50, -1.0,
        str((r_meta.get("colors") or {}).get("primary") or "#58636D"),
        list(r_meta.get("accessories") or ["glasses", "ponytail_bow"]),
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
    # Keyframe beats + 12fps stepped acting + mouth lip-sync + multi-vantage 3D cameras
    for b in timeline_beats:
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

        # Toggle bedroom alarm LED display between 7:00 and 8:52
        if env.get("alarm_text_700") and env.get("alarm_text_852"):
            alarm_t = str(b.get("alarm_time") or "7:00")
            is_late = alarm_t.startswith("8") or alarm_t.startswith("9")
            env["alarm_text_700"].scale = (0.0001, 0.0001, 0.0001) if is_late else (1.0, 1.0, 1.0)
            env["alarm_text_852"].scale = (1.0, 1.0, 1.0) if is_late else (0.0001, 0.0001, 0.0001)
            env["alarm_text_700"].keyframe_insert(data_path="scale", frame=f0)
            env["alarm_text_852"].keyframe_insert(data_path="scale", frame=f0)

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

        # True 3D Multi-Vantage Camera Rig (switches actual room perspective & visible walls!)
        cam_data.dof.use_dof = False
        if vantage == "vantage_side_action":
            cam_obj.location = (-2.05, -3.55, 1.24)
            cam_data.lens = 30.0
            aim_camera(cam_obj, (0.28, 0.16, 0.90))
        elif vantage == "vantage_low_prop_worms_eye":
            # Ultra-wide 16mm right behind foreground hero prop looking steeply UP (both faces & 8:52 visible!)
            if env.get("alarm_body"):
                cam_obj.location = (0.48, -2.55, 0.52)
                cam_data.lens = 18.0
                aim_camera(cam_obj, (0.05, 0.12, 1.06))
            else:
                cam_obj.location = (other_char.x_pos * 0.65, -2.15, 0.24)
                cam_data.lens = 16.0
                aim_camera(cam_obj, (target_char.x_pos * 0.45, 0.0, 1.25))
        elif vantage == "vantage_ots_doorway":
            # Over-the-shoulder aimed toward opposite doorway wall!
            cam_obj.location = (-1.45 if speaker == "right" else 1.45, -3.15, 1.26)
            cam_data.lens = 42.0
            aim_camera(cam_obj, (target_char.x_pos + 0.22, 0.50, 1.15))
        elif vantage == "vantage_closeup_reaction":
            # Dead-center 82mm telephoto portrait hold!
            cam_obj.location = (target_char.x_pos, -3.45, 1.30)
            cam_data.lens = 82.0
            aim_camera(cam_obj, (target_char.x_pos, -0.38, 1.28))
        elif cam_mode == "rack_focus_prop_to_face":
            if env.get("alarm_body"):
                cam_obj.location = (-0.05, -6.05, 1.44)
                cam_data.lens = 24.0
                aim_camera(cam_obj, (-0.05, 0.18, 0.96))
                cam_data.dof.use_dof = True
                cam_data.dof.aperture_fstop = 2.0
                cam_data.dof.focus_distance = 5.6
                cam_data.dof.keyframe_insert(data_path="focus_distance", frame=f0)
                cam_data.dof.focus_distance = 6.2
                cam_data.dof.keyframe_insert(data_path="focus_distance", frame=min(f1, f0 + 8))
            else:
                cam_obj.location = (0.28, -3.75, 1.24)
                cam_data.lens = 40.0
                aim_camera(cam_obj, (0.0, 0.0, 1.06))
                cam_data.dof.use_dof = True
                cam_data.dof.aperture_fstop = 1.2
                cam_data.dof.focus_distance = 1.25
                cam_data.dof.keyframe_insert(data_path="focus_distance", frame=f0)
                cam_data.dof.focus_distance = 3.85
                cam_data.dof.keyframe_insert(data_path="focus_distance", frame=min(f1, f0 + 8))
        else:
            # vantage_wide_establishing: full bed + BOTH characters + nightstand + full 7:00 clock fit cleanly in 9:16!
            cam_obj.location = (-0.05, -6.35, 1.48)
            cam_data.lens = 24.0
            aim_camera(cam_obj, (-0.05, 0.18, 0.96))

        cam_obj.keyframe_insert(data_path="location", frame=f0)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=f0)
        cam_data.keyframe_insert(data_path="lens", frame=f0)
        cam_data.dof.keyframe_insert(data_path="use_dof", frame=f0)

        # Stepped 12fps acting + exact 3-frame blink at 55% of staring_cu_hold
        blink_f = f0 + int((f1 - f0) * 0.55)
        for ff in range(f0, f1 + 1, 2):
            p_idx = min(max(0, len(prosody_frames) - 1), ff - 1)
            rms = float(prosody_frames[p_idx].get("rms", 0.3)) if prosody_frames else 0.35
            is_blink_now = (cam_mode == "staring_cu_hold" and blink_f <= ff < blink_f + 4)
            char_l.keyframe_state(
                ff,
                expr=expr_l,
                action=(act if speaker == "left" else ("look_down_shock" if expr_l == "wide_eyed_shock" else "idle")),
                morph=morph_l,
                view_angle=view_l,
                extreme_pose=(ex_pose if speaker == "left" else "none"),
                is_speaking=(speaking_text and speaker == "left"),
                mouth_open=rms,
                silhouette=sil_l,
                blink=(is_blink_now and speaker == "left"),
                beat_f0=f0,
                beat_f1=f1,
            )
            char_r.keyframe_state(
                ff,
                expr=expr_r,
                action=(act if speaker == "right" else ("look_down_shock" if expr_r == "wide_eyed_shock" else "idle")),
                morph=morph_r,
                view_angle=view_r,
                extreme_pose=(ex_pose if speaker == "right" else "none"),
                is_speaking=(speaking_text and speaker == "right"),
                mouth_open=rms,
                silhouette=sil_r,
                blink=(is_blink_now and speaker == "right"),
                beat_f0=f0,
                beat_f1=f1,
            )

    # Hard cuts between camera angles (CONSTANT interpolation)
    set_keyframe_interp_constant(cam_obj)
    set_keyframe_interp_constant(cam_data)
    char_l.finalize_stepped_12fps()
    char_r.finalize_stepped_12fps()
    for fbar in env["fries_bars"]:
        set_keyframe_interp_constant(fbar)
    for k_obj in ("alarm_text_700", "alarm_text_852", "pillow", "duvet"):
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
            lines.append(f"file '{p.resolve()}'")
            lines.append(f"duration {frame_dur:.6f}")
        lines.append(f"file '{pngs[-1].resolve()}'")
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
