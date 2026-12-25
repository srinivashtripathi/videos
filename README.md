# Faceless Stickman YouTube Channel Workflow

Automated daily production workspace powered by [`directing-stickman-videos`](.agents/skills/directing-stickman-videos/SKILL.md).

## What Is Installed

- **Skill:** `directing-stickman-videos` (registered globally in Antigravity and linked in `.agents/skills/directing-stickman-videos`)
- **Runtime:** `/home/antigravity/stickman-video-director/skills/directing-stickman-videos`
- **System tools:** `ffmpeg`, `ffprobe`, Node.js 22, `@napi-rs/canvas`, `sharp`, and system fonts (all verified via `npm run doctor`)

## Top Niches & Style Mapping

Configured in [`niches/top-niches.json`](niches/top-niches.json):

| Niche ID | Topic Area | Default Style | Formats |
|---|---|---|---|
| `psychology-habits` | Psychology, Habits & Cognitive Biases | `B9` (Whiteboard Animation) | `16:9`, `9:16` |
| `survival-thriller` | Survival Rules, Disasters & Urban Thrillers | `B4` (Survival Thriller) | `16:9`, `9:16` |
| `dark-history-weird` | Strange History, Scams & Untold Stories | `B6` (Meme Story Animation) | `16:9`, `9:16` |
| `science-tech-explainers` | Science, AI & Mind-Bending Explainers | `B1` (Minimal Line Art) | `16:9`, `9:16` |
| `retro-mysteries` | Curious Facts, Mysteries & Late-Night Signals | `B3` (Retro TV) | `16:9`, `9:16` |
| `modern-life-philosophy` | Modern Life, Digital Habits & Life Choices | `B10` (Slice of Life) | `9:16`, `16:9` |

> **Zero-API Pure-Code Styles:** `B3` (Retro TV), `B7` (Pixel Theater), `B9` (Whiteboard Animation), and `B10` (Slice of Life, silent/music+SFX) require **zero** external image-generation APIs.
> **Local Open-Source Voiceover:** `kokoro-onnx` (Apache 2.0) + `faster-whisper` (MIT) are preinstalled in [`scripts/tts-voiceover.py`](scripts/tts-voiceover.py) for offline neural narration and word-level caption alignment (`.words.json` + `.srt`).

## Daily Workflow

### 1. Check Channel & Runtime Status
```bash
node scripts/daily-pipeline.mjs status
```

### 2. Generate Today's Episode Brief (Long-Form or Short)
```bash
# Auto-rotate to the next top niche (16:9 long-form)
node scripts/daily-pipeline.mjs next-topic

# Or pick a specific niche and 9:16 YouTube Shorts format
node scripts/daily-pipeline.mjs next-topic --niche survival-thriller --ratio 9:16

# Or supply your own custom topic
node scripts/daily-pipeline.mjs next-topic --niche psychology-habits --topic "Why 90% of People Quit Habits on Day 11" --style B9
```

This creates `episodes/<date>_<slug>/brief.json` and `production-prompt.md`.

### 3. Produce the Video with Antigravity
Tell Antigravity:
> "Produce the episode in `episodes/<date>_<slug>/` using `directing-stickman-videos`."

Antigravity will:
1. Run the style/reference check (`autopilot.mjs style-check`).
2. Draft the script, scene plan, and voice/SFX plan.
3. Render a ~20s voiced/captioned sample for your approval.
4. Render the full MP4 + captions + SFX, and optionally generate a matching thumbnail (`T01–T20`), title, description, and pinned comment.

### 4. Track Episode Status
```bash
node scripts/daily-pipeline.mjs list
node scripts/daily-pipeline.mjs mark --episode <episode-id> --status rendered
```
