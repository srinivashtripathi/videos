---
name: magic-animate
description: Temporally consistent human/character pose-driven animation principles from magic-research/magic-animate (CVPR 2024). Use for maintaining consistent character identity/accessories across cuts and camera angles, driving pose sequences from structured action cues, and smooth motion continuity across scene transitions.
---

# MagicAnimate (`magic-research/magic-animate`)

Source: https://github.com/magic-research/magic-animate

## Core Capability
Uses diffusion models with appearance encoders and DensePose control signals to animate a reference character consistently across complex poses and camera viewpoints while preserving identity, wardrobe, and background coherence.

## Pipeline Role in This Repo
- **Character Identity Consistency (`CartoonStickmanScene.tsx` & `step_c_shots.py`):** Locks each recurring character's silhouette attributes (`capColor`, `tieColor`, `apronColor`, `glasses`, `scale`, `shoeStyle`) across every camera cut (wide -> close-up -> over-the-shoulder -> Dutch angle) so viewers instantly track who is speaking and reacting in every shot.
- **Action-Driven Pose Control:** Maps scene narration and camera direction directly to coherent pose sequences without limb teleporting or mismatched prop hands.
