---
name: libresprite
description: Frame-by-frame sprite animation timing, anticipation frames, onion-skin spacing, and crisp looping cycles from LibreSprite/LibreSprite. Use for 2D cartoon cycle choreography (walk, run, typing, blinking, lip-sync mouth flaps, steam puffs, sweat drips) and limited-animation comedy holds.
---

# LibreSprite (`LibreSprite/LibreSprite`)

Source: https://github.com/LibreSprite/LibreSprite

## Core Capability
Open-source animated sprite editor with frame timelines, layers, onion skinning, indexed color palettes, and real-time playback previews.

## Pipeline Role in This Repo
- **Classic 2D Animation Timing (`CartoonStickmanScene.tsx`):**
  - **On-twos / snappy holds:** Hold comedic deadpan reaction frames slightly longer after a fast squash-stretch snap for maximum comic timing.
  - **Blinking cycles:** Deterministic eye blinks (~every 2.8–3.8s, 3-frame close/open) so characters feel alive even when standing still.
  - **Lip-sync sprite flaps:** Drive discrete cartoon mouth shapes (closed, small O, wide open, teeth/smile, tongue) directly from `faster-whisper` word timestamps (`words[]`) during spoken narration.
  - **Looping secondary cycles:** Clouds, steam curls, clock hands, treadmill belts, falling bills/emails, and pulsing reaction icons.
