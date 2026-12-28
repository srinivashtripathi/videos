---
name: tooncrafter
description: Generative cartoon frame interpolation & sparse-sketch keyframe guidance inspired by Doubiiu/ToonCrafter (SIGGRAPH Asia 2024). Use when generating smooth cartoon in-betweens from start/end keyframes, planning smear frames, anticipation/overshoot poses, or running optional GPU ToonCrafter interpolation passes.
---

# ToonCrafter (`Doubiiu/ToonCrafter`)

Source: https://github.com/Doubiiu/ToonCrafter

## Core Capability
Interpolates two cartoon keyframes (512x320 native diffusion prior) with optional sparse sketch guidance to synthesize fluid hand-drawn 2D cartoon in-betweens, smears, and secondary motion.

## Pipeline Role in This Repo
- **CPU/CI Mode (`CartoonStickmanScene.tsx`):** Applies ToonCrafter-style keyframe interpolation between beat poses (`setup -> action -> twist -> punchline`) with cubic easing, smear limbs on fast motion, squash-and-stretch on pose snaps, and smooth head/arm arcs rather than harsh snaps.
- **Optional GPU Mode:** When running on a CUDA host with ToonCrafter weights installed, export `scene_n_start.png` and `scene_n_end.png` (and optional sparse sketch guides) and run ToonCrafter's interpolation script to generate intermediate cartoon frames before FFmpeg assembly.
