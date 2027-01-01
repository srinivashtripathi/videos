#!/usr/bin/env python3
"""
Millbrook 3D Miniature Diorama World Builder for Blender 4.x CPU (Workbench + PIL Textures).

Constructs textured storybook town districts (market_square, foundry_workshop,
town_hall_courtyard, harbor_lighthouse, stone_bridge_river, hillside_orchard_mill,
granary_rail_depot) with half-timbered cottages, terracotta tile roofs, cobblestone
streets, market stalls, hero story props (wool-wrapped ice block, melting rival puddle,
copper spoons, oak barrels, bridge/lighthouse/windmill landmarks), stylized trees,
custom hand-lettered ironic signboard, and expressive articulated storybook characters.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import bpy
import bmesh
from mathutils import Euler, Vector

SKY_PALETTES: dict[str, dict[str, str]] = {
    "midday_sun": {"sky_top": "#4A8CC4", "sky_bot": "#C9E0EE", "hill": "#6F8E57", "tint": "#FFF6E3"},
    "golden_afternoon": {"sky_top": "#486E9E", "sky_bot": "#F0BE7E", "hill": "#6E7F47", "tint": "#FFE3B5"},
    "crisp_morning": {"sky_top": "#5A8BB5", "sky_bot": "#DCE6EC", "hill": "#698758", "tint": "#F5F2E8"},
    "amber_evening": {"sky_top": "#2D3D63", "sky_bot": "#D98657", "hill": "#4D5F3D", "tint": "#F4BC86"},
    "storm_dusk": {"sky_top": "#2B3442", "sky_bot": "#5C6B7C", "hill": "#3E4B3A", "tint": "#C4D0DC"},
}


def _hex_rgba(hex_str: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    h = str(hex_str or "#CCCCCC").strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    return (r, g, b, alpha)


def make_solid_mat(name: str, hex_col: str) -> bpy.types.Material:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    rgba = _hex_rgba(hex_col)
    mat.diffuse_color = rgba
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
    return mat


def make_textured_mat(name: str, tex_path: str | Path, fallback_hex: str = "#D4C6A8") -> bpy.types.Material:
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = _hex_rgba(fallback_hex)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tp = Path(tex_path)
    if tp.is_file():
        tex_node = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.get(tp.name) or bpy.data.images.load(str(tp))
        tex_node.image = img
        nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
        # Active texture node drives Blender Workbench TEXTURE color mode!
        nt.nodes.active = tex_node
    mat.diffuse_color = _hex_rgba(fallback_hex)
    return mat


def _apply_box_uvs(mesh: bpy.types.Mesh, scale: float = 0.5) -> None:
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                loop[uv_layer].uv = (co.x * scale, co.y * scale)
            elif ax >= ay:
                loop[uv_layer].uv = (co.y * scale, co.z * scale)
            else:
                loop[uv_layer].uv = (co.x * scale, co.z * scale)
    bm.to_mesh(mesh)
    bm.free()


def add_box(
    name: str,
    size: tuple[float, float, float],
    loc: tuple[float, float, float],
    mat: bpy.types.Material,
    col: bpy.types.Collection,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    uv_scale: float = 0.45,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    bm.to_mesh(mesh)
    bm.free()
    _apply_box_uvs(mesh, scale=uv_scale)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot)
    obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj


def add_uv_plane_sign(
    name: str,
    width: float,
    height: float,
    loc: tuple[float, float, float],
    mat: bpy.types.Material,
    col: bpy.types.Collection,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    """Flat vertical signboard facing -Y with exact 0..1 UVs so text renders razor sharp."""
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    hw, hh = width * 0.5, height * 0.5
    verts = [(-hw, 0.0, -hh), (hw, 0.0, -hh), (hw, 0.0, hh), (-hw, 0.0, hh)]
    faces = [(0, 1, 2, 3)]
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.verify()
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for face in bm.faces:
        for i, loop in enumerate(face.loops):
            loop[uv_layer].uv = uvs[i]
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot)
    obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj


def add_cylinder(
    name: str,
    radius: float,
    depth: float,
    loc: tuple[float, float, float],
    mat: bpy.types.Material,
    col: bpy.types.Collection,
    verts: int = 16,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts, radius1=radius, radius2=radius, depth=depth)
    bm.to_mesh(mesh)
    bm.free()
    _apply_box_uvs(mesh, scale=0.6)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(rot)
    obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj


def add_sphere(
    name: str,
    radius: float,
    loc: tuple[float, float, float],
    scale: tuple[float, float, float],
    mat: bpy.types.Material,
    col: bpy.types.Collection,
    segs: int = 16,
    rings: int = 12,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius)
    for v in bm.verts:
        v.co.x *= scale[0]
        v.co.y *= scale[1]
        v.co.z *= scale[2]
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    _apply_box_uvs(mesh, scale=0.6)
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    obj.data.materials.append(mat)
    col.objects.link(obj)
    return obj


def _build_cottage(
    name: str,
    x: float,
    y: float,
    w: float,
    d: float,
    h: float,
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
    awning_key: str = "awning_red",
    rot_z: float = 0.0,
) -> None:
    parent = bpy.data.objects.new(name, None)
    parent.location = (x, y, 0.0)
    parent.rotation_euler = (0.0, 0.0, rot_z)
    col.objects.link(parent)

    def _p(o: bpy.types.Object) -> bpy.types.Object:
        o.parent = parent
        return o

    # Stone foundation plinth + plaster body + timber corner beams
    _p(add_box(f"{name}_Base", (w + 0.16, d + 0.16, 0.36), (0.0, 0.0, 0.18), mats["cobble"], col, uv_scale=0.55))
    _p(add_box(f"{name}_Body", (w, d, h), (0.0, 0.0, 0.36 + h * 0.5), mats["plaster"], col, uv_scale=0.32))
    # Cross timber framing
    for sx in (-w * 0.5, w * 0.5):
        _p(add_box(f"{name}_BeamV_{sx:.1f}", (0.14, d + 0.08, h), (sx, 0.0, 0.36 + h * 0.5), mats["timber"], col))
    _p(add_box(f"{name}_BeamH_Mid", (w + 0.12, d + 0.10, 0.14), (0.0, 0.0, 0.36 + h * 0.52), mats["timber"], col))

    # Pitched terracotta roof (two sloped slabs + gable ridge)
    roof_h = 1.45
    slope_len = math.hypot(d * 0.58, roof_h)
    ang = math.atan2(roof_h, d * 0.58)
    _p(add_box(f"{name}_RoofF", (w + 0.52, slope_len, 0.16), (0.0, -d * 0.28, 0.36 + h + roof_h * 0.45), mats["roof"], col, rot=(ang, 0.0, 0.0), uv_scale=0.45))
    _p(add_box(f"{name}_RoofB", (w + 0.52, slope_len, 0.16), (0.0, d * 0.28, 0.36 + h + roof_h * 0.45), mats["roof"], col, rot=(-ang, 0.0, 0.0), uv_scale=0.45))
    _p(add_box(f"{name}_Ridge", (w + 0.58, 0.22, 0.20), (0.0, 0.0, 0.36 + h + roof_h - 0.06), mats["timber"], col))

    # Door + glowing warm windows + shutters + striped awning
    _p(add_box(f"{name}_Door", (0.76, 0.08, 1.38), (0.0, -d * 0.5 - 0.03, 0.85), mats["timber"], col))
    for wx in (-w * 0.28, w * 0.28):
        _p(add_box(f"{name}_Win_{wx:.1f}", (0.64, 0.08, 0.72), (wx, -d * 0.5 - 0.03, 0.36 + h * 0.74), mats["window"], col))
        _p(add_box(f"{name}_WinF_{wx:.1f}", (0.74, 0.05, 0.08), (wx, -d * 0.5 - 0.05, 0.36 + h * 0.74 - 0.38), mats["timber"], col))
        _p(add_box(f"{name}_ShutL_{wx:.1f}", (0.14, 0.06, 0.74), (wx - 0.36, -d * 0.5 - 0.04, 0.36 + h * 0.74), mats["shutter"], col))
        _p(add_box(f"{name}_ShutR_{wx:.1f}", (0.14, 0.06, 0.74), (wx + 0.36, -d * 0.5 - 0.04, 0.36 + h * 0.74), mats["shutter"], col))

    _p(add_box(f"{name}_Awning", (w * 0.78, 0.92, 0.08), (0.0, -d * 0.5 - 0.42, 0.36 + h * 0.48), mats[awning_key], col, rot=(math.radians(18), 0.0, 0.0), uv_scale=0.6))


def _build_tree(name: str, x: float, y: float, scale: float, mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> None:
    add_cylinder(f"{name}_Trunk", 0.16 * scale, 1.35 * scale, (x, y, 0.675 * scale), mats["timber"], col, verts=10)
    add_sphere(f"{name}_CanopyA", 0.72 * scale, (x, y, 1.72 * scale), (1.15, 0.95, 0.88), mats["foliage_a"], col, segs=12, rings=10)
    add_sphere(f"{name}_CanopyB", 0.55 * scale, (x + 0.42 * scale, y - 0.12 * scale, 1.52 * scale), (1.0, 0.92, 0.85), mats["foliage_b"], col, segs=10, rings=8)
    add_sphere(f"{name}_CanopyC", 0.52 * scale, (x - 0.40 * scale, y + 0.16 * scale, 1.58 * scale), (1.0, 0.92, 0.88), mats["foliage_b"], col, segs=10, rings=8)


def _build_stall(
    name: str,
    x: float,
    y: float,
    awning_mat: bpy.types.Material,
    mats: dict[str, bpy.types.Material],
    col: bpy.types.Collection,
) -> list[bpy.types.Object]:
    objs = []
    # 4 corner posts + plank counter + striped roof awning
    for px in (-0.95, 0.95):
        for py in (-0.52, 0.52):
            objs.append(add_box(f"{name}_Post_{px}_{py}", (0.10, 0.10, 2.05), (x + px, y + py, 1.025), mats["timber"], col))
    objs.append(add_box(f"{name}_Counter", (2.05, 1.08, 0.78), (x, y, 0.39), mats["timber"], col, uv_scale=0.55))
    objs.append(add_box(f"{name}_Roof", (2.30, 1.52, 0.08), (x, y, 2.12), awning_mat, col, rot=(math.radians(12), 0.0, 0.0), uv_scale=0.55))
    return objs


def build_story_character(
    name: str,
    x: float,
    y: float,
    coat_hex: str,
    trim_hex: str,
    facing_sign: float,
    col: bpy.types.Collection,
    height_scale: float = 1.0,
) -> dict[str, Any]:
    """Build an expressive miniature diorama townsfolk character with articulated head, arms, eyes, and mouth."""
    mat_coat = make_solid_mat(f"{name}_coat", coat_hex)
    mat_trim = make_solid_mat(f"{name}_trim", trim_hex)
    mat_skin = make_solid_mat(f"{name}_skin", "#F0DAC1")
    mat_hair = make_solid_mat(f"{name}_hair", "#4A3628" if facing_sign > 0 else "#3A312C")
    mat_ink = make_solid_mat(f"{name}_ink", "#1E1B18")
    mat_eye = make_solid_mat(f"{name}_eye", "#FAF8F2")
    mat_mouth = make_solid_mat(f"{name}_mouth", "#4C1D1A")
    mat_boot = make_solid_mat(f"{name}_boot", "#33261E")

    root = bpy.data.objects.new(f"{name}_Root", None)
    root.location = (x, y, 0.0)
    root.scale = (height_scale, height_scale, height_scale)
    col.objects.link(root)

    def _p(o: bpy.types.Object, parent: bpy.types.Object = root) -> bpy.types.Object:
        o.parent = parent
        return o

    # Boots + legs + rounded storybook coat torso + collar scarf/trim
    _p(add_sphere(f"{name}_BootL", 0.11, (-0.11, -0.04, 0.06), (0.85, 1.35, 0.58), mat_boot, col))
    _p(add_sphere(f"{name}_BootR", 0.11, (0.11, -0.04, 0.06), (0.85, 1.35, 0.58), mat_boot, col))
    _p(add_cylinder(f"{name}_LegL", 0.055, 0.42, (-0.11, 0.0, 0.28), mat_ink, col, verts=10))
    _p(add_cylinder(f"{name}_LegR", 0.055, 0.42, (0.11, 0.0, 0.28), mat_ink, col, verts=10))
    _p(add_sphere(f"{name}_Torso", 0.24, (0.0, 0.0, 0.72), (0.98, 0.76, 1.38), mat_coat, col))
    _p(add_sphere(f"{name}_Scarf", 0.20, (0.0, -0.02, 0.98), (1.06, 0.88, 0.36), mat_trim, col))

    # Pivoting arms with mitten hands
    arm_l_piv = bpy.data.objects.new(f"{name}_ArmLPiv", None)
    arm_l_piv.location = (-0.23, 0.0, 0.92)
    _p(arm_l_piv)
    _p(add_cylinder(f"{name}_ArmL", 0.052, 0.42, (-0.06, -0.04, -0.18), mat_coat, col, verts=10, rot=(0.0, math.radians(14), 0.0)), arm_l_piv)
    _p(add_sphere(f"{name}_HandL", 0.072, (-0.11, -0.06, -0.39), (1.0, 0.9, 1.0), mat_skin, col), arm_l_piv)

    arm_r_piv = bpy.data.objects.new(f"{name}_ArmRPiv", None)
    arm_r_piv.location = (0.23, 0.0, 0.92)
    _p(arm_r_piv)
    _p(add_cylinder(f"{name}_ArmR", 0.052, 0.42, (0.06, -0.04, -0.18), mat_coat, col, verts=10, rot=(0.0, math.radians(-14), 0.0)), arm_r_piv)
    _p(add_sphere(f"{name}_HandR", 0.072, (0.11, -0.06, -0.39), (1.0, 0.9, 1.0), mat_skin, col), arm_r_piv)

    # Head pivot + warm sculpted storybook face
    head_piv = bpy.data.objects.new(f"{name}_HeadPiv", None)
    head_piv.location = (0.0, 0.0, 1.18)
    _p(head_piv)
    _p(add_sphere(f"{name}_Head", 0.25, (0.0, 0.0, 0.08), (1.0, 0.94, 1.04), mat_skin, col), head_piv)
    _p(add_sphere(f"{name}_Hair", 0.26, (0.0, 0.05, 0.18), (1.04, 1.0, 0.64), mat_hair, col), head_piv)
    eye_l = _p(add_sphere(f"{name}_EyeL", 0.068, (-0.085, -0.21, 0.10), (1.0, 0.5, 1.12), mat_eye, col), head_piv)
    eye_r = _p(add_sphere(f"{name}_EyeR", 0.068, (0.085, -0.21, 0.10), (1.0, 0.5, 1.12), mat_eye, col), head_piv)
    pupil_l = _p(add_sphere(f"{name}_PupilL", 0.024, (-0.085, -0.245, 0.10), (1.0, 0.6, 1.0), mat_ink, col), head_piv)
    pupil_r = _p(add_sphere(f"{name}_PupilR", 0.024, (0.085, -0.245, 0.10), (1.0, 0.6, 1.0), mat_ink, col), head_piv)
    brow_l = _p(add_box(f"{name}_BrowL", (0.12, 0.028, 0.028), (-0.085, -0.23, 0.21), mat_ink, col), head_piv)
    brow_r = _p(add_box(f"{name}_BrowR", (0.12, 0.028, 0.028), (0.085, -0.23, 0.21), mat_ink, col), head_piv)
    mouth = _p(add_sphere(f"{name}_Mouth", 0.058, (0.0, -0.228, -0.05), (0.95, 0.4, 0.35), mat_mouth, col), head_piv)

    return {
        "root": root,
        "head": head_piv,
        "arm_l": arm_l_piv,
        "arm_r": arm_r_piv,
        "eye_l": eye_l,
        "eye_r": eye_r,
        "pupil_l": pupil_l,
        "pupil_r": pupil_r,
        "brow_l": brow_l,
        "brow_r": brow_r,
        "mouth": mouth,
    }


def build_millbrook_world(
    *,
    district: str,
    time_of_day: str,
    tex_paths: dict[str, str],
    sign_tex_path: str | Path,
    topic_id: str,
    col: bpy.types.Collection,
) -> dict[str, Any]:
    """Assemble the complete textured 3D Millbrook miniature diorama world."""
    sky = SKY_PALETTES.get(time_of_day) or SKY_PALETTES["midday_sun"]

    mats = {
        "cobble": make_textured_mat("MB_Cobble", tex_paths.get("cobblestone", ""), "#A49B8A"),
        "plaster": make_textured_mat("MB_Plaster", tex_paths.get("plaster_wall", ""), "#E2D2B0"),
        "roof": make_textured_mat("MB_Roof", tex_paths.get("terracotta_roof", ""), "#B5553A"),
        "timber": make_textured_mat("MB_Timber", tex_paths.get("timber_beam", ""), "#6B452A"),
        "wool": make_textured_mat("MB_Wool", tex_paths.get("wool_burlap", ""), "#C7B28E"),
        "ice": make_textured_mat("MB_Ice", tex_paths.get("ice_crystal", ""), "#B2DCEB"),
        "grass": make_textured_mat("MB_Grass", tex_paths.get("grass_meadow", ""), "#6D8A4D"),
        "awning_red": make_textured_mat("MB_AwningRed", tex_paths.get("awning_red", ""), "#A64035"),
        "awning_blue": make_textured_mat("MB_AwningBlue", tex_paths.get("awning_blue", ""), "#3D6278"),
        "window": make_solid_mat("MB_Window", "#F4D078"),
        "shutter": make_solid_mat("MB_Shutter", "#3D5B58"),
        "foliage_a": make_solid_mat("MB_FoliageA", "#5C7C46"),
        "foliage_b": make_solid_mat("MB_FoliageB", "#739453"),
        "water": make_solid_mat("MB_Water", "#4C8CAE"),
        "hill": make_solid_mat("MB_Hill", sky["hill"]),
        "sky_top": make_solid_mat("MB_SkyTop", sky["sky_top"]),
        "sky_bot": make_solid_mat("MB_SkyBot", sky["sky_bot"]),
        "sign": make_textured_mat("MB_Sign", sign_tex_path, "#E6D6AE"),
        "metal": make_solid_mat("MB_Metal", "#3F464C"),
    }

    # Textured cobblestone town square + grassy outskirts + distant rolling hills + sky backdrop
    add_box("Ground_Plaza", (14.0, 12.0, 0.24), (0.0, 1.5, -0.12), mats["cobble"], col, uv_scale=0.38)
    add_box("Ground_Meadow", (38.0, 32.0, 0.16), (0.0, 5.0, -0.22), mats["grass"], col, uv_scale=0.25)
    add_sphere("Hill_L", 9.0, (-9.5, 16.5, -1.2), (1.3, 0.7, 0.55), mats["hill"], col, segs=18, rings=10)
    add_sphere("Hill_R", 10.5, (9.8, 17.5, -1.0), (1.35, 0.7, 0.62), mats["hill"], col, segs=18, rings=10)
    add_box("Sky_Backdrop_Low", (48.0, 0.4, 9.0), (0.0, 21.0, 3.8), mats["sky_bot"], col)
    add_box("Sky_Backdrop_High", (48.0, 0.4, 11.0), (0.0, 21.2, 13.0), mats["sky_top"], col)

    # Half-timbered Millbrook cottages framing the square
    _build_cottage("Cottage_Left", -4.2, 6.2, 3.8, 3.0, 3.2, mats, col, awning_key="awning_red", rot_z=math.radians(14))
    _build_cottage("Cottage_Center", 0.2, 8.2, 4.4, 3.2, 3.8, mats, col, awning_key="awning_blue", rot_z=0.0)
    _build_cottage("Cottage_Right", 4.5, 6.0, 3.6, 3.0, 3.0, mats, col, awning_key="awning_red", rot_z=math.radians(-16))

    # Stylized trees & iron town lanterns
    _build_tree("Tree_L", -5.2, 2.2, 1.05, mats, col)
    _build_tree("Tree_R", 5.4, 2.6, 0.96, mats, col)
    _build_tree("Tree_Back", -2.2, 9.6, 1.15, mats, col)
    for lx in (-2.9, 2.9):
        add_cylinder(f"Lamp_Post_{lx}", 0.06, 2.8, (lx, 1.8, 1.4), mats["metal"], col, verts=8)
        add_sphere(f"Lamp_Glow_{lx}", 0.16, (lx, 1.8, 2.88), (1.0, 1.0, 1.1), mats["window"], col, segs=10, rings=8)

    # District landmark accent
    if district == "harbor_lighthouse":
        add_box("Harbor_Water", (18.0, 7.0, 0.08), (0.0, 5.2, 0.02), mats["water"], col)
        add_cylinder("Lighthouse_Tower", 0.65, 6.2, (3.2, 7.2, 3.1), mats["plaster"], col, verts=14)
    elif district == "stone_bridge_river":
        add_box("River_Band", (22.0, 3.4, 0.06), (0.0, 3.6, 0.02), mats["water"], col)
        add_box("Bridge_Deck", (5.2, 4.0, 0.34), (0.0, 3.6, 0.32), mats["cobble"], col)
    elif district == "foundry_workshop":
        add_cylinder("Forge_Chimney", 0.52, 5.4, (-2.6, 6.6, 2.7), mats["roof"], col, verts=12)

    # Market stalls flanking our hero props (Mara on left, Brant on right)
    _build_stall("Stall_Mara", -1.45, 0.25, mats["awning_blue"], mats, col)
    _build_stall("Stall_Brant", 1.55, 0.25, mats["awning_red"], mats, col)

    # Hero props (tailored visibly to wool-blanket ice / thermal & general fables!)
    hero_props: dict[str, bpy.types.Object] = {}
    mara_ice = add_box("Mara_Ice_Block", (0.72, 0.62, 0.72), (-1.45, 0.15, 1.14), mats["ice"], col, uv_scale=0.9)
    wool_wrap = add_box("Mara_Wool_Blanket", (0.88, 0.78, 0.80), (-1.45, 0.15, 1.18), mats["wool"], col, uv_scale=1.1)
    brant_ice = add_box("Brant_Ice_Block", (0.72, 0.62, 0.72), (1.55, 0.15, 1.14), mats["ice"], col, uv_scale=0.9)
    brant_puddle = add_sphere("Brant_Puddle", 0.52, (1.55, 0.12, 0.80), (1.25, 0.92, 0.08), mats["water"], col, segs=16, rings=8)
    brant_puddle.hide_render = True
    hero_props["mara_ice"] = mara_ice
    hero_props["wool_wrap"] = wool_wrap
    hero_props["brant_ice"] = brant_ice
    hero_props["brant_puddle"] = brant_puddle

    # Decorative crates & barrels around stalls for miniature diorama richness
    for bx, by in ((-2.65, -0.15), (2.75, -0.10), (-0.45, 2.55), (0.85, 2.65)):
        add_cylinder(f"Barrel_{bx:.1f}", 0.26, 0.64, (bx, by, 0.32), mats["timber"], col, verts=12)

    # Custom hand-lettered ironic ending signboard (revealed in Scene 5!)
    sign_post = add_cylinder("Ironic_Sign_Post", 0.06, 2.0, (-0.15, -0.45, 1.0), mats["timber"], col, verts=8)
    sign_frame = add_box("Ironic_Sign_Frame", (1.68, 0.10, 0.68), (-0.15, -0.45, 1.88), mats["timber"], col)
    sign_face = add_uv_plane_sign("Ironic_Sign_Face", 1.56, 0.58, (-0.15, -0.51, 1.88), mats["sign"], col)
    for so in (sign_post, sign_frame, sign_face):
        so.hide_render = True
    hero_props["sign_post"] = sign_post
    hero_props["sign_frame"] = sign_frame
    hero_props["sign_face"] = sign_face

    # Protagonist & Rival miniature characters
    mara = build_story_character("Mara", -0.82, -0.68, "#3B5B6E", "#E6D6AE", 1.0, col, height_scale=1.0)
    brant = build_story_character("Brant", 0.88, -0.68, "#8A3C35", "#D4B15B", -1.0, col, height_scale=1.04)

    return {
        "sky": sky,
        "hero_props": hero_props,
        "mara": mara,
        "brant": brant,
        "topic_id": topic_id,
    }
