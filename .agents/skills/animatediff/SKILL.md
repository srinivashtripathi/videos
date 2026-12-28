---
name: animatediff
description: Plug-and-play motion module animation guidance based on guoyww/AnimateDiff (ICLR 2024). Use for temporally consistent animated sequences, camera LoRA planning (pan, tilt, zoom, roll), and animating stylized 2D cartoon environments on GPU or mirroring those camera moves deterministically in Remotion.
---

# AnimateDiff (`guoyww/AnimateDiff`)

Source: https://github.com/guoyww/AnimateDiff

## Core Capability
Adds plug-and-play motion modules to personalized text-to-image diffusion models for temporally consistent animation with controllable camera motion LoRAs (`PanLeft`, `PanRight`, `TiltUp`, `TiltDown`, `ZoomIn`, `ZoomOut`, `Rolling`).

## Pipeline Role in This Repo
- **CPU/CI Mode (`CartoonStickmanScene.tsx`):** Translates AnimateDiff camera primitives directly into deterministic per-beat virtual camera transforms (push-in, pull-out, pan left/right, whip zoom, Dutch roll tilt, rack focus parallax between background/midground/foreground).
- **Optional GPU Mode:** Pair with stylized 2D cartoon checkpoints + Motion Module v3 to synthesize ambient animated background loops (clouds, wind, crowd silhouettes) and composite beneath crisp vector characters.
