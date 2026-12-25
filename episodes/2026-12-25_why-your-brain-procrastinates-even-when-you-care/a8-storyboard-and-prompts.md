# A8 · Studio Ghibli Style — Storyboard & Prompt Package

- **Episode:** `2026-12-25_why-your-brain-procrastinates-even-when-you-care`
- **Topic:** Why Your Brain Procrastinates Even When You Care (The Amygdala Hijack)
- **Style:** `A8` (Studio Ghibli Style · Model Engine)
- **Ratio:** `16:9` | **Sample Runtime:** ~17s (3 continuous clips, 6s each, trimmed & stitched to match Kokoro voiceover `sample-voice.wav`)
- **Recommended Mode in Google Flow:** **Ingredients (素材)** with [coastal-courier-style.jpg](file:///home/antigravity/stickman-video-director/skills/directing-stickman-videos/assets/a8/coastal-courier-style.jpg) attached as style/anatomy reference (or pure Text-to-Video; start at lowest resolution e.g. `720p` for initial trial).

---

## Frozen Anchors (Reuse Verbatim in Every Clip)

### `CHARACTER`
> Animate the hero as a hand-inked stick figure within the painted 2D cel scene. The head is a simple pale ivory circle, finely outlined in near-black ink. The only marks inside are two tiny solid black dot eyes and one short expressive black mouth stroke. Both cheeks are plain ivory, the same color as the forehead. No blush, cheek circles, freckles, nose, ears, or face shadows. Keep the round head design through turns and expressions. The entire torso is one thin ink stroke, the same weight as the arms and legs, touching the underside of the head, with both arms branching from the shoulder point and two legs branching from a visible Y-shaped hip, tiny simple hands, and narrow shoes. Wearing a short sky-blue canvas work vest and a small navy scarf so the thin-line torso, neck, and Y-shaped hip stay clearly visible against the background.

### `ART DIRECTION`
> Reference only the thin-line stick-figure anatomy and hand-painted gouache cel style from the attached reference (do not copy its coastal town or bicycle). Original full-bleed hand-inked 2D adventure animation, warm sunlit afternoon colors: soft cobalt sky outside the window, warm buttercream walls, honey-oak desk, leafy green plants, tiny vermilion accents, cool blue-violet cast shadows. Hand-painted gouache scenery with delicate dry-brush grain, legible silhouettes, hard-edged cel shadows on objects, flat unshaded ivory face. Stage action on distinct foreground, midground, and distant planes with gentle breeze and parallax. Edge-to-edge picture in every shot, no white margins, borders, panels, captions, or text.

---

## Clip 1 (`0.0s – 4.5s`) — "You stare at a big task and suddenly clean your desk. That isn't laziness."
- **Duration:** `6s` (retain `0.0s – 4.5s`)
- **Voiceover cue:** `0.00s – 4.44s`

**Prompt:**
```text
[CHARACTER] + [ART DIRECTION]

POSITION & CONTACT: Medium-wide interior of a sunlit timber study with an open window on the left and a long honey-oak wooden desk in the midground. A tall stack of cream paper folders tied with vermilion ribbon sits on the left side of the desk; a small brass mug and scattered pencils sit on the right. The hero stands in an open floor lane in front of the desk, feet planted cleanly on the sunlit floorboards.

SCENE AND ACTION: 0–2s, warm breeze lifts the sheer window curtain; the hero stares at the tall stack of folders, shoulders slightly tense, hands resting on the desk edge. 2–4s, the hero abruptly turns right along the desk, grabs a small wooden dustpan and brush with clear hand contact, and briskly sweeps stray pencil shavings off the right corner. 4–6s, the hero pauses mid-sweep, glances back toward the tall stack with a tiny wry mouth stroke as sunlight shifts across the floor.
```

---

## Clip 2 (`4.5s – 12.8s`) — "Your brain's alarm, the amygdala, treats stress like physical danger. So it hijacks your focus toward an easy distraction."
- **Duration:** `6s`–`8s` (retain `0.5s – 8.0s`, or two 6s clips joined via last approved frame)
- **Voiceover cue:** `5.06s – 12.84s`

**Prompt:**
```text
[CHARACTER] + [ART DIRECTION]

POSITION & CONTACT: Medium shot inside the same sunlit study, angled from the side of the desk. A glowing warm-vermilion vintage alarm bell mounted on a wooden bookshelf behind the desk begins to rattle, while a bright sunlit window ledge on the far right holds a small potted sprout and a colourful paper pinwheel spinning in the breeze.

SCENE AND ACTION: 0–2.5s, the hero steps up to the tall folder stack, raises one hand to open it, and freezes as the vermilion alarm bell rings sharply with visible cel-drawn vibration lines and dust motes jumping in the sunbeam. 2.5–5s, startled, the hero's head turns sharply away from the desk toward the bright window on the right, leaning weight onto the right foot. 5–8s, the hero walks cleanly around the desk corner along the open floor path and reaches out to gently spin the colourful paper pinwheel on the sunlit sill, scarf trailing behind.
```

---

## Clip 3 (`12.8s – 17.5s`) — "Shrink the first step, and the alarm goes quiet."
- **Duration:** `6s` (retain `0.0s – 4.8s`)
- **Voiceover cue:** `13.84s – 16.42s`

**Prompt:**
```text
[CHARACTER] + [ART DIRECTION]

POSITION & CONTACT: Medium three-quarter view at the honey-oak desk. The vermilion alarm bell on the background shelf is still and quiet. The tall folder stack sits slightly to the left, with a single crisp sheet of paper and a sharpened pencil placed clearly in the center of the sunlit desk.

SCENE AND ACTION: 0–2.5s, the hero walks calmly back to the desk, slides just one single sheet of paper out from beside the tall stack onto the center blotter, and sets the pencil down beside it with clean hand contact. 2.5–4.5s, the background alarm bell stops trembling and settles in warm quiet light; a gentle breeze stirs the hero's navy scarf. 4.5–6s, the hero turns slightly toward camera with a tiny satisfied smile and begins writing on the single sheet.
```

---

## Assembly Command (Once Clips Are Generated)

Place the downloaded clips (`clip1.mp4`, `clip2.mp4`, `clip3.mp4`) in `renders/a8_clips/` and ask Antigravity to stitch, mix with `sample-voice.wav`, burn clean subtitles (`sample-voice.srt`), and verify joins at 1× speed.
