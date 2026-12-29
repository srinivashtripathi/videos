# Daily Stickman Comedy — Automated Bloodshot-Physics Shorts Pipeline

An automated, end-to-end **YouTube Shorts** production pipeline that creates **90-second `9:16` (`1080×1920`, `24fps`) daily-life stickman comedy videos** with real 2D physics, line-by-line room/prop/action matching, articulated two-bone IK characters, Kokoro neural voiceover, upbeat music + synthesized Foley SFX, `-14 LUFS` audio mastering, viral Shorts SEO, automated QC, and twice-daily YouTube publishing.

> **Engine note:** This repository installs the full skill and craft-reference package from [`anomalyco/bloodshot`](https://github.com/anomalyco/bloodshot) into [`.agents/skills/bloodshot/`](.agents/skills/bloodshot/). Because the upstream Blood compiler targets GPU/Metal/wgpu toolchains, this pipeline implements Bloodshot's acting, kinematics, volume-preserving squash & stretch, lighting, contact shadows, dust puffs, and lip-sync principles deterministically inside **Remotion + Canvas2D + FFmpeg** so runs execute reliably on GPU-less `ubuntu-latest` GitHub Actions runners.

---

## 1. Active Niche & Six Comedy Categories

Configured in [`channel-config.json`](channel-config.json) and [`niches/top-niches.json`](niches/top-niches.json) (`mode: "daily-life-stickman-comedy"`, YouTube Category ID **`23` — Comedy**):

| Category ID | Label | Format | Target Duration | YouTube Category |
|---|---|---|---|---|
| `morning_chaos` | Morning & Alarm Chaos | `9:16` (`16:9` supported) | `90s` | `23` (Comedy) |
| `kitchen_fails` | Kitchen & Cooking Fails | `9:16` (`16:9` supported) | `90s` | `23` (Comedy) |
| `commute_struggles` | Commute & Traffic Comedy | `9:16` (`16:9` supported) | `90s` | `23` (Comedy) |
| `home_chores` | Home Chores & Roommates | `9:16` (`16:9` supported) | `90s` | `23` (Comedy) |
| `shopping_money` | Shopping & Wallet Comedy | `9:16` (`16:9` supported) | `90s` | `23` (Comedy) |
| `work_school_life` | Work, School & Daily Life | `9:16` (`16:9` supported) | `90s` | `23` (Comedy) |

> **Legacy compatibility:** Earlier explainer/documentary and dark-sarcasm pipelines remain supported in [`scripts/step_a_draft_verify.mjs`](scripts/step_a_draft_verify.mjs), [`scripts/step_c_shots.py`](scripts/step_c_shots.py), [`scripts/step_d_render_qc.py`](scripts/step_d_render_qc.py), and [`scripts/remotion_explainer/src/DynamicExplainerScene.tsx`](scripts/remotion_explainer/src/DynamicExplainerScene.tsx). [`topics/queue.json`](topics/queue.json) currently holds **30 queued entries** (7 `dl-*` daily-life comedy topics plus earlier `ds-*`, `ex-*`, and documentary topics), all reset to `"queued"`.

---

## 2. How the Physics & Line-by-Line Animation Engine Works

Every spoken line in a scene is analyzed by [`scripts/comedy_director.py`](scripts/comedy_director.py) (using **Qwen via NVIDIA NIM** when `QWEN35B_API_KEY` is set, with a deterministic keyword-and-timing fallback) to produce a `comedy_blueprint` JSON object driving [`DailyComedyScene.tsx`](scripts/remotion_explainer/src/DailyComedyScene.tsx):

### Physics & Acting ([`stickmanPhysics.ts`](scripts/remotion_explainer/src/stickmanPhysics.ts))
- **Analytical Two-Bone IK (`solveTwoBoneIK`)**: Law-of-cosines solver preserving constant limb lengths, with forward-bending knees (`-facing`) and natural asymmetric resting/gesturing arms.
- **Volume-Preserving Squash & Stretch (`volumePreservingSquash`)**: `scaleX = 1 / sqrt(k)`, `scaleY = k` during jumps, impacts, and beat transitions.
- **Multi-Bounce Rigid-Body Gravity (`simulateGravityProp`)**: Real kinematic gravity (`g = 9.81 m/s²`, `PX_PER_METER = 195`) with parabolic arcs, restitution bounce decay, horizontal friction, angular spin, and exact impact timestamps.
- **Spring-Damper Secondary Motion (`springDamper`)**: Damped harmonic oscillator for beat-cut recoil, tie swing, and idle breathing.
- **Lip-Sync, Gaze & Blinks**: Viseme mouth shapes (`getVisemeFromWords`) with a 50 ms visual lead, gaze-first eye tracking toward the active prop, and natural blinking (`isBlinkingAtFrame`).
- **Grounded Presentation**: Contact shadows that scale with jump/prop height (`drawGroundedShadow`) and impact dust puffs (`drawContactDustPuffs`) + comic starburst flashes right on bounce frames.

### Illustrated Rooms, Props, Cameras & Foley
- **12 Daily-Life Rooms** ([`dailyComedyRooms.ts`](scripts/remotion_explainer/src/dailyComedyRooms.ts)) with 3-point diagonal key-light shafts, warm-vs-cool depth separation, and tall upper-wall/sky details:
  `bedroom_morning`, `laundry_bedroom`, `kitchen_chaos`, `bathroom_mirror`, `bus_stop_rain` (clouds, streetlamp, animated speeding yellow bus, puddle ripples, 64 full-frame diagonal rain streaks), `street_sidewalk`, `living_room_couch`, `grocery_store` (`AISLE 3 · SELF-CHECKOUT` ceiling sign, stocked shelves, blinking kiosk), `office_cubicle`, `elevator_interior`, `staircase_hall`, `coffee_shop`.
- **14 Physics Props** (13 bespoke + box fallback):
  `phone`, `toast`, `coffee_mug`, `grocery_bag`, `umbrella`, `alarm_clock`, `banana`, `bowl`, `laptop`, `paper`, `usb_cable`, `coin`, `sock`, plus default crate.
- **9 Camera Modes** rotated across lines:
  `wide`, `ots_left`, `ots_right`, `close_left`, `close_right`, `low_heroic`, `dutch_shock`, `macro_prop`, `pan_lr`.
- **8 Synthesized Comedy Foley SFX** (synced to beat impacts in [`step_d_render_qc.py`](scripts/step_d_render_qc.py)):
  `bonk`, `boing`, `splash`, `clang`, `whoosh`, `pop`, `alarm`, `squeak`.
- **Retention & Captions**: Outlined yellow word-highlighted kinetic captions, seamless single-outline comic speech bubbles, reaction badges (`BONK!`, `FLIP!`, `NOOO!`, `BEEP!`), top retention progress bar, and a `▶ SUBSCRIBE · DAILY COMEDY` end pill in the final 3 seconds.

---

## 3. Repository Structure

```text
.
├── channel-config.json                        # Channel defaults, 6 comedy categories, audio & SEO policy
├── niches/
│   └── top-niches.json                        # Niche definitions, hook formulas, queries, topic seeds
├── topics/
│   └── queue.json                             # Curated topic queue (30 entries, all statuses tracked)
├── .agents/
│   └── skills/                                # 150 installed skills (see Section 6)
│       ├── bloodshot/                         # anomalyco/bloodshot SKILL.md, 19 references, examples, docs
│       ├── animated-drawings/                 # Two-bone IK & articulated skeletal grammar
│       ├── animejs/                           # Springs, anticipation, overshoot easing curves
│       ├── cartoon-stickman-sketch/           # Bold ink stickman style & 22 expressions
│       ├── krita/ · libresprite/ · waifu2x/   # Depth separation, smear timing, crisp upscaling
│       └── explainer-* (57) · remotion-* · …  # Additional animation & explainer skill packs
├── scripts/
│   ├── step_a_draft_verify.mjs                # Step A: Draft & verify script + SEO via Qwen or fallback
│   ├── step_b_voiceover.py                    # Step B: Kokoro ONNX voiceover + faster-whisper word timings
│   ├── step_c_shots.py                        # Step C: Multi-angle shot plan + comedy_blueprint attachment
│   ├── step_d_render_qc.py                    # Step D: Remotion render, crisp upscale, Foley/music, QC
│   ├── comedy_director.py                     # Line-by-line daily comedy director (LLM + deterministic)
│   ├── growth_seo.py                          # Viral title/hashtag/tag/pinned-comment & retention audit
│   ├── scan-youtube-viral.mjs                 # Optional YouTube viral radar (falls back to queue.json)
│   ├── upload-youtube.py                      # QC-gated YouTube Data API v3 uploader
│   ├── run_pipeline.py                        # Local end-to-end wrapper (Step 0 -> A -> B -> C -> D)
│   ├── verify_pipeline.py                     # End-to-end guardrail & audit runner
│   ├── visual_director.py                     # Legacy dynamic explainer blueprint director
│   ├── step_e_assemble.py · video_editor.py   # Legacy transition/beat-sync assembly utilities
│   ├── blender_explainer.py · blender_2d_animation.py · unreal_2d_animation.py  # Fallback/legacy backends
│   └── remotion_explainer/
│       ├── package.json                       # Remotion 4, React 18, Three.js, animejs v5, motion v15
│       ├── render_scene.mjs                   # CLI renderer forwarding shot JSON & comedyBlueprint
│       └── src/
│           ├── ExplainerComposition.tsx       # Routes comedyBlueprint first, then explainer/3D scenes
│           ├── DailyComedyScene.tsx           # Two-bone IK stickman stage, bubbles, rain, impacts, HUD
│           ├── dailyComedyRooms.ts            # 12 illustrated daily-life rooms & 14 physics props
│           ├── stickmanPhysics.ts             # Gravity, bounce, IK, squash/stretch, springs, visemes
│           ├── cartoonVfx.ts · cartoonMotion.ts · CartoonStickmanScene.tsx
│           ├── DynamicExplainerScene.tsx · dynamicVisuals.ts · dynamicHeroIcons.ts
│           └── ThreeScene.tsx · DiagramOverlay.tsx · Root.tsx · index.ts
├── audio/{video_id}/                          # scene_{n}.wav, scene_{n}.timestamps.json, timestamps.json
├── shots/{video_id}/shots.json                # Shot list with embedded comedy_blueprint beats
├── renders/{video_id}/                        # raw/, graded/, captions.srt, final.mp4, thumbnail.png,
│                                              # qc_report.json, metadata.json
└── .github/
    └── workflows/
        └── daily-documentary.yml              # Twice-daily CI pipeline + manual publish job
```

---

## 4. Pipeline Execution Order

The GitHub Actions workflow runs each stage sequentially:

1. **Viral Radar** ([`scripts/scan-youtube-viral.mjs`](scripts/scan-youtube-viral.mjs)) — Optional YouTube Data API v3 trend scan across the 6 comedy categories (falls back cleanly to `topics/queue.json` when `YOUTUBE_API_KEY` is absent).
2. **Step A — Script & Verification** ([`scripts/step_a_draft_verify.mjs`](scripts/step_a_draft_verify.mjs)) — Drafts a multi-scene script and SEO metadata via **Qwen (`QWEN35B_API_KEY`)** using the daily-life stickman comedy prompt (or the built-in physical-comedy fallback writer). Writes `scripts/{video_id}.json` and `renders/{video_id}/metadata.json`.
3. **Step B — Voiceover & Word Alignment** ([`scripts/step_b_voiceover.py`](scripts/step_b_voiceover.py)) — Synthesizes 24 kHz WAV narration with **Kokoro ONNX v1.0** (`am_michael` by default) and extracts exact word-level timestamps with **faster-whisper** (`base.en`). Refuses flagged scripts unless `--allow-flagged` is passed.
4. **Step C — Multi-Angle Shot Plan & Comedy Blueprint** ([`scripts/step_c_shots.py`](scripts/step_c_shots.py) + [`scripts/comedy_director.py`](scripts/comedy_director.py)) — Builds non-repeating camera angles and attaches a line-by-line `comedy_blueprint` (room, lighting, prop, action, moods, camera mode, speech bubble, reaction tag, SFX) aligned to voice timestamps in `shots/{video_id}/shots.json`.
5. **Step D — Render, Upscale, Audio Master, SEO & QC** ([`scripts/step_d_render_qc.py`](scripts/step_d_render_qc.py)) —
   - Renders each scene via **Remotion** (`render_scene.mjs` → `DailyComedyScene.tsx`), falling back to Blender/procedural renderers only if Remotion fails.
   - Applies crisp line-art Lanczos/unsharp upscaling (no film grain) for `bloodshot_comedy` clips.
   - Synthesizes an upbeat `bright_comedy` chord bed with walking bass/pizzicato bounce + beat-synced comedy Foley SFX (`bonk`, `boing`, `splash`, `clang`, `alarm`, `squeak`, `pop`, `whoosh`), mixes under voiceover, and masters to **`-14 LUFS`**.
   - Builds `captions.srt`, generates `thumbnail.png` (`1280×720`), enriches SEO via [`growth_seo.py`](scripts/growth_seo.py) (tiered 6–8 hashtags, retention score, pinned comment), and runs full `ffprobe`/`blackdetect`/`volumedetect` QC into `qc_report.json`.
6. **YouTube Upload** ([`scripts/upload-youtube.py`](scripts/upload-youtube.py)) — Uploads `final.mp4` automatically **only if** `qc_passed: true`, no claims are flagged (`flagged_count == 0` and `requires_human_review == false`), and YouTube OAuth secrets are configured.

---

## 5. Automation & GitHub Actions Secrets

Workflow: [`.github/workflows/daily-documentary.yml`](.github/workflows/daily-documentary.yml) (`Twice-Daily Stickman Comedy (Bloodshot Physics) Shorts Pipeline`)

- **Schedule:** `0 5,17 * * *` UTC (**10:30 AM & 10:30 PM IST**), 2 Shorts per day.
- **Artifacts:** Uploads `documentary-<video_id>` containing `final.mp4`, `captions.srt`, `thumbnail.png`, `qc_report.json`, `metadata.json`, `scripts/<video_id>.json`, `shots/<video_id>/shots.json`, and `audio/<video_id>/timestamps.json`.
- **Auto-commit:** Commits updated `topics/queue.json`, scripts, shots, timestamps, metadata, captions, and thumbnail back to `main` (without heavy `.mp4`/`.wav` binaries).
- **Manual dispatch (`workflow_dispatch`):** Supports overriding `category`, `topic`, `video_id`, `aspect` (`9:16`/`16:9`), `scenes` (default `6`), `duration` (default `90`), `voice` (`am_michael`), `burn_captions`, `allow_flagged`, `privacy` (`public`/`unlisted`/`private`), or running the separate **`approve-and-publish`** job (`approve_video_id`, optional `artifact_run_id`, `human_approved_flagged`).

### Repository Secrets
| Secret | Required? | Purpose |
|---|---|---|
| `QWEN35B_API_KEY` | Optional (recommended) | Qwen via NVIDIA NIM for Step A script writing & Step C line-by-line `comedy_director.py` (deterministic fallbacks run if unset) |
| `YOUTUBE_API_KEY` | Optional | Enables live viral trend radar in `scan-youtube-viral.mjs` |
| `HF_TOKEN` | Optional | Passed to Step D for optional Hugging Face media fallback |
| `YOUTUBE_CLIENT_ID` | For auto-upload | YouTube Data API v3 OAuth client ID |
| `YOUTUBE_CLIENT_SECRET` | For auto-upload | YouTube Data API v3 OAuth client secret |
| `YOUTUBE_REFRESH_TOKEN` | For auto-upload | YouTube Data API v3 OAuth refresh token |

---

## 6. Installed Skills & Dependencies

### Skills (150 total under `.agents/skills/`)
Core skills actively applied by the daily stickman comedy engine:
- **`bloodshot`** — Acting, physics simulation, lighting, camera, grading, and 19 craft reference guides
- **`animated-drawings`** — Two-bone IK & articulated skeletal hierarchy
- **`animejs`** — Spring, anticipation, and overshoot easing (`animejs@^5.1.0`)
- **`cartoon-stickman-sketch`** — Bold-outlined cel-shaded stickman look & 22 human expressions
- **`krita`** — Warm-vs-cool depth separation and staging
- **`libresprite`** — Anticipation, smear timing, and limited-animation comedy holds
- **`waifu2x`** — Crisp line-art upscaling without blur/grain

Additional installed packs available for other styles and experiments: 57 `explainer-*` style skills, `remotion-*`, `motion-dev` (`motion@^15.0.3`), `pixijs`, `tooncrafter`, `animatediff`, `animeganv2`, `magic-animate`, `ams-*`, `manimvox*`, `papercut-*`, `docent-*`, `iki-*`, `three-best-practices`, `r3f-best-practices`, `video-talkcraft`, and more.

### System & Package Dependencies
- **Node.js 22** + `scripts/remotion_explainer` (`remotion@^4.0.0`, `@remotion/bundler`, `@remotion/renderer`, `react@^18.3.1`, `three@^0.170.0`, `animejs@^5.1.0`, `motion@^15.0.3`)
- **Python 3.12**: `kokoro-onnx`, `soundfile`, `faster-whisper`, `numpy`, `pillow`, `huggingface_hub`, `pyyaml`, `google-api-python-client`, `google-auth`
- **System binaries**: `ffmpeg`, `blender` (optional fallback)
- **Kokoro v1.0 models**: Downloaded to `~/.cache/kokoro-onnx/` (`kokoro-v1.0.onnx`, `voices-v1.0.bin`)

---

## 7. Local Setup & Usage

### Install Dependencies
```bash
# System packages (Ubuntu/Debian)
sudo apt-get update && sudo apt-get install -y ffmpeg

# Python packages
python3 -m pip install kokoro-onnx soundfile faster-whisper numpy pillow \
  huggingface_hub pyyaml google-api-python-client google-auth

# Remotion renderer dependencies
npm install --prefix scripts/remotion_explainer

# Download Kokoro v1.0 TTS weights
mkdir -p "$HOME/.cache/kokoro-onnx"
curl -fL -o "$HOME/.cache/kokoro-onnx/kokoro-v1.0.onnx" \
  https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl -fL -o "$HOME/.cache/kokoro-onnx/voices-v1.0.bin" \
  https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
```

### Run the Daily Comedy Pipeline Manually (Steps A → D)
```bash
# Step A: Draft & verify script (reads next queued item or specify --video-id / --category / --topic)
node scripts/step_a_draft_verify.mjs --category morning_chaos --scenes 6 --duration 90

# Step B: Synthesize Kokoro voiceover & faster-whisper word timestamps
python3 scripts/step_b_voiceover.py --video-id <video_id> --voice am_michael

# Step C: Generate multi-angle shot plan + line-by-line comedy_blueprint
python3 scripts/step_c_shots.py --video-id <video_id> --aspect 9:16

# Step D: Render via Remotion, upscale, mix comedy music + Foley SFX, master to -14 LUFS & run QC
python3 scripts/step_d_render_qc.py --video-id <video_id> --aspect 9:16

# Optional: Publish after QC passes (requires YouTube OAuth env vars)
python3 scripts/upload-youtube.py --metadata-json renders/<video_id>/metadata.json --privacy public
```

> Add `--skip-media-api` to Step D or `--offline` to Step C to run fully deterministically without calling external APIs. When editing files under `scripts/remotion_explainer/src/`, clear the cached webpack bundle with `rm -rf /tmp/remotion_explainer_bundle` before re-rendering.

### Preview a Single Remotion Comedy Scene
```bash
node scripts/remotion_explainer/render_scene.mjs \
  --shot-json /path/to/scene_spec.json \
  --out-mp4 /tmp/preview.mp4
```

### Verify Pipeline Checks
```bash
python3 -m py_compile scripts/comedy_director.py scripts/step_c_shots.py scripts/step_d_render_qc.py scripts/growth_seo.py
node --check scripts/step_a_draft_verify.mjs scripts/scan-youtube-viral.mjs scripts/remotion_explainer/render_scene.mjs
```

---

## 8. QC Gates & Outputs (`renders/{video_id}/`)

Each run produces:
- `final.mp4` — `1080×1920` (or `1920×1080`), `24fps`, H.264 `yuv420p`, AAC audio mastered to `-14 LUFS`
- `captions.srt` — Time-synced captions generated from `faster-whisper` word timestamps
- `thumbnail.png` — `1280×720` thumbnail matching the scene palette
- `qc_report.json` — `ffprobe` resolution/aspect/fps/pix_fmt checks, `ffmpeg blackdetect` black-frame audit, duration alignment check, and audio `volumedetect` verification
- `metadata.json` — SEO title (≤68 chars target), description, 6–8 tiered hashtags, tags, retention score, music mood, suggested pinned comment, verification summary, QC status, and approval flag
