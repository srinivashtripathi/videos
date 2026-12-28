---
name: animeganv2
description: Stylized cartoon/anime cel-shading and palette transfer principles based on TachibanaYoshino/AnimeGANv2. Use for harmonious daylight/evening cartoon color palettes, soft cel-shaded shadow crescents, crisp line weight hierarchy, and optional GPU video-to-anime stylization.
---

# AnimeGANv2 (`TachibanaYoshino/AnimeGANv2`)

Source: https://github.com/TachibanaYoshino/AnimeGANv2

## Core Capability
Transforms landscape photos and videos into crisp anime/cartoon aesthetics using lightweight generative networks (`Hayao`, `Shinkai`, `Paprika` style palettes with clean ink edges and flattened harmonic shading).

## Pipeline Role in This Repo
- **Color & Shading System (`CartoonStickmanScene.tsx`):** Uses bright, cohesive cel-shaded cartoon palettes (warm desert sand, sunny sky gradients, crisp soft-lit office walls, twilight bedroom blues, cozy warm café amber, pastel gym sky), two-tone cel shadow crescents on heads/props, and atmospheric aerial-perspective haze separating distant hills/buildings from foreground actors.
- **Optional GPU Mode:** Use `bryandlee/animegan2-pytorch` or AnimeGANv3 to stylize real-world background plates before compositing cartoon characters on top.
