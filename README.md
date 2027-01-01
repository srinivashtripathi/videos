# How Everything Works — Automated Mechanism Motion-Graphics Shorts Pipeline

An automated, end-to-end **YouTube Shorts** production pipeline that creates **~55-second `9:16` (`1080×1920`, `24fps`) "mechanics of everything" explainers** — how a zipper, a four-stroke engine, a pin-tumbler lock, a wind turbine or a hydraulic jack actually works — as **deterministic engineering motion graphics** (exploded views, animated linkages, x-ray cross-sections, draw-on callouts, kinetic titles), with Kokoro neural voiceover, word-synced captions, mood-adaptive underscore + Foley hits, `-14 LUFS` mastering, sourced SEO metadata, automated QC and a human approval gate before publishing.

> **Engine note:** The active pack renders **100% inside Remotion + Canvas2D + FFmpeg** ([`MechanismScene.tsx`](scripts/remotion_explainer/src/MechanismScene.tsx)). No GPU, Blender, image model or video model is used, so every run is reproducible on GPU-less `ubuntu-latest` GitHub Actions runners. Earlier packs (Millbrook physics fables via Blender, Rico 2.5D puppet comedy) remain selectable through the `niche_pack` workflow input.

---

## 1. Active Niche: `mechanics_of_everything`

Configured in [`channel-config.json`](channel-config.json) (`active_niche_pack: "mechanics_of_everything"`, `style_profile: "mechanism_motion"`, `renderer_backend: "remotion_mechanism"`) and defined by [`niches/packs/mechanics_of_everything.json`](niches/packs/mechanics_of_everything.json). YouTube Category ID **`28` — Science & Technology**.

| Category ID | Label | Example mechanisms |
|---|---|---|
| `everyday_objects` | Everyday Objects | zipper, pin-tumbler lock, click pen, mousetrap, doorknob latch |
| `machines_engines` | Machines & Engines | four-stroke engine, elevator counterweight, wind turbine, jet turbofan |
| `home_systems` | Home Systems | toilet siphon flush, bicycle pump, camshaft valve timing |
| `transport_mechanics` | Transport | bicycle chain & gears, windshield wiper linkage, steering rack, seatbelt reel, disc brakes |
| `tools_simple_machines` | Tools & Simple Machines | can opener, ratchet wrench, corkscrew, screw thread, scissors, block & tackle |
| `precision_mechanisms` | Precision Mechanisms | watch escapement, 12:1 clock gear reduction |
| `electronic_machines` | Electronic Machines | MOSFET transistor, AC transformer, loudspeaker voice coil, camera iris & shutter |
| `complex_systems` | Complex Machines | car differential gear, epicyclic planetary gearbox, AC & fridge vapor-compression loops |
| `electromechanical` | Electromechanical | DC electric motor, generator, solenoid fluid valve, electromagnetic relay, car horn |
| `energy_industrial` | Energy & Industrial | 500 kV step-up grid transformer, hydroelectric dam generator, utility wind turbine |

Topics use a **two-tier architecture** so git stays lightweight while offering **50,050 distinct machines**:
- **Tier 1 — Curated Hero Bank ([`niches/packs/mechanism_bank.json`](niches/packs/mechanism_bank.json)):** **50 flagship hand-crafted machines** across **10 rotating categories** and **27 parametric rigs** (2 real institutional sources each, bespoke 5-beat teardowns, detailed parts). Step A runs Tier 1 first, rotating categories and avoiding back-to-back `rig` repeats (`.cache/used_mechanisms.json`).
- **Tier 2 — 50,000-Machine Ranked Engineering Catalog ([`scripts/machine_catalog.py`](scripts/machine_catalog.py)):** Generates **50,000 uniquely named, domain-accurate, ranked machines** (`10 domains × 100 flagship families × 10 applications × 50 engineering configurations`; `11,870` rated `95+`) into `.cache/machine_catalog_50k.sqlite` (FTS5 search, **0.68 s** build time, git-ignored so zero repo bloat). Every entry maps to exact verified `part()` hooks inside the 27 live Remotion rigs and supports optional **Qwen LLM storytelling polish** when `QWEN35B_API_KEY` is set.

```bash
python3 scripts/machine_catalog.py --build
python3 scripts/machine_catalog.py --stats
python3 scripts/machine_catalog.py --top 15 --domain electronic_machines --min-rating 95
python3 scripts/machine_catalog.py --search "differential" --limit 10
node scripts/step_a_draft_verify.mjs --niche-pack mechanics_of_everything --source catalog --domain complex_systems --min-rating 94
```

### Scene grammar — full teardown (6 + N scenes, ~95 s)

Every mechanism in the bank lists **all of its parts**, each with a `label`, a `detail` sentence (what it is, what it does, why it is shaped that way) and a short `fact` callout. Step A turns that into a teardown story:

| # | Role | What the viewer sees |
|---|---|---|
| 1 | `hook` | Kinetic word-by-word title, slow push-in on the whole mechanism already moving |
| 2 | `disassemble` | Spring-driven **exploded view**; every part flies apart and gets a draw-on leader line + label |
| 3…N+2 | `part_focus` × N | One scene **per part**: the machine stays exploded, the focused part lifts forward at full strength while everything else is ghosted, the camera drifts toward it, a `PART i OF N` meter + label + fact pill appear, and the narration explains that part |
| N+3 | `reassemble` | Parts **fly back together** in the first ~1.6 s, then the mechanism runs with highlighted part, motion arrows and callouts |
| N+4 | `section` | **X-ray cross-section wipe** (hatched translucent parts), stat badge (e.g. `10:1 compression`) |
| N+5 | `payoff` | Principle strip, "Same idea in…" chips, rotating CTA end card |

Scene durations are proportional to narration length (`target_duration_sec` ≈ 95 s total, QC range 70–130 s).

Mechanism time is continuous across cuts (`t = scene_start + local`), so gears never "reset" between scenes; SFX cues from the bank trigger both a camera hit-shake in the renderer and Foley in the final mix.

---

## 2. Mechanism Motion-Graphics Engine

- [`mechanismCore.ts`](scripts/remotion_explainer/src/mechanismCore.ts) — palettes (`amber`, `cyan`, `mint`, `rose`), part registration with explode offsets + highlight glow, gears, springs, rods, arrows, hatching, flow particles.
- [`mechanismRigsA/B/C.ts`](scripts/remotion_explainer/src/mechanismRigs.ts) — 18 analytic rigs: `gear_train`, `belt_drive`, `rack_pinion`, `escapement`, `ratchet`, `cam_follower`, `four_stroke`, `crank_slider`, `hydraulic`, `pulley`, `lever`, `fourbar`, `screw`, `pin_tumbler`, `zipper`, `spring_latch`, `siphon`, `turbine` (each with bank-selected `mode`s such as `can_opener`, `corkscrew`, `elevator`, `jet`).
- [`MechanismScene.tsx`](scripts/remotion_explainer/src/MechanismScene.tsx) — blueprint-grid stage, **auto-fit camera** (each rig is measured once on an offscreen canvas and framed to the stage), role-based camera moves, callout layout that never covers its own part, word-highlight captions, progress bar and watermark.
- [`scripts/mechanism_pipeline.py`](scripts/mechanism_pipeline.py) — Step C shot builder (`build_mechanism_shots`) and Step D runner (`run_mechanism_pipeline`: full-res Remotion renders, frame-locked to each scene WAV, captions, underscore + SFX, thumbnail, QC, originality, metadata).

Preview any scene locally:

```bash
node scripts/remotion_explainer/render_scene.mjs --shot-json shots/<video_id>/shots.json --out-mp4 /tmp/scene.mp4  # or a single shot object
```

---

## 2b. Legacy: How the Physics & Line-by-Line Comedy Engine Works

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
│   ├── mechanism_pipeline.py                  # ACTIVE: mechanism Step C shot builder + Step D render/QC runner
│   ├── run_pipeline.py                        # Local end-to-end wrapper (Step 0 -> A -> B -> C -> D)
│   ├── verify_pipeline.py                     # End-to-end guardrail & audit runner
│   ├── visual_director.py                     # Legacy dynamic explainer blueprint director
│   ├── step_e_assemble.py · video_editor.py   # Legacy transition/beat-sync assembly utilities
│   ├── blender_explainer.py · blender_2d_animation.py · unreal_2d_animation.py  # Fallback/legacy backends
│   └── remotion_explainer/
│       ├── package.json                       # Remotion 4, React 18, Three.js, animejs v5, motion v15
│       ├── render_scene.mjs                   # CLI renderer forwarding shot JSON & comedyBlueprint
│       └── src/
│           ├── ExplainerComposition.tsx       # Routes mechanism -> fable -> comedyBlueprint -> explainer/3D scenes
│           ├── MechanismScene.tsx             # ACTIVE: mechanism motion-graphics stage (auto-fit camera, callouts)
│           ├── mechanismCore.ts · mechanismRigsA/B/C.ts · mechanismRigs.ts  # 18 parametric mechanism rigs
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

## 7. Cross-Machine Setup & Usage (Linux, macOS, Windows)

### Check Your Machine First
```bash
python3 scripts/doctor.py --pack mechanics_of_everything
```
`doctor.py` checks Python packages, Node/Remotion `node_modules`, FFmpeg (`libx264`, `aac`, `rubberband`, `subtitles`), Kokoro v1.0 model files, Rhubarb Lip Sync, optional Blender/Xvfb (only needed for `fable_twist_50s`), disk space, and prints exact install commands for your OS.

### Install Dependencies
```bash
# 1. System packages:
# Ubuntu / Debian:
sudo apt-get update && sudo apt-get install -y ffmpeg xvfb libgl1-mesa-dri libegl1 libxi6 libxrender1 fonts-noto-core
# macOS (Homebrew):
brew install node@22 python@3.12 ffmpeg
# Windows (Winget):
winget install OpenJS.NodeJS.LTS Python.Python.3.12 Gyan.FFmpeg

# 2. Python packages (shared with GitHub Actions via requirements.txt)
python3 -m pip install -r requirements.txt

# 3. Remotion renderer dependencies
npm install --prefix scripts/remotion_explainer

# 4. Download Kokoro v1.0 TTS weights (~/.cache/kokoro-onnx/)
mkdir -p "$HOME/.cache/kokoro-onnx"
curl -fL -o "$HOME/.cache/kokoro-onnx/kokoro-v1.0.onnx" \
  https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl -fL -o "$HOME/.cache/kokoro-onnx/voices-v1.0.bin" \
  https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin

# 5. Optional: OS-matched Rhubarb Lip Sync v1.14.0 (Linux, macOS, or Windows)
python3 scripts/lipsync_rhubarb.py --install

# 6. Optional: Blender (only required for fable_twist_50s or legacy Blender GP pack)
# Ubuntu: sudo apt-get install -y blender | macOS: brew install --cask blender | Windows: winget install BlenderFoundation.Blender
```

> **Cross-OS runtime overrides:** Set `REMOTION_GL=swangle|angle|swiftshader` (defaults to `swangle` on Linux, `angle` on macOS/Windows), `REMOTION_CONCURRENCY=<n>` (defaults to `min(4, cpu_count)`), `REMOTION_CHROME_PATH=/path/to/chrome`, or `KOKORO_MODEL_PATH` / `KOKORO_VOICES_PATH`.

### Run the Full Pipeline (Recommended)
```bash
# Runs Step 0 -> Step A -> Step B -> Step C -> (Step C.5 if needed) -> Step D using channel-config.json defaults:
python3 scripts/run_pipeline.py --niche-pack mechanics_of_everything --offline

# Or run another pack:
python3 scripts/run_pipeline.py --niche-pack fable_twist_50s --duration 50 --offline
python3 scripts/run_pipeline.py --niche-pack daily_life_comedy --lang hinglish --offline
```

### Run Steps Manually (Steps A → D)
```bash
# Step A: Draft & verify teardown script (picks next unused mechanism from the bank; --topic / --category optional)
node scripts/step_a_draft_verify.mjs --niche-pack mechanics_of_everything --style-profile mechanism_motion --duration 95

# Step B: Synthesize Kokoro voiceover & faster-whisper word timestamps
python3 scripts/step_b_voiceover.py --video-id <video_id> --niche-pack mechanics_of_everything --voice am_michael

# Step C: Build the teardown mechanism shot plan (hook / disassemble / part_focus×N / reassemble / section / payoff)
python3 scripts/step_c_shots.py --video-id <video_id> --niche-pack mechanics_of_everything --style-profile mechanism_motion --aspect 9:16

# Step C.5 is a no-op for mechanics_of_everything (writes empty physics tracks)
node scripts/physics_bake.mjs --video-id <video_id> --niche-pack mechanics_of_everything

# Step D: Render every scene with the Remotion mechanism engine, grade, captions, music + SFX, -14 LUFS, QC
python3 scripts/step_d_render_qc.py --video-id <video_id> --niche-pack mechanics_of_everything --style-profile mechanism_motion --aspect 9:16

# Optional: Publish after QC passes (requires YouTube OAuth env vars)
python3 scripts/upload-youtube.py --metadata-json renders/<video_id>/metadata.json --privacy public
```

> Add `--skip-media-api` to Step D or `--offline` to Step C to run fully deterministically without calling external APIs. `render_scene.mjs` caches its webpack bundle in your OS temp directory (`os.tmpdir()/remotion_explainer_bundle`) and invalidates it automatically whenever `src/` or `package.json` changes.

### Preview a Single Remotion Scene
```bash
node scripts/remotion_explainer/render_scene.mjs \
  --shot-json /path/to/scene_spec.json \
  --out-mp4 ./preview.mp4
```

### Verify Pipeline Checks
```bash
python3 scripts/doctor.py
python3 -m py_compile scripts/platform_utils.py scripts/doctor.py scripts/mechanism_pipeline.py scripts/step_c_shots.py scripts/step_d_render_qc.py scripts/growth_seo.py scripts/run_pipeline.py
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
