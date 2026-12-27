---
name: cartoon-stickman-sketch
description: Production grammar for bright, full-bleed hand-drawn cartoon stickman comedy Shorts (classic Henry Stickmin / PlotTwistToonns look) — illustrated environments, wood/office props with hand-lettered signs, bold-outlined stickmen with cel-shaded round white heads, brown shoes, mitten hands, costume accessories, and beat-by-beat facial expression swaps (laughing with tears, chugging/action, exhausted/deadpan realization) with zero HUD clutter.
---

# Cartoon Stickman Sketch (Reference-Matched Shorts Grammar)

Use this skill whenever rendering or scripting `stickman_*` dark sarcasm / comedy Shorts (`9:16`, `1080x1920`, `24fps`).

## 1. Visual Rules (Match the Illustrated Cartoon Look)
- **Full-bleed illustrated environment:** Fill 100% of the `9:16` canvas with a bright, warm, readable cartoon background (e.g., blue sky with soft clouds + dunes + wooden stalls; bright office conference room + whiteboard + window; cozy desk room + window + stacks; warm bedroom + alarm clock). Never use dark sci-fi wireframe grids or black studio voids.
- **No HUD / dashboard clutter:** Do **not** overlay dark vignette rings, floating SVG diagram frames, telemetry boxes, or `SOURCE:` footers over cartoon stickman scenes. Put text **in-world** on physical props (wooden signs, office whiteboards, phone screens, sticky notes).
- **Consistent stickman anatomy:**
  - Crisp black ink outlines (`lineCap = "round"`, `lineJoin = "round"`).
  - Round white head with subtle grey cel-shading crescent on the shadow side and bold black outline.
  - Thick black stick torso and limbs with rounded bends.
  - Rounded black mitten hands and flat-bottomed brown cartoon shoes.
  - Differentiate characters immediately with simple silhouette accessories (red baseball cap, green apron, crooked red necktie, glasses, coffee cup, stack of green bills).

## 2. Beat-Driven Expression & Pose Acting
Every scene must visibly change expression and body pose across the narration beats (`u = frame / durationInFrames`):
1. **Setup (`0%–35%`):** Confident, smug, or hysterical laughing (`laugh_tears` — eyes curved happy arcs, wide open mouth with tongue, cyan tear drops, hand wiping eye).
2. **Escalation / Action (`35%–70%`):** Physical comedy action (`drink_chug`, `type_frantic`, `point_smug`, `scroll_zombie`, `run_treadmill`, `shock_arms`). Eyes squeezed shut (`> <`) or wide focused.
3. **Punchline / Realization (`70%–100%`):** Contrast reaction (`exhausted_tongue` — half-lidded tired eyes with under-eye bags, tongue out, blue sweat drops; paired with a **deadpan straight man** using `||` vertical oval eyes and a flat mouth).

## 3. Clean Captions
- Position bold white rounded sans-serif captions near the bottom safe zone (`~84%` height) with a thick black text stroke and subtle drop shadow — **no opaque dark box** blocking the character's feet/shoes.
- Highlight the currently spoken word in bright warm yellow (`#fde047`) driven by `faster-whisper` word timestamps.

## 4. Full Expression Library (22 Human & Internet-Meme Styles)
All 22 expressions are implemented in `CartoonStickmanScene.tsx` (`FaceMood`) and auto-selected via `pickMoodFromText(text, fallback)`:
- **Joy / Hype:** `laugh_tears`, `love_hearts`, `cool_shades`, `smug`, `evil_scheme`
- **Action / Focus:** `chug`, `focused`, `manic_grin`
- **Confusion / Doubt:** `confused`, `side_eye`, `eyeroll`, `blank_stare`
- **Shock / Chaos:** `shock`, `panic`, `mind_blown`, `facepalm_cringe`
- **Anger / Disgust:** `angry_rage`, `disgusted`
- **Sadness / Fatigue:** `crying_sad`, `exhausted`, `sleepy_yawn`, `deadpan`

## 5. Implementation in This Repo
- Renderer: `scripts/remotion_explainer/src/CartoonStickmanScene.tsx`
- Router: `scripts/remotion_explainer/src/ExplainerComposition.tsx` (automatically routes all `rigType.startsWith('stickman_')` scenes to `<CartoonStickmanScene />`).
- Shot rigs: `stickman_meeting_pain`, `stickman_wallet_cry`, `stickman_desk_burnout`, `stickman_brain_overthink`, `stickman_phone_doomscroll`, `stickman_treadmill_ratrace`.
