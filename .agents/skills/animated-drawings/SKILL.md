---
name: animated-drawings
description: Articulated 2D drawn-character rigging & skeletal animation grammar based on facebookresearch/AnimatedDrawings. Use for rigging hand-drawn stickmen/characters with joint hierarchies (root, torso, neck, head, elbows, wrists, knees, ankles), retargeting expressive comedy motion cycles, and smooth limb FK/IK arcs.
---

# AnimatedDrawings (`facebookresearch/AnimatedDrawings`)

Source: https://github.com/facebookresearch/AnimatedDrawings

## Core Capability
Segments a 2D drawn human figure into a skeleton (hip, torso, neck, head, shoulders, elbows, hands, knees, feet), binds a deformable mesh/limb hierarchy, and retargets motion capture actions (wave, jump, run, dance, point, zombie, defeat).

## Pipeline Role in This Repo
- **Direct Runtime Grammar (`CartoonStickmanScene.tsx`):** Every cartoon stickman uses a full articulated joint hierarchy (ground shadow -> feet -> knees -> hips -> torso -> shoulders -> elbows -> mitten hands -> neck -> cel-shaded head) with smooth keyframed pose interpolation (`lerpPose`), breathing idle cycles, walking/running gaits, and expressive arm gestures matched to narration beats.
- **Asset Pipeline:** Supports exporting static drawn characters into joint-annotated YAML configs when running `animated_drawings` locally in a dedicated Python 3.8–3.10 environment.
