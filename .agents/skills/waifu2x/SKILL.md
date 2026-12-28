---
name: waifu2x
description: Anime/cartoon line-art super-resolution and edge denoising principles based on nagadomi/waifu2x (and successor nunif). Use for keeping bold 2D ink lines razor-sharp when scaling raw 540x960 Shorts clips up to 1080x1920, avoiding ringing/blur halos, and configuring FFmpeg/GPU upscaling cleanly.
---

# waifu2x (`nagadomi/waifu2x`)

Source: https://github.com/nagadomi/waifu2x (modern PyTorch successor: `nagadomi/nunif`)

## Core Capability
Deep-CNN super-resolution and noise reduction specifically tuned for anime and 2D cartoon line art, preserving hard ink outlines and flat color regions without photographic blur or JPEG mosquito noise.

## Pipeline Role in This Repo
- **Line-Art Upscaling & Anti-Blur (`step_d_render_qc.py`):** Render cartoon scenes cleanly with crisp vector strokes (`devicePixelRatio` / high-contrast outlines), then upscale from raw to `1080x1920` using Lanczos + gentle unsharp masking (avoiding heavy film-grain over flat cartoon fills) so lines stay sharp on mobile YouTube Shorts.
- **Optional GPU Mode:** Run `waifu2x-ncnn-vulkan` or `nunif` 2x scale (`noise=1`) on exported PNG frames before final H.264 encode.
