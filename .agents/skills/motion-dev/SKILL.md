---
name: motion-dev
description: Modern React/JS animation curves, springs, and choreography from motiondivision/motion (installed as `motion` npm package in scripts/remotion_explainer). Use for spring physics (stiffness, damping, overshoot), staggered reveals, gesture-like kinetic captions, and seamless scene transitions in Remotion.
---

# Motion (`motiondivision/motion`)

Source: https://github.com/motiondivision/motion

## Installed Runtime Package
Installed in `scripts/remotion_explainer/package.json` as `motion`.

## Core Patterns Used in This Repo
- **Deterministic Frame-Exact Timing:** Inside Remotion offline rendering, drive animations strictly from `useCurrentFrame()` / `fps` using Motion-calibrated spring physics (`stiffness`, `damping`, `mass`) and cubic-bezier easing so every frame renders identically across parallel workers.
- **Kinetic Captions & Pop-Ins:** Use crisp overshoot springs on active spoken words, speech bubbles, reaction badges (`!`, `?`, `💀`, `$99`), and in-world prop entrances.
- **Micro-Transitions:** Match whip-pan blur/scale bounces across consecutive shot cuts so consecutive camera angles feel cohesive and cinematic.
