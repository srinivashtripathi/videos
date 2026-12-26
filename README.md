# Chronicle & Cosmos — Automated Photorealistic Documentary Pipeline

An end-to-end, fact-verified, photorealistic documentary video production pipeline supporting `16:9` (1920x1080) long-form documentaries and `9:16` (1080x1920) vertical shorts across 6 curated knowledge categories, with automated QC and a mandatory human-approval gate prior to YouTube publishing.

---

## 1. Six-Niche Documentary Architecture

Configured in [`channel-config.json`](channel-config.json) and [`niches/top-niches.json`](niches/top-niches.json):

| Category ID | Label | Neutrality Guardrail | Default Aspect | Target Duration |
|---|---|---|---|---|
| `world_facts` | World Facts | Standard citation check | `16:9` (`9:16` supported) | `300s` |
| `scientific_facts` | Scientific Facts | Standard citation check | `16:9` (`9:16` supported) | `300s` |
| `space_facts` | Space Facts | Standard citation check | `16:9` (`9:16` supported) | `300s` |
| `geopolitical_facts` | Geopolitical / Political Facts | **Strict neutral & dated** | `16:9` (`9:16` supported) | `300s` |
| `world_history` | World History | **Strict neutral & dated** | `16:9` (`9:16` supported) | `300s` |
| `ancient_civilizations` | Ancient Civilizations | Standard citation check | `16:9` (`9:16` supported) | `300s` |

---

## 2. Directory Tree

```text
.
├── channel-config.json                 # Channel defaults, 6 categories, photorealism & QC policy
├── niches/
│   └── top-niches.json                 # Niche definitions, search queries, topic seeds
├── topics/
│   └── queue.json                      # Curated & queued documentary topics keyed by video_id
├── scripts/
│   ├── run_pipeline.py                 # Strict orchestrator: Step 0 -> Step A -> Step B -> Step C -> Step D
│   ├── youtube_trend_swarm.py          # Step 0: YouTube trend scanning swarm — learns dynamic styles from viral docs
│   ├── trend_insights.json             # Learned engagement patterns + visual style cues (written by swarm)
│   ├── step_a_draft_verify.mjs         # Step A: Draft, cite & verify script + initial metadata
│   ├── step_b_voiceover.py             # Step B: Kokoro ONNX voiceover + faster-whisper alignment
│   ├── step_c_shots.py                 # Step C: Multi-angle shot planner (craft_paper scrolling / photorealistic)
│   ├── step_d_render_qc.py             # Step D: Render, grade, captions, thumbnail, QC
│   ├── scan-youtube-viral.mjs          # YouTube viral documentary radar (falls back to queue.json)
│   ├── upload-youtube.py               # QC-gated YouTube Data API v3 uploader (auto-approves on QC pass)
│   ├── verify_pipeline.py              # End-to-end verification & guardrail audit suite
│   └── {video_id}.json                 # Generated verified script + citations + character_cast
├── audio/
│   └── {video_id}/
│       ├── scene_1.wav                 # Per-scene Kokoro 24kHz PCM WAV narration
│       ├── scene_1.timestamps.json     # Per-scene word/segment alignment
│       └── timestamps.json             # Master timeline & word timings across all scenes
├── shots/
│   └── {video_id}/
│       └── shots.json                  # Photorealistic multi-angle shot specs matched to audio
├── renders/
│   └── {video_id}/
│       ├── raw/{scene_id}.mp4          # Raw rendered scene clips
│       ├── graded/{scene_id}.mp4       # Upscaled, color-graded, film-grained 24fps yuv420p clips
│       ├── captions.srt                # Synchronized documentary SRT captions
│       ├── final.mp4                   # Master H.264/AAC video with documentary underscore
│       ├── thumbnail.png               # 1280x720 photorealistic documentary thumbnail
│       ├── qc_report.json              # Automated ffprobe, blackdetect, audio & buzzword audit
│       └── metadata.json               # SEO, verification summary, QC summary & approval status
└── .github/
    └── workflows/
        └── daily-documentary.yml       # Twice-daily CI production + manual approval publish job
```

---

## 3. Strict Pipeline Execution Order (Step 0 → A → B → C → D)

Run the full pipeline using [`scripts/run_pipeline.py`](scripts/run_pipeline.py):

```bash
python3 scripts/run_pipeline.py \
  --category ancient_civilizations \
  --aspect 16:9 \
  --duration 300 \
  --style craft_paper \
  --model blender
```

Fast test run (3 scenes, 30 seconds, craft paper scrolling style):

```bash
python3 scripts/run_pipeline.py \
  --video-id sample_test_01 \
  --category space_facts \
  --topic "Voyager 1 and 2: Beyond the Heliopause" \
  --scenes 3 \
  --duration 30 \
  --aspect 16:9 \
  --skip-media-api \
  --style craft_paper \
  --model blender
```

### Step 0 — YouTube Trend Scanning Swarm ([`scripts/youtube_trend_swarm.py`](scripts/youtube_trend_swarm.py))
Before production, the swarm scans YouTube Data API v3 for trending documentary videos across the six channel categories, scores them by velocity, engagement, and dynamic style cues (camera motion, particles, atmosphere, pacing), and writes [`scripts/trend_insights.json`](scripts/trend_insights.json). The recommended topic/category flows into Step A. Falls back to `topics/queue.json` when no API key is configured.

### Step C — Multi-Angle Shot Planning ([`scripts/step_c_shots.py`](scripts/step_c_shots.py))
Step A now generates richer scenes (minimum 8, up to 14+ for long-form) each with a `visual_direction` (shot_type, camera_movement, visual_focus, lighting_mood). Step C expands **every scene into 2-3 animated shots** with different camera angles, lens focal lengths (24/35/50/85mm), and camera movements — so a 12-scene documentary produces 24-36 distinct shots/images instead of just 12.

Supports two visual styles:
- **`craft_paper`** (default): Layered cut-paper craft aesthetic with flat cardstock colors, torn paper edges, visible paper grain, handcrafted papercraft / stop-motion look, and a **scrolling camera** mode (left/right/up/down/zoom) with parallax between background / midground / foreground paper strata. Floating paper-dust particles drift between layers.
- **`photorealistic`**: Real-world photographic textures (limestone, oxidized bronze, orbital debris, parchment, rain-slicked streets) with natural skin pores, fabric weave, dust/atmosphere, and physically accurate shadows.

Each shot gets its own `visual_prompt` describing the exact frame, camera movement, lighting, and subject — suitable for image-to-video or procedural rendering.

Trend swarm insights (recommended camera techniques, atmosphere, pacing) are applied to shot motion and lighting.

### Step D — Render, Grade, Captions, Thumbnail & QC ([`scripts/step_d_render_qc.py`](scripts/step_d_render_qc.py))
Select a 2D animation backend with `--model`:

- **`blender`** (default): Blender Grease Pencil 2D animation — bright white background, flat paper cutout characters with thick black outlines, drop shadows, hand that moves pieces, floating confetti, stop-motion camera jitter. Common Craft style.
- **`unreal`**: Unreal Engine Paper2D — sprite-based flipbook animation, skeletal animation, Sequencer cinematic camera, UMG paper title strips.
- **`anima`**: RunningHub AI rh-anima-aestheticv1.0-unet text-to-video model — anime/illustration style 2B parameter UNET model for stylized animated clips (requires `RUNNINGHUB_API_KEY`).

All backends output `1920x1080` (16:9) or `1080x1920` (9:16), `fps=24`, `yuv420p`, with automated QC (ffprobe, blackdetect, volumedetect, SRT validity, thumbnail validity, photorealism audit).

### Step E — Assemble with Transitions & Beat Sync ([`scripts/step_e_assemble.py`](scripts/step_e_assemble.py))
- VideoEditor assembles all rendered clips with transitions: crossfade, wipe_left, wipe_right, slide_left, slide_right, fade, zoom.
- Beat-synchronized cuts via librosa beat detection on the voiceover audio.
- Produces `renders/{video_id}/final.mp4` and `assembly_report.json`.


## 4. Guardrails, Photorealism & Automated QC

### Fact & Neutrality Guardrails
- Scientific measurements, astronomical figures, and archaeological claims require explicit source citations (`claim`, `source`, `date_or_metric`). Uncertain numbers are flagged `verification_flag: "needs_human_review"`.
- `geopolitical_facts` and `world_history` enforce `neutrality_required: true`, require explicit dates/centuries (`neutrality_status: "neutral_dated"`), and flag loaded or partisan terminology unless neutrally attributed.
- Step B refuses to synthesize flagged scripts unless `--allow-flagged` is passed; uploads require QC pass (no human approval gate).

### Photorealism & Multi-Angle Rules
- **Zero Forbidden Buzzwords:** Prompts and metadata are audited against `3D render`, `Unreal`, `cartoon`, `CGI`, `CGI gloss`, `plastic skin`, `anime`, `stickman`, `Ghibli`, `cel-shaded` (and stylized animation equivalents).
- **Non-Repeating Camera Angles:** Consecutive shots never repeat the same `camera_angle` from: `wide establishing`, `over-the-shoulder`, `low-angle heroic`, `Dutch/high-angle overview`, `tracking dolly`, `macro/insert detail`, `rack-focus cutaway`.
- **Optical Consistency:** Focal lengths (`24mm`, `35mm`, `50mm`, `85mm`) govern depth-of-field blur, parallax motion, and lighting color temperature.

### Automated QC Checks (`qc_report.json`)
- `ffprobe` resolution, aspect ratio, `fps=24`, and `yuv420p` verification on all graded clips and `final.mp4`.
- `ffmpeg blackdetect` scan flagging/failing black frames across graded clips and `final.mp4`.
- Frame-accurate duration alignment against `audio/{video_id}/timestamps.json`.
- Audio stream & `volumedetect` audibility verification on `final.mp4`.
- SRT cue validity, `1280x720` PNG thumbnail validity, and prompt photorealism compliance audit.

---

## 5. Auto-Approval & Publishing (No Human Approval Required)

The pipeline follows the swarm pattern: the QualityReviewer auto-approves when automated QC passes
and hands off directly to the Publisher. **QC pass is the sole upload criterion** — no human review is required.

After Step D completes, if `qc_report.json` reports `passed: true`, `metadata.json` is automatically marked
`approval_status: "approved"` and `ready_for_upload: true`, and the video is uploaded to YouTube:

```bash
# Upload via QC-gated publisher (runs directly after QC pass, no human review)
python3 scripts/upload-youtube.py --metadata-json renders/<video_id>/metadata.json
```

In GitHub Actions ([`.github/workflows/daily-documentary.yml`](.github/workflows/daily-documentary.yml)):
- Scheduled runs (`0 5,17 * * *` UTC) produce Steps A–D, auto-approve on QC pass, and **upload directly to YouTube**.
- Upload only skips when QC fails or YouTube OAuth secrets are not configured.

---

## 6. Verification Suite

Run the end-to-end audit script:

```bash
python3 scripts/verify_pipeline.py --run-e2e --scenes 3 --duration 30
```
