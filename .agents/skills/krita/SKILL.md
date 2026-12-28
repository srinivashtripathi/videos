---
name: krita
description: 2D hand-drawn cartoon staging, ink-and-paint layering, onion-skin timing, and background depth principles from KDE/krita. Use for organizing background/midground/prop/character/FX layers, warm-vs-cool depth separation, paper-grain cel finishes, and optional headless Krita asset exports.
---

# Krita (`KDE/krita`)

Source: https://github.com/KDE/krita

## Core Capability
Open-source professional 2D digital painting and frame-by-frame animation suite featuring layer stacks, clipping masks, alpha-inherit cel shading, onion skinning, timeline keyframes, and brush-textured ink outlines.

## Pipeline Role in This Repo
- **Layer Stack Discipline (`CartoonStickmanScene.tsx`):** Every frame renders in strict painter's order:
  1. Sky & atmospheric gradient + distant parallax layer (clouds, skyline, mountains)
  2. Midground set architecture & lighting shafts (windows, dunes, walls, trees, shelves)
  3. Rear props & grounded floor shadows
  4. Back characters (behind counters/desks)
  5. Foreground furniture/counters & in-world signs
  6. Foreground hero characters with cel-shaded clip-masked white heads & expressive faces
  7. Dynamic VFX layer (speed lines, sweat drops, tears, steam, sparkles, comic impact bursts, floating reaction icons)
  8. Kinetic captions & subtle camera transition flash/whip-pan lines
