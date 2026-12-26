#!/usr/bin/env python3
"""
Headless Blender 4.0 3D Animation Explainer Renderer + Unreal Engine 5 Manifest/FBX Exporter.

Invoked via:
  blender --background --python scripts/blender_explainer.py -- \
    --shot-json /path/to/shot_spec.json \
    --out-mp4 /path/to/raw/scene_1.mp4 \
    [--export-fbx /path/to/raw/scene_1.fbx]
"""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Vector


def parse_cli():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    args = {}
    i = 0
    while i < len(argv):
        if argv[i].startswith("--") and i + 1 < len(argv) and not argv[i + 1].startswith("--"):
            args[argv[i][2:]] = argv[i + 1]
            i += 2
        elif argv[i].startswith("--"):
            args[argv[i][2:]] = True
            i += 1
        else:
            i += 1
    return args


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, rgba, metallic=0.1, roughness=0.45, emit=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
            bsdf.inputs["Emission Strength"].default_value = emit
    mat.diffuse_color = (rgba[0], rgba[1], rgba[2], 1.0)
    return mat


def assign_mat(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def add_3d_label(text, location, mat, scale=0.35, rot_euler=(math.radians(78), 0, 0)):
    bpy.ops.object.text_add(location=location)
    obj = bpy.context.active_object
    obj.data.body = str(text)[:36]
    obj.data.align_x = "CENTER"
    obj.data.extrude = 0.04
    obj.data.bevel_depth = 0.008
    obj.scale = (scale, scale, scale)
    obj.rotation_euler = Euler(rot_euler, "XYZ")
    assign_mat(obj, mat)
    return obj


def add_arrow(name, start, end, mat, shaft_r=0.05):
    v0 = Vector(start)
    v1 = Vector(end)
    diff = v1 - v0
    length = max(0.2, diff.length)
    mid = (v0 + v1) * 0.5
    rot = diff.to_track_quat("Z", "Y").to_euler()

    bpy.ops.mesh.primitive_cylinder_add(radius=shaft_r, depth=length * 0.78, location=mid)
    shaft = bpy.context.active_object
    shaft.name = f"{name}_shaft"
    shaft.rotation_euler = rot
    assign_mat(shaft, mat)

    head_pos = v0 + diff.normalized() * (length * 0.88)
    bpy.ops.mesh.primitive_cone_add(radius1=shaft_r * 2.4, depth=length * 0.28, location=head_pos)
    head = bpy.context.active_object
    head.name = f"{name}_head"
    head.rotation_euler = rot
    assign_mat(head, mat)
    return shaft, head


def add_ground_grid(mat_floor, mat_line):
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -1.6))
    floor = bpy.context.active_object
    assign_mat(floor, mat_floor)
    for k in range(-6, 7, 2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(k, 0, -1.58))
        bar = bpy.context.active_object
        bar.scale = (0.015, 14.0, 0.005)
        assign_mat(bar, mat_line)


def build_helicopter_lift(n_frames, labels):
    mat_body = make_mat("HeliBody", (0.14, 0.52, 0.86), metallic=0.35, roughness=0.3)
    mat_dark = make_mat("HeliDark", (0.12, 0.14, 0.18), metallic=0.6, roughness=0.35)
    mat_glass = make_mat("HeliGlass", (0.45, 0.82, 0.96), metallic=0.1, roughness=0.1)
    mat_lift = make_mat("LiftArrow", (0.18, 0.92, 0.48), emit=0.8)
    mat_thrust = make_mat("ThrustArrow", (0.98, 0.58, 0.14), emit=0.8)
    mat_text = make_mat("LabelText", (0.96, 0.96, 0.98), emit=0.4)

    # Parent empty so entire helicopter rises smoothly
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, -0.5))
    rig = bpy.context.active_object
    rig.name = "HelicopterRig"

    # Fuselage & cabin
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0, location=(0, 0, 0))
    body = bpy.context.active_object
    body.scale = (1.6, 0.85, 0.78)
    bpy.ops.object.shade_smooth()
    assign_mat(body, mat_body)
    body.parent = rig

    # Windshield dome
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=0.72, location=(0.65, 0, 0.15))
    glass = bpy.context.active_object
    glass.scale = (1.05, 0.78, 0.65)
    bpy.ops.object.shade_smooth()
    assign_mat(glass, mat_glass)
    glass.parent = rig

    # Tail boom & fin
    bpy.ops.mesh.primitive_cylinder_add(radius=0.14, depth=2.6, location=(-1.9, 0, 0.15), rotation=(0, math.radians(90), 0))
    tail = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    assign_mat(tail, mat_body)
    tail.parent = rig

    # Landing skids
    for sy in (-0.65, 0.65):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.05, depth=2.4, location=(0.1, sy, -0.92), rotation=(0, math.radians(90), 0))
        skid = bpy.context.active_object
        bpy.ops.object.shade_smooth()
        assign_mat(skid, mat_dark)
        skid.parent = rig

    # Main Rotor Hub & 4 spinning blades
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0.92))
    rotor = bpy.context.active_object
    rotor.parent = rig
    for b in range(4):
        ang = b * math.pi * 0.5
        bpy.ops.mesh.primitive_cube_add(size=1, location=(math.cos(ang) * 1.45, math.sin(ang) * 1.45, 0.05))
        blade = bpy.context.active_object
        blade.scale = (1.45, 0.14, 0.025)
        blade.rotation_euler = (0, 0, ang)
        assign_mat(blade, mat_dark)
        blade.parent = rotor

    # Tail rotor
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(-3.1, 0.22, 0.25))
    trotor = bpy.context.active_object
    trotor.parent = rig
    for b in range(2):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
        tb = bpy.context.active_object
        tb.scale = (0.06, 0.02, 0.52)
        tb.rotation_euler = (0, b * math.pi * 0.5, 0)
        assign_mat(tb, mat_dark)
        tb.parent = trotor

    # Lift & Torque 3D Force Arrows
    s1, h1 = add_arrow("LiftForce", (0, 0, 1.05), (0, 0, 2.25), mat_lift, 0.055)
    s1.parent = rig
    h1.parent = rig
    s2, h2 = add_arrow("AntiTorque", (-3.1, 0.25, 0.25), (-3.1, 1.45, 0.25), mat_thrust, 0.045)
    s2.parent = rig
    h2.parent = rig

    # 3D Callout Labels from script
    lbl1 = labels[0] if len(labels) > 0 else "MAIN ROTOR LIFT"
    lbl2 = labels[1] if len(labels) > 1 else "ANTI-TORQUE"
    add_3d_label(lbl1, (0, 0, 2.52), mat_text, scale=0.34).parent = rig
    add_3d_label(lbl2, (-2.8, 0.4, 1.10), mat_text, scale=0.28).parent = rig

    # Keyframe animations: rotor spin + craft lift-off
    rig.location = (0, 0, -0.55)
    rig.keyframe_insert(data_path="location", frame=1)
    rig.location = (0.2, 0, 0.45)
    rig.keyframe_insert(data_path="location", frame=n_frames)

    rotor.rotation_euler = (0, 0, 0)
    rotor.keyframe_insert(data_path="rotation_euler", frame=1)
    rotor.rotation_euler = (0, 0, math.radians(360 * 14))
    rotor.keyframe_insert(data_path="rotation_euler", frame=n_frames)

    trotor.rotation_euler = (0, 0, 0)
    trotor.keyframe_insert(data_path="rotation_euler", frame=1)
    trotor.rotation_euler = (0, math.radians(360 * 18), 0)
    trotor.keyframe_insert(data_path="rotation_euler", frame=n_frames)


def build_planetary_orbit(n_frames, labels):
    mat_planet = make_mat("Planet", (0.16, 0.46, 0.84), metallic=0.1, roughness=0.55)
    mat_atmo = make_mat("AtmoRing", (0.36, 0.78, 0.98), emit=0.7)
    mat_gold = make_mat("ProbeGold", (0.92, 0.72, 0.22), metallic=0.85, roughness=0.25)
    mat_panel = make_mat("SolarPanel", (0.10, 0.24, 0.56), metallic=0.6, roughness=0.2)
    mat_text = make_mat("LabelText", (0.96, 0.96, 0.98), emit=0.5)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.55, location=(0, 0, 0))
    planet = bpy.context.active_object
    assign_mat(planet, mat_planet)
    planet.rotation_euler = (0, 0, 0)
    planet.keyframe_insert(data_path="rotation_euler", frame=1)
    planet.rotation_euler = (0, 0, math.radians(95))
    planet.keyframe_insert(data_path="rotation_euler", frame=n_frames)

    bpy.ops.mesh.primitive_torus_add(major_radius=2.55, minor_radius=0.025, location=(0, 0, 0), rotation=(math.radians(18), 0, 0))
    orbit = bpy.context.active_object
    assign_mat(orbit, mat_atmo)

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0))
    pivot = bpy.context.active_object
    pivot.rotation_euler = (math.radians(18), 0, 0)

    bpy.ops.mesh.primitive_cube_add(size=0.42, location=(2.55, 0, 0))
    bus = bpy.context.active_object
    assign_mat(bus, mat_gold)
    bus.parent = pivot

    for side in (-0.65, 0.65):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(2.55, side, 0))
        panel = bpy.context.active_object
        panel.scale = (0.28, 0.48, 0.02)
        assign_mat(panel, mat_panel)
        panel.parent = pivot

    pivot.keyframe_insert(data_path="rotation_euler", frame=1)
    pivot.rotation_euler = (math.radians(18), 0, math.radians(220))
    pivot.keyframe_insert(data_path="rotation_euler", frame=n_frames)

    add_3d_label(labels[0] if labels else "ORBITAL TRAJECTORY", (0, 0, 2.25), mat_text, scale=0.38)
    if len(labels) > 1:
        add_3d_label(labels[1], (2.55, 0, 0.65), mat_text, scale=0.28).parent = pivot


def build_mechanical_gears(n_frames, labels):
    mat_bronze = make_mat("Bronze", (0.76, 0.56, 0.26), metallic=0.82, roughness=0.3)
    mat_copper = make_mat("Patina", (0.24, 0.64, 0.54), metallic=0.5, roughness=0.45)
    mat_accent = make_mat("TorqueArrow", (0.98, 0.68, 0.18), emit=0.7)
    mat_text = make_mat("LabelText", (0.96, 0.96, 0.98), emit=0.4)

    def make_gear(cx, cy, cz, radius, teeth, mat, dir_sign):
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=(cx, cy, cz))
        g = bpy.context.active_object
        bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=0.22, location=(0, 0, 0), rotation=(math.radians(90), 0, 0))
        disc = bpy.context.active_object
        assign_mat(disc, mat)
        disc.parent = g
        for t in range(teeth):
            a = (t / teeth) * math.pi * 2.0
            bpy.ops.mesh.primitive_cube_add(size=1, location=(math.cos(a) * (radius + 0.10), 0, math.sin(a) * (radius + 0.10)))
            tooth = bpy.context.active_object
            tooth.scale = (0.14, 0.18, 0.12)
            tooth.rotation_euler = (0, -a, 0)
            assign_mat(tooth, mat)
            tooth.parent = g
        g.rotation_euler = (0, 0, 0)
        g.keyframe_insert(data_path="rotation_euler", frame=1)
        g.rotation_euler = (0, dir_sign * math.radians(360 * 2), 0)
        g.keyframe_insert(data_path="rotation_euler", frame=n_frames)
        return g

    make_gear(-1.05, 0, 0.2, 1.05, 18, mat_bronze, 1)
    make_gear(0.92, 0, 0.2, 0.72, 12, mat_copper, -1.5)
    add_arrow("DriveTorque", (-1.05, -0.6, 1.6), (0.92, -0.6, 1.6), mat_accent, 0.045)
    add_3d_label(labels[0] if labels else "GEAR RATIO", (0, -0.4, 2.1), mat_text, scale=0.38)


def build_ancient_monument(n_frames, labels):
    mat_stone = make_mat("Limestone", (0.82, 0.74, 0.56), metallic=0.05, roughness=0.75)
    mat_gold = make_mat("Capstone", (0.96, 0.78, 0.26), metallic=0.8, roughness=0.25, emit=0.2)
    mat_beam = make_mat("CutawayBeam", (0.98, 0.82, 0.36), emit=0.6)
    mat_text = make_mat("LabelText", (0.96, 0.96, 0.98), emit=0.4)

    for lvl in range(6):
        w = 3.2 - lvl * 0.48
        z = -1.2 + lvl * 0.44
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, z))
        tier = bpy.context.active_object
        tier.scale = (w, w, 0.42)
        assign_mat(tier, mat_gold if lvl == 5 else mat_stone)
        # Cutaway animation: upper block slides slightly to reveal interior
        if lvl == 2:
            tier.keyframe_insert(data_path="location", frame=1)
            tier.location = (0.85, 0, z)
            tier.keyframe_insert(data_path="location", frame=int(n_frames * 0.6))

    add_arrow("Sightline", (-2.6, 0, 1.6), (0, 0, 1.0), mat_beam, 0.04)
    add_3d_label(labels[0] if labels else "ANCIENT STRUCTURE", (0, 0, 2.2), mat_text, scale=0.38)


def build_geopolitical_globe(n_frames, labels):
    mat_ocean = make_mat("GlobeOcean", (0.12, 0.36, 0.66), metallic=0.15, roughness=0.4)
    mat_grid = make_mat("GlobeGrid", (0.42, 0.78, 0.96), emit=0.45)
    mat_pin = make_mat("GeoPin", (0.96, 0.34, 0.24), emit=0.7)
    mat_text = make_mat("LabelText", (0.96, 0.96, 0.98), emit=0.4)

    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, radius=1.55, location=(0, 0, 0.1))
    globe = bpy.context.active_object
    assign_mat(globe, mat_ocean)

    for tilt in (0, 45, -45):
        bpy.ops.mesh.primitive_torus_add(major_radius=1.62, minor_radius=0.02, location=(0, 0, 0.1), rotation=(math.radians(tilt), math.radians(20), 0))
        ring = bpy.context.active_object
        assign_mat(ring, mat_grid)
        ring.parent = globe

    for px, py, pz in [(1.55, 0.4, 0.4), (-1.45, 0.6, 0.5), (0.3, -1.52, 0.55)]:
        bpy.ops.mesh.primitive_cone_add(radius1=0.14, depth=0.45, location=(px, py, pz))
        pin = bpy.context.active_object
        assign_mat(pin, mat_pin)
        pin.parent = globe

    globe.keyframe_insert(data_path="rotation_euler", frame=1)
    globe.rotation_euler = (0, 0, math.radians(140))
    globe.keyframe_insert(data_path="rotation_euler", frame=n_frames)

    add_3d_label(labels[0] if labels else "GLOBAL DYNAMICS", (0, 0, 2.35), mat_text, scale=0.38)


def build_science_wave(n_frames, labels):
    mat_node = make_mat("WaveNode", (0.22, 0.78, 0.98), metallic=0.2, roughness=0.2, emit=0.55)
    mat_core = make_mat("Core", (0.98, 0.48, 0.22), emit=0.75)
    mat_text = make_mat("LabelText", (0.96, 0.96, 0.98), emit=0.4)

    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.55, location=(0, 0, 0.2))
    core = bpy.context.active_object
    assign_mat(core, mat_core)

    for k in range(18):
        x = -2.8 + k * 0.33
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, location=(x, 0, 0.2))
        orb = bpy.context.active_object
        assign_mat(orb, mat_node)
        for f in range(1, n_frames + 1, max(1, n_frames // 16)):
            t = (f / n_frames) * math.pi * 4.0
            orb.location = (x, 0, 0.2 + math.sin(t + k * 0.55) * 0.85)
            orb.keyframe_insert(data_path="location", frame=f)

    add_3d_label(labels[0] if labels else "SCIENTIFIC PRINCIPLE", (0, 0, 2.1), mat_text, scale=0.38)


def setup_camera_and_lights(camera_angle, lens_mm, n_frames, w, h):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_shadows = True
    scene.display.shading.show_cavity = True
    scene.display.shading.background_type = "WORLD"

    world = bpy.data.worlds.new("ExplainerWorld")
    scene.world = world
    world.color = (0.045, 0.06, 0.095)

    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.resolution_percentage = 100
    scene.render.fps = 12
    scene.frame_start = 1
    scene.frame_end = n_frames

    bpy.ops.object.camera_add(location=(0, -7.2, 2.1))
    cam = bpy.context.active_object
    cam.data.lens = float(lens_mm or 35)
    scene.camera = cam

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 0, 0.35))
    target = bpy.context.active_object
    con = cam.constraints.new(type="TRACK_TO")
    con.target = target
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"

    angle_l = (camera_angle or "").lower()
    if "low-angle" in angle_l:
        p0, p1 = (-2.6, -8.2, -0.2), (2.2, -7.6, 0.4)
    elif "high-angle" in angle_l or "dutch" in angle_l:
        p0, p1 = (-2.8, -8.5, 4.8), (2.4, -7.8, 4.2)
    elif "macro" in angle_l:
        p0, p1 = (-1.0, -5.6, 1.0), (1.0, -5.2, 0.8)
    elif "over-the-shoulder" in angle_l:
        p0, p1 = (-3.8, -7.2, 2.0), (-1.6, -7.5, 1.8)
    else:  # wide establishing / tracking dolly
        p0, p1 = (-3.2, -9.2, 2.4), (2.6, -8.4, 2.2)

    cam.location = p0
    cam.keyframe_insert(data_path="location", frame=1)
    cam.location = p1
    cam.keyframe_insert(data_path="location", frame=n_frames)
    return cam


def main():
    args = parse_cli()
    shot_json = json.loads(Path(args["shot-json"]).read_text(encoding="utf-8"))
    out_mp4 = Path(args["out-mp4"]).resolve()
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    clear_scene()
    dur = float(shot_json.get("duration_sec", 6.0))
    n_frames = max(12, int(round(dur * 12)))
    aspect = shot_json.get("aspect_ratio", "16:9")
    w, h = (360, 640) if aspect == "9:16" else (640, 360)

    rig_type = shot_json.get("rig_type", "science_atom_wave")
    labels = shot_json.get("key_labels", [])

    mat_floor = make_mat("StudioFloor", (0.07, 0.09, 0.13), metallic=0.1, roughness=0.7)
    mat_line = make_mat("GridLine", (0.16, 0.24, 0.34), emit=0.25)
    add_ground_grid(mat_floor, mat_line)

    if rig_type == "helicopter_lift":
        build_helicopter_lift(n_frames, labels)
    elif rig_type == "planetary_orbit":
        build_planetary_orbit(n_frames, labels)
    elif rig_type == "mechanical_gears":
        build_mechanical_gears(n_frames, labels)
    elif rig_type == "ancient_monument":
        build_ancient_monument(n_frames, labels)
    elif rig_type == "geopolitical_globe":
        build_geopolitical_globe(n_frames, labels)
    else:
        build_science_wave(n_frames, labels)

    setup_camera_and_lights(shot_json.get("camera_angle", "wide establishing"), shot_json.get("lens_mm", 35), n_frames, w, h)

    # Optional UE5 FBX export
    if args.get("export-fbx"):
        try:
            bpy.ops.export_scene.fbx(filepath=str(Path(args["export-fbx"]).resolve()), use_selection=False)
        except Exception as e:
            print(f"[UE5 FBX export note] {e}")

    scene = bpy.context.scene
    scene.render.image_settings.file_format = "FFMPEG"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.filepath = str(out_mp4)
    bpy.ops.render.render(animation=True)
    print(json.dumps({"rendered": str(out_mp4), "rig_type": rig_type, "frames": n_frames}))


if __name__ == "__main__":
    main()
