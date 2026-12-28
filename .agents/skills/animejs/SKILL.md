---
name: animejs
description: JavaScript animation engine (`animejs` installed in scripts/remotion_explainer) from juliangarnier/anime. Use for elastic/back/bounce/spring easing functions, staggered timeline offsets, SVG path drawing, Canvas2D property tweening, and punchy cartoon anticipation/overshoot curves.
---

# Anime.js (`juliangarnier/anime`)

Source: https://github.com/juliangarnier/anime

## Installed Runtime Package
Installed in `scripts/remotion_explainer/package.json` as `animejs`.

## Core Patterns Used in This Repo
- **Easing Curves (`easeOutBack`, `easeOutElastic`, `easeInOutQuad`, `easeOutExpo`, `easeInBack`):** Powers anticipation squash before jumps, overshoot bounce when props/signs/speech bubbles pop in, and silky camera pans/zooms.
- **Timeline Beat Sync:** Converts narration word timings and beat fractions (`u`) into tightly choreographed, overlapping sub-animations (head tilt -> arm snap -> prop pop -> expression swap -> impact starburst) so motion feels crafted instead of linear.
