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
│   ├── run_pipeline.py                 # Strict orchestrator: Step A -> Step B -> Step C -> Step D
│   ├── step_a_draft_verify.mjs         # Step A: Draft, cite & verify script + initial metadata
│   ├── step_b_voiceover.py             # Step B: Kokoro ONNX voiceover + faster-whisper alignment
│   ├── step_c_shots.py                 # Step C: Multi-angle photorealistic shot planner
│   ├── step_d_render_qc.py             # Step D: Render, grade, captions, thumbnail, QC
│   ├── scan-youtube-viral.mjs          # YouTube viral documentary radar (falls back to queue.json)
│   ├── upload-youtube.py               # Approval-gated YouTube Data API v3 uploader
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

## 3. Strict Pipeline Execution Order (Step A → B → C → D)

Run the full pipeline using [`scripts/run_pipeline.py`](scripts/run_pipeline.py):

```bash
python3 scripts/run_pipeline.py \
  --category ancient_civilizations \
  --aspect 16:9 \
  --duration 300
```

Fast test run (3 scenes, 30 seconds):

```bash
python3 scripts/run_pipeline.py \
  --video-id sample_test_01 \
  --category space_facts \
  --topic "Voyager 1 and 2: Beyond the Heliopause" \
  --scenes 3 \
  --duration 30 \
  --aspect 16:9 \
  --skip-media-api
```

### Step-by-Step Breakdown

1. **Step A — Draft & Fact Verification** ([`scripts/step_a_draft_verify.mjs`](scripts/step_a_draft_verify.mjs))
   - Pulls from `topics/queue.json` (or `--topic` / `--category`), generates multi-scene documentary narration (`scene_1` .. `scene_N`), character cast, and citations using `QWEN35B_API_KEY` (NVIDIA NIM) with deterministic factual fallback when offline.
   - Writes `scripts/{video_id}.json` and initial `renders/{video_id}/metadata.json` (`approval_status: "pending_human_approval"`, `ready_for_upload: false`).
2. **Step B — Voiceover & Word Alignment** ([`scripts/step_b_voiceover.py`](scripts/step_b_voiceover.py))
   - Checks `verification_summary.requires_human_review`. **Halts cleanly (exit code 2)** if any scene is flagged unless `--allow-flagged` is explicitly provided.
   - Synthesizes `audio/{video_id}/{scene_id}.wav` via `kokoro-onnx`, measures exact durations via `soundfile` + `ffprobe`, and aligns word timestamps via `faster-whisper` into `audio/{video_id}/timestamps.json`.
3. **Step C — Multi-Angle Photorealistic Shot Planner** ([`scripts/step_c_shots.py`](scripts/step_c_shots.py))
   - Produces `shots/{video_id}/shots.json` matched to exact `duration_sec` from `timestamps.json` via `QWEN35B_API_KEY` or deterministic director fallback.
4. **Step D — Render, Grade, Captions, Thumbnail & QC** ([`scripts/step_d_render_qc.py`](scripts/step_d_render_qc.py))
   - Renders `renders/{video_id}/raw/{scene_id}.mp4` via:
     1. `MEDIA_TOOL_CMD` (if configured in env, receiving shot JSON), else
     2. `HF_TOKEN` (`huggingface_hub.InferenceClient` with strict photorealistic prompt & negative exclusions), else
     3. Offline high-detail procedural cinema documentary renderer (real-world textures: limestone ashlar masonry, oxidized bronze patina, orbital debris & starfields, archival parchment chambers, rain-slicked street reflections, optical lab instrumentation).
   - Upscales & grades every clip into `renders/{video_id}/graded/{scene_id}.mp4` (`1920x1080` for `16:9` or `1080x1920` for `9:16`, `fps=24`, `yuv420p`, subtle film grain, documentary grade).
   - Builds `renders/{video_id}/captions.srt`, mixes narration with subtle D-Dorian documentary underscore into `renders/{video_id}/final.mp4` (with optional `--burn-captions`), and generates `renders/{video_id}/thumbnail.png` (`1280x720`).
   - Runs automated QC into `renders/{video_id}/qc_report.json` and updates `renders/{video_id}/metadata.json` while strictly enforcing `approval_status: "pending_human_approval"` and `published: false`.

---

## 4. Guardrails, Photorealism & Automated QC

### Fact & Neutrality Guardrails
- Scientific measurements, astronomical figures, and archaeological claims require explicit source citations (`claim`, `source`, `date_or_metric`). Uncertain numbers are flagged `verification_flag: "needs_human_review"`.
- `geopolitical_facts` and `world_history` enforce `neutrality_required: true`, require explicit dates/centuries (`neutrality_status: "neutral_dated"`), and flag loaded or partisan terminology unless neutrally attributed.
- Step B refuses to synthesize flagged scripts unless `--allow-flagged` is passed; `upload-youtube.py` refuses to publish flagged scripts unless `--human-approved-flagged` is explicitly passed.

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

## 5. Human Approval Gate & Publishing

Automated runs (`run_pipeline.py` and scheduled GitHub Actions) **NEVER auto-publish**. After inspecting `renders/{video_id}/final.mp4`, `captions.srt`, `thumbnail.png`, `qc_report.json`, and `scripts/{video_id}.json`:

```bash
# 1. Explicitly approve in metadata.json after human review
python3 -c 'import json, pathlib; p=pathlib.Path("renders/<video_id>/metadata.json"); d=json.loads(p.read_text()); d["approval_status"]="approved"; d["ready_for_upload"]=True; p.write_text(json.dumps(d, indent=2)+"\n")'

# 2. Upload via approval-gated publisher (add --human-approved-flagged if requires_human_review is true)
python3 scripts/upload-youtube.py --metadata-json renders/<video_id>/metadata.json
```

In GitHub Actions ([`.github/workflows/daily-documentary.yml`](.github/workflows/daily-documentary.yml)):
- Scheduled runs (`0 5,17 * * *` UTC) produce Steps A–D, upload artifacts, commit JSON/SRT/PNG metadata, and **pause**.
- Publishing requires a manual `workflow_dispatch` with `approve_video_id` (and `artifact_run_id` if publishing from a CI artifact).

---

## 6. Verification Suite

Run the end-to-end audit script:

```bash
python3 scripts/verify_pipeline.py --run-e2e --scenes 3 --duration 30
```
