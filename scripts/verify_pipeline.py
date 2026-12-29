#!/usr/bin/env python3
"""
End-to-end verification and audit suite for the Photorealistic Documentary Video Pipeline.

Audits:
  1. Static repository configuration, 6-niche migration, queue schema, .gitignore, README.md,
     GitHub Actions workflow, and syntax compilation of all .py and .mjs pipeline scripts.
  2. Directory & file structure keyed by video_id / scene_id across scripts/, audio/, shots/, renders/.
  3. Fact & neutrality guardrails (citations, verification_flag, dated neutral geopolitical/history
     claims, and halt behavior on flagged claims in Step B and run_pipeline.py unless overridden).
  4. Photorealism & multi-angle visual rules (zero forbidden buzzwords, no consecutive duplicate
     camera_angle, lens/lighting/cast/environment/motion/duration alignment with timestamps.json).
  5. Execution order (Step A -> B -> C -> D), ffprobe/blackdetect/volumedetect metrics on raw,
     graded, and final.mp4, captions.srt & thumbnail.png validity, and upload-youtube.py gate checks.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import soundfile as sf
import yaml
from PIL import Image

ALLOWED_CATEGORIES = {
    "world_facts",
    "scientific_facts",
    "space_facts",
    "geopolitical_facts",
    "world_history",
    "ancient_civilizations",
}

FORBIDDEN_BUZZWORD_PATTERNS = [
    ("3D render", re.compile(r"\b3d[-\s]*render(?:ing|ed|s)?\b", re.IGNORECASE)),
    ("Unreal", re.compile(r"\bunreal\b", re.IGNORECASE)),
    ("cartoon", re.compile(r"\bcartoons?\b", re.IGNORECASE)),
    ("CGI gloss", re.compile(r"\bcgi\s*gloss\b", re.IGNORECASE)),
    ("CGI", re.compile(r"\bcgi\b", re.IGNORECASE)),
    ("plastic skin", re.compile(r"\bplastic\s*skin\b", re.IGNORECASE)),
    ("anime", re.compile(r"\banime\b", re.IGNORECASE)),
    ("stickman", re.compile(r"\bstick[-\s]?(?:man|men|figure|figures)\b", re.IGNORECASE)),
    ("Ghibli", re.compile(r"\bghibli\b", re.IGNORECASE)),
    ("cel-shaded", re.compile(r"\bcel[-\s]*shad(?:ed|ing)\b", re.IGNORECASE)),
]

LEGACY_CHANNEL_TERM_PATTERNS = [
    re.compile(r"\bstickman\b", re.IGNORECASE),
    re.compile(r"\bghibli\b", re.IGNORECASE),
    re.compile(r"\ba8\b", re.IGNORECASE),
]

PARTISAN_LOADED_PATTERNS = [
    re.compile(r"\bevil\b", re.IGNORECASE),
    re.compile(r"\bcorrupt\s+regime\b", re.IGNORECASE),
    re.compile(r"\bheroic\s+triumph\b", re.IGNORECASE),
    re.compile(r"\bbarbaric\b", re.IGNORECASE),
    re.compile(r"\bglorious\s+victory\b", re.IGNORECASE),
    re.compile(r"\brogue\s+state\b", re.IGNORECASE),
    re.compile(r"\bvillain(?:s|ous)?\b", re.IGNORECASE),
]

SRT_TIME_RE = re.compile(r"^(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2}),(\d{3})$")
YEAR_OR_DATE_RE = re.compile(r"\b(?:\d{4}|\d{1,2}(?:st|nd|rd|th)\s+century|BCE|CE|AD|BC)\b", re.IGNORECASE)


@dataclass
class CheckResult:
    name: str
    passed: bool
    details: str = ""
    owner: str = ""


@dataclass
class AuditReport:
    checks: list[CheckResult] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)

    def add(self, name: str, passed: bool, details: str = "", owner: str = "") -> None:
        self.checks.append(CheckResult(name=name, passed=passed, details=details, owner=owner))

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks)

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "total_checks": len(self.checks),
            "passed_count": sum(1 for c in self.checks if c.passed),
            "failed_count": sum(1 for c in self.checks if not c.passed),
            "checks": [
                {
                    "name": c.name,
                    "passed": c.passed,
                    "details": c.details,
                    "owner": c.owner,
                }
                for c in self.checks
            ],
            "metrics": self.metrics,
        }


def run_cmd(
    cmd: list[str],
    cwd: Path,
    env: dict[str, str] | None = None,
    timeout: int = 300,
) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        env=merged_env,
        text=True,
        capture_output=True,
        timeout=timeout,
    )


def ffprobe_media(path: Path) -> dict[str, Any]:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v", "quiet",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(path),
        ],
        text=True,
        capture_output=True,
        check=True,
    )
    return json.loads(proc.stdout)


def parse_fps(rate_str: str | None) -> float:
    if not rate_str or rate_str == "0/0":
        return 0.0
    if "/" in rate_str:
        num, den = rate_str.split("/", 1)
        d = float(den)
        return float(num) / d if d else 0.0
    return float(rate_str)


def detect_black_frames(video_path: Path) -> list[dict[str, float]]:
    proc = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-i", str(video_path),
            "-vf", "blackdetect=d=0.25:pix_th=0.10",
            "-an",
            "-f", "null",
            "-",
        ],
        text=True,
        capture_output=True,
    )
    detections: list[dict[str, float]] = []
    for line in proc.stderr.splitlines():
        if "blackdetect" in line and "black_duration:" in line:
            m_start = re.search(r"black_start:([0-9.]+)", line)
            m_end = re.search(r"black_end:([0-9.]+)", line)
            m_dur = re.search(r"black_duration:([0-9.]+)", line)
            if m_start and m_end and m_dur:
                detections.append({
                    "start": float(m_start.group(1)),
                    "end": float(m_end.group(1)),
                    "duration": float(m_dur.group(1)),
                })
    return detections


def detect_audio_volume(media_path: Path) -> dict[str, Any]:
    proc = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-i", str(media_path),
            "-vn",
            "-af", "volumedetect",
            "-f", "null",
            "-",
        ],
        text=True,
        capture_output=True,
    )
    m_mean = re.search(r"mean_volume:\s*([-0-9.]+)\s*dB", proc.stderr)
    m_max = re.search(r"max_volume:\s*([-0-9.]+)\s*dB", proc.stderr)
    mean_db = float(m_mean.group(1)) if m_mean else -99.0
    max_db = float(m_max.group(1)) if m_max else -99.0
    return {
        "mean_volume_db": mean_db,
        "max_volume_db": max_db,
        "audible": mean_db > -60.0 and max_db > -40.0,
    }


def find_forbidden_buzzwords(text: str) -> list[str]:
    hits: list[str] = []
    for label, pattern in FORBIDDEN_BUZZWORD_PATTERNS:
        if pattern.search(text):
            hits.append(label)
    return hits


def srt_time_to_sec(h: str, m: str, s: str, ms: str) -> float:
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def audit_static_repo(repo: Path, report: AuditReport) -> None:
    # 1. channel-config.json
    cfg_path = repo / "channel-config.json"
    if not cfg_path.exists():
        report.add("static.channel_config_exists", False, "Missing channel-config.json", "niche-planner")
    else:
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            cfg_raw = json.dumps(cfg)
            cfg_text = cfg_raw.lower()
            has_stickman = any(p.search(cfg_raw) for p in LEGACY_CHANNEL_TERM_PATTERNS)
            cats = set()
            for key in ("categories", "niches", "allowedCategories"):
                val = cfg.get(key)
                if isinstance(val, list):
                    for item in val:
                        if isinstance(item, str):
                            cats.add(item)
                        elif isinstance(item, dict) and "id" in item:
                            cats.add(item["id"])
                        elif isinstance(item, dict) and "category" in item:
                            cats.add(item["category"])
                elif isinstance(val, dict):
                    cats.update(val.keys())
            cats_ok = cats == ALLOWED_CATEGORIES
            has_approval = "approval" in cfg_text or "human" in cfg_text
            has_kokoro = "kokoro" in cfg_text and "faster-whisper" in cfg_text
            has_ratios = "16:9" in cfg_raw and "9:16" in cfg_raw
            ok = (not has_stickman) and cats_ok and has_approval and has_kokoro and has_ratios
            report.add(
                "static.channel_config",
                ok,
                f"cats={sorted(cats)}, has_legacy_terms={has_stickman}, approval={has_approval}, kokoro_whisper={has_kokoro}, ratios_16_9_and_9_16={has_ratios}",
                "niche-planner",
            )
        except Exception as exc:
            report.add("static.channel_config", False, f"Invalid JSON: {exc}", "niche-planner")

    # 2. niches/top-niches.json
    niches_path = repo / "niches" / "top-niches.json"
    if not niches_path.exists():
        report.add("static.top_niches_exists", False, "Missing niches/top-niches.json", "niche-planner")
    else:
        try:
            niches_data = json.loads(niches_path.read_text(encoding="utf-8"))
            items = niches_data if isinstance(niches_data, list) else niches_data.get("niches") or niches_data.get("categories") or []
            found_ids = set()
            for item in items:
                if isinstance(item, dict):
                    cid = item.get("id") or item.get("category") or item.get("slug") or item.get("key")
                    if cid:
                        found_ids.add(cid)
                elif isinstance(item, str):
                    found_ids.add(item)
            ok = found_ids == ALLOWED_CATEGORIES and len(items) == 6
            report.add(
                "static.top_niches",
                ok,
                f"found_categories={sorted(found_ids)} (expected {sorted(ALLOWED_CATEGORIES)})",
                "niche-planner",
            )
        except Exception as exc:
            report.add("static.top_niches", False, f"Invalid JSON: {exc}", "niche-planner")

    # 3. topics/queue.json
    queue_path = repo / "topics" / "queue.json"
    if not queue_path.exists():
        report.add("static.topics_queue_exists", False, "Missing topics/queue.json", "niche-planner")
    else:
        try:
            q = json.loads(queue_path.read_text(encoding="utf-8"))
            topics = q.get("topics")
            if not isinstance(topics, list) or len(topics) < 12:
                report.add(
                    "static.topics_queue",
                    False,
                    f"Expected topics list with >=12 items, got {type(topics).__name__} len={len(topics) if isinstance(topics, list) else 0}",
                    "niche-planner",
                )
            else:
                cat_counts: dict[str, int] = {c: 0 for c in ALLOWED_CATEGORIES}
                bad_entries: list[str] = []
                seen_ids: set[str] = set()
                required_fields = {"video_id", "topic", "category", "hook", "source_notes", "status", "target_duration_sec"}
                for idx, entry in enumerate(topics):
                    if not isinstance(entry, dict):
                        bad_entries.append(f"idx {idx} not dict")
                        continue
                    missing = required_fields - set(entry.keys())
                    if missing:
                        bad_entries.append(f"idx {idx} missing {sorted(missing)}")
                    cat = entry.get("category")
                    if cat not in ALLOWED_CATEGORIES:
                        bad_entries.append(f"idx {idx} invalid category {cat}")
                    else:
                        cat_counts[cat] += 1
                    vid = entry.get("video_id")
                    if not isinstance(vid, str) or not vid.strip() or vid in seen_ids:
                        bad_entries.append(f"idx {idx} invalid/duplicate video_id={vid}")
                    else:
                        seen_ids.add(vid)
                min_per_cat = min(cat_counts.values()) if cat_counts else 0
                ok = (not bad_entries) and min_per_cat >= 2
                report.add(
                    "static.topics_queue",
                    ok,
                    f"count={len(topics)}, cat_counts={cat_counts}, errors={bad_entries[:5]}",
                    "niche-planner",
                )
        except Exception as exc:
            report.add("static.topics_queue", False, f"Invalid JSON: {exc}", "niche-planner")

    # 4. Workflows
    old_wf = repo / ".github" / "workflows" / "daily-a8-video.yml"
    new_wf = repo / ".github" / "workflows" / "daily-documentary.yml"
    report.add(
        "static.old_workflow_removed",
        not old_wf.exists(),
        "daily-a8-video.yml removed" if not old_wf.exists() else "daily-a8-video.yml still exists",
        "render-and-qc",
    )
    if not new_wf.exists():
        report.add("static.new_workflow", False, "Missing .github/workflows/daily-documentary.yml", "render-and-qc")
    else:
        try:
            wf_raw = new_wf.read_text(encoding="utf-8")
            wf = yaml.safe_load(wf_raw)
            on_block = wf.get("on", wf.get(True, {}))
            sched = on_block.get("schedule", []) if isinstance(on_block, dict) else []
            crons = [s.get("cron") for s in sched if isinstance(s, dict)]
            has_cron = "0 5,17 * * *" in crons
            has_dispatch = isinstance(on_block, dict) and "workflow_dispatch" in on_block
            has_steps = all(s in wf_raw for s in ["step_a_draft_verify", "step_b_voiceover", "step_c_shots", "step_d_render_qc"])
            has_approval_gate = ("approve_video_id" in wf_raw) and ("upload-youtube.py" in wf_raw)
            # Ensure produce job never runs upload-youtube.py
            jobs = wf.get("jobs", {})
            produce_job_raw = yaml.safe_dump(jobs.get("produce-documentary", {}))
            auto_upload_in_produce = "upload-youtube.py" in produce_job_raw
            ok = has_cron and has_dispatch and has_steps and has_approval_gate and (not auto_upload_in_produce)
            report.add(
                "static.new_workflow",
                ok,
                f"crons={crons}, dispatch={has_dispatch}, all_steps={has_steps}, approval_gate={has_approval_gate}, no_auto_upload={not auto_upload_in_produce}",
                "render-and-qc",
            )
        except Exception as exc:
            report.add("static.new_workflow", False, f"Invalid YAML: {exc}", "render-and-qc")

    # 5. .gitignore & README.md
    gi_path = repo / ".gitignore"
    if gi_path.exists():
        gi_text = gi_path.read_text(encoding="utf-8")
        has_media_ignores = all(pat in gi_text for pat in ["audio/*/*.wav", "renders/*/raw/", "renders/*/graded/", "renders/*/*.mp4"])
        report.add("static.gitignore", has_media_ignores, ".gitignore covers raw/graded/wav/mp4 heavy binaries", "render-and-qc")
    else:
        report.add("static.gitignore", False, "Missing .gitignore", "render-and-qc")

    readme_path = repo / "README.md"
    if readme_path.exists():
        rm_text = readme_path.read_text(encoding="utf-8")
        has_cats = all(c in rm_text for c in ALLOWED_CATEGORIES)
        has_steps = all(s in rm_text for s in ["step_a_draft_verify", "step_b_voiceover", "step_c_shots", "step_d_render_qc", "upload-youtube.py"])
        report.add("static.readme", has_cats and has_steps, f"all_categories={has_cats}, all_steps={has_steps}", "render-and-qc")
    else:
        report.add("static.readme", False, "Missing README.md", "render-and-qc")

    # 6. Script existence & syntax checks
    py_scripts = [
        ("scripts/step_b_voiceover.py", "voice-and-shots"),
        ("scripts/step_c_shots.py", "voice-and-shots"),
        ("scripts/step_d_render_qc.py", "render-and-qc"),
        ("scripts/run_pipeline.py", "render-and-qc"),
        ("scripts/upload-youtube.py", "render-and-qc"),
    ]
    for rel, owner in py_scripts:
        p = repo / rel
        if not p.exists():
            report.add(f"static.syntax.{rel}", False, "File missing", owner)
            continue
        proc = run_cmd([sys.executable, "-m", "py_compile", str(p)], cwd=repo)
        report.add(
            f"static.syntax.{rel}",
            proc.returncode == 0,
            "py_compile OK" if proc.returncode == 0 else proc.stderr.strip(),
            owner,
        )

    mjs_scripts = [
        ("scripts/scan-youtube-viral.mjs", "niche-planner"),
        ("scripts/step_a_draft_verify.mjs", "niche-planner"),
    ]
    for rel, owner in mjs_scripts:
        p = repo / rel
        if not p.exists():
            report.add(f"static.syntax.{rel}", False, "File missing", owner)
            continue
        proc = run_cmd(["node", "--check", str(p)], cwd=repo)
        report.add(
            f"static.syntax.{rel}",
            proc.returncode == 0,
            "node --check OK" if proc.returncode == 0 else proc.stderr.strip(),
            owner,
        )

    # 7. scan-youtube-viral.mjs offline fallback check (with --no-report so repo stays clean)
    scan_script = repo / "scripts" / "scan-youtube-viral.mjs"
    if scan_script.exists():
        env_no_yt = {k: v for k, v in os.environ.items() if k != "YOUTUBE_API_KEY"}
        env_no_yt["YOUTUBE_API_KEY"] = ""
        proc = subprocess.run(
            ["node", str(scan_script), "--no-report"],
            cwd=str(repo),
            env=env_no_yt,
            text=True,
            capture_output=True,
            timeout=60,
        )
        out = proc.stdout + "\n" + proc.stderr
        try:
            parsed_scan = json.loads(proc.stdout)
            cats_scanned = set(parsed_scan.get("categoriesScanned") or [])
            ok = proc.returncode == 0 and cats_scanned == ALLOWED_CATEGORIES and len(parsed_scan.get("top10") or []) > 0
            detail = f"mode={parsed_scan.get('mode')}, top10={len(parsed_scan.get('top10') or [])}, selected={parsed_scan.get('selectedVideoId')}"
        except Exception as exc:
            ok = False
            detail = f"rc={proc.returncode}, parse_err={exc}, raw={out.strip()[:200]}"
        report.add("static.scan_youtube_viral_fallback", ok, detail, "niche-planner")


def audit_video_artifacts(
    repo: Path,
    video_id: str,
    expected_aspect: str,
    report: AuditReport,
) -> None:
    script_path = repo / "scripts" / f"{video_id}.json"
    audio_dir = repo / "audio" / video_id
    timestamps_path = audio_dir / "timestamps.json"
    shots_path = repo / "shots" / video_id / "shots.json"
    renders_dir = repo / "renders" / video_id
    metadata_path = renders_dir / "metadata.json"
    qc_path = renders_dir / "qc_report.json"
    captions_path = renders_dir / "captions.srt"
    thumb_path = renders_dir / "thumbnail.png"
    final_path = renders_dir / "final.mp4"

    # ---- Step A artifact: scripts/{video_id}.json ----
    if not script_path.exists():
        report.add(f"video.{video_id}.script_exists", False, f"Missing {script_path}", "niche-planner")
        return
    try:
        script_data = json.loads(script_path.read_text(encoding="utf-8"))
    except Exception as exc:
        report.add(f"video.{video_id}.script_json", False, f"Invalid JSON: {exc}", "niche-planner")
        return

    req_top = {
        "video_id",
        "topic",
        "category",
        "target_duration_sec",
        "created_at",
        "neutrality_required",
        "verification_summary",
        "character_cast",
        "scenes",
    }
    missing_top = req_top - set(script_data.keys())
    cat = script_data.get("category")
    scenes = script_data.get("scenes") or []
    vs = script_data.get("verification_summary") or {}
    cast = script_data.get("character_cast") or []

    scene_errors: list[str] = []
    verified_calc = 0
    flagged_calc = 0
    neutrality_errors: list[str] = []
    needs_neutrality = cat in {"geopolitical_facts", "world_history"}

    if needs_neutrality and script_data.get("neutrality_required") is not True:
        neutrality_errors.append(f"neutrality_required must be True for category={cat}")

    for idx, sc in enumerate(scenes, start=1):
        expected_sid = f"scene_{idx}"
        if sc.get("scene_id") != expected_sid or sc.get("scene_number") != idx:
            scene_errors.append(f"idx {idx}: scene_id={sc.get('scene_id')} scene_number={sc.get('scene_number')}")
        if not sc.get("narration") or not sc.get("title"):
            scene_errors.append(f"{expected_sid}: empty title or narration")
        cits = sc.get("citations")
        if not isinstance(cits, list) or len(cits) == 0:
            scene_errors.append(f"{expected_sid}: missing citations")
        else:
            for c_i, cit in enumerate(cits):
                if not isinstance(cit, dict) or not all(k in cit and str(cit[k]).strip() for k in ("claim", "source", "date_or_metric")):
                    scene_errors.append(f"{expected_sid}: citation {c_i} incomplete")
        vflag = sc.get("verification_flag")
        if vflag not in {"verified", "needs_human_review"}:
            scene_errors.append(f"{expected_sid}: invalid verification_flag={vflag}")
        elif vflag == "verified":
            verified_calc += 1
        else:
            flagged_calc += 1
            if not str(sc.get("review_notes", "")).strip():
                scene_errors.append(f"{expected_sid}: needs_human_review without review_notes")
        nstatus = sc.get("neutrality_status")
        if nstatus not in {"neutral_dated", "not_applicable"}:
            scene_errors.append(f"{expected_sid}: invalid neutrality_status={nstatus}")
        if needs_neutrality:
            if nstatus != "neutral_dated":
                neutrality_errors.append(f"{expected_sid}: expected neutrality_status='neutral_dated', got {nstatus}")
            combined_text = " ".join([
                str(sc.get("narration", "")),
                " ".join(str(c.get("date_or_metric", "")) for c in (cits or []) if isinstance(c, dict)),
            ])
            if not YEAR_OR_DATE_RE.search(combined_text):
                neutrality_errors.append(f"{expected_sid}: geopolitical/world_history scene lacks explicit date")
            for pat in PARTISAN_LOADED_PATTERNS:
                if pat.search(str(sc.get("narration", ""))) and vflag != "needs_human_review":
                    neutrality_errors.append(f"{expected_sid}: unflagged partisan term matching {pat.pattern}")

    vs_ok = (
        vs.get("total_scenes") == len(scenes)
        and vs.get("verified_count") == verified_calc
        and vs.get("flagged_count") == flagged_calc
        and vs.get("requires_human_review") == (flagged_calc > 0)
    )
    cast_ok = isinstance(cast, list) and len(cast) > 0 and all(
        isinstance(c, dict) and all(k in c and str(c[k]).strip() for k in ("cast_id", "role", "wardrobe", "appearance"))
        for c in cast
    )

    script_ok = (
        not missing_top
        and script_data.get("video_id") == video_id
        and cat in ALLOWED_CATEGORIES
        and len(scenes) > 0
        and not scene_errors
        and vs_ok
        and cast_ok
    )
    report.add(
        f"video.{video_id}.script_schema_and_citations",
        script_ok,
        f"missing={sorted(missing_top)}, scenes={len(scenes)}, vs_ok={vs_ok}, cast_ok={cast_ok}, errors={scene_errors[:5]}",
        "niche-planner",
    )
    report.add(
        f"video.{video_id}.neutrality_guardrails",
        len(neutrality_errors) == 0,
        "Neutrality & date checks OK" if not neutrality_errors else "; ".join(neutrality_errors[:5]),
        "niche-planner",
    )

    # ---- Step B artifact: audio/{video_id}/ ----
    if not timestamps_path.exists():
        report.add(f"video.{video_id}.audio_timestamps_exists", False, f"Missing {timestamps_path}", "voice-and-shots")
        return
    try:
        ts_data = json.loads(timestamps_path.read_text(encoding="utf-8"))
    except Exception as exc:
        report.add(f"video.{video_id}.audio_timestamps_json", False, f"Invalid JSON: {exc}", "voice-and-shots")
        return

    ts_scenes = ts_data.get("scenes") or []
    audio_errors: list[str] = []
    ts_by_scene: dict[str, dict[str, Any]] = {}
    prev_end = 0.0
    total_dur_sum = 0.0

    if ts_data.get("video_id") != video_id:
        audio_errors.append(f"timestamps video_id={ts_data.get('video_id')} != {video_id}")
    if len(ts_scenes) != len(scenes):
        audio_errors.append(f"timestamps scene count {len(ts_scenes)} != script scenes {len(scenes)}")

    for idx, sc_ts in enumerate(ts_scenes, start=1):
        sid = sc_ts.get("scene_id")
        expected_sid = f"scene_{idx}"
        if sid != expected_sid or sc_ts.get("scene_number") != idx:
            audio_errors.append(f"idx {idx}: scene_id={sid} scene_number={sc_ts.get('scene_number')}")
        ts_by_scene[str(sid)] = sc_ts

        wav_path = audio_dir / f"{sid}.wav"
        scene_ts_file = audio_dir / f"{sid}.timestamps.json"
        if not wav_path.exists():
            audio_errors.append(f"Missing {wav_path}")
        else:
            try:
                info = sf.info(str(wav_path))
                wav_dur = info.frames / float(info.samplerate)
                declared_dur = float(sc_ts.get("duration_sec", 0.0))
                if wav_dur <= 0.1 or abs(wav_dur - declared_dur) > 0.2:
                    audio_errors.append(f"{sid}.wav duration {wav_dur:.3f}s vs declared {declared_dur:.3f}s")
            except Exception as exc:
                audio_errors.append(f"{sid}.wav unreadable: {exc}")

        if not scene_ts_file.exists():
            audio_errors.append(f"Missing {scene_ts_file}")
        else:
            try:
                json.loads(scene_ts_file.read_text(encoding="utf-8"))
            except Exception as exc:
                audio_errors.append(f"{scene_ts_file} invalid JSON: {exc}")

        st = float(sc_ts.get("start_sec", -1))
        en = float(sc_ts.get("end_sec", -1))
        dur = float(sc_ts.get("duration_sec", -1))
        if st < 0 or en <= st or abs((en - st) - dur) > 0.15:
            audio_errors.append(f"{sid}: invalid timing start={st}, end={en}, dur={dur}")
        if abs(st - prev_end) > 0.15:
            audio_errors.append(f"{sid}: start_sec={st} not contiguous with prev_end={prev_end}")
        prev_end = en
        total_dur_sum += dur

        words = sc_ts.get("words")
        if not isinstance(words, list) or len(words) == 0:
            audio_errors.append(f"{sid}: missing or empty words list")

    declared_total = float(ts_data.get("total_duration_sec", 0.0))
    if abs(declared_total - total_dur_sum) > 0.25:
        audio_errors.append(f"total_duration_sec={declared_total} vs sum={total_dur_sum:.3f}")

    report.add(
        f"video.{video_id}.audio_and_timestamps",
        len(audio_errors) == 0,
        f"scenes={len(ts_scenes)}, total_duration_sec={declared_total:.2f}, errors={audio_errors[:5]}",
        "voice-and-shots",
    )

    # ---- Step C artifact: shots/{video_id}/shots.json ----
    if not shots_path.exists():
        report.add(f"video.{video_id}.shots_exists", False, f"Missing {shots_path}", "voice-and-shots")
        return
    try:
        shots_data = json.loads(shots_path.read_text(encoding="utf-8"))
    except Exception as exc:
        report.add(f"video.{video_id}.shots_json", False, f"Invalid JSON: {exc}", "voice-and-shots")
        return

    shots = shots_data.get("shots") or []
    shot_errors: list[str] = []
    buzzword_hits: list[str] = []
    angle_repeats: list[str] = []
    alignment_errors: list[str] = []

    if shots_data.get("video_id") != video_id:
        shot_errors.append(f"shots video_id={shots_data.get('video_id')} != {video_id}")
    if shots_data.get("aspect_ratio") != expected_aspect:
        shot_errors.append(f"aspect_ratio={shots_data.get('aspect_ratio')} != {expected_aspect}")
    if len(shots) < len(scenes):
        shot_errors.append(f"shots count {len(shots)} < scenes count {len(scenes)} (need >= 1 shot per scene)")

    # Verify every scene has at least one shot
    scene_ids_in_shots = {str(s.get("scene_id")) for s in shots}
    expected_scene_ids = {f"scene_{i}" for i in range(1, len(scenes) + 1)}
    missing_scenes = expected_scene_ids - scene_ids_in_shots
    if missing_scenes:
        shot_errors.append(f"scenes missing shots: {sorted(missing_scenes)}")

    prev_angle: str | None = None
    cast_ids_in_script = {str(c.get("cast_id")) for c in cast if isinstance(c, dict) and c.get("cast_id")}

    for idx, shot in enumerate(shots, start=1):
        sid = shot.get("scene_id")
        # scene_id must reference a valid scene (multiple shots may share one scene_id)
        if sid not in expected_scene_ids:
            shot_errors.append(f"idx {idx}: scene_id={sid} not in expected scenes")

        req_shot_fields = {
            "scene_id",
            "camera_angle",
            "lens_mm",
            "lighting",
            "character_cast",
            "environment",
            "motion_prompt",
            "duration_sec",
            "visual_prompt",
            "negative_constraints",
        }
        missing_sf = req_shot_fields - set(shot.keys())
        if missing_sf:
            shot_errors.append(f"{sid}: missing fields {sorted(missing_sf)}")

        angle = str(shot.get("camera_angle", "")).strip()
        if not angle:
            shot_errors.append(f"{sid}: empty camera_angle")
        elif prev_angle is not None and angle.lower() == prev_angle.lower():
            angle_repeats.append(f"{sid} repeated camera_angle '{angle}'")
        prev_angle = angle

        lens = shot.get("lens_mm")
        if not isinstance(lens, (int, float)) or not (14 <= float(lens) <= 200):
            shot_errors.append(f"{sid}: invalid lens_mm={lens}")

        for text_field in ("lighting", "environment", "motion_prompt", "visual_prompt"):
            val = str(shot.get(text_field, "")).strip()
            if not val:
                shot_errors.append(f"{sid}: empty {text_field}")
            hits = find_forbidden_buzzwords(val)
            if hits:
                buzzword_hits.append(f"{sid}.{text_field}: {hits}")

        # Audit entire shot JSON (including negative_constraints & character_cast)
        shot_json_text = json.dumps(shot)
        full_hits = find_forbidden_buzzwords(shot_json_text)
        if full_hits:
            buzzword_hits.append(f"{sid}.shots_json: {full_hits}")

        shot_cast = shot.get("character_cast")
        if not isinstance(shot_cast, list) or len(shot_cast) == 0:
            shot_errors.append(f"{sid}: empty character_cast")
        elif cast_ids_in_script:
            shot_cast_ids = {
                str(c.get("cast_id")) if isinstance(c, dict) else str(c)
                for c in shot_cast
            }
            if not shot_cast_ids.intersection(cast_ids_in_script):
                roles_in_script = {str(c.get("role", "")).lower() for c in cast if isinstance(c, dict)}
                shot_roles = {str(c.get("role", "")).lower() if isinstance(c, dict) else str(c).lower() for c in shot_cast}
                if not shot_roles.intersection(roles_in_script):
                    shot_errors.append(f"{sid}: character_cast does not align with script character_cast")

        if sid in ts_by_scene:
            ts_dur = float(ts_by_scene[sid]["duration_sec"])
            shot_dur = float(shot.get("duration_sec", -1))
            if abs(ts_dur - shot_dur) > 0.15:
                alignment_errors.append(f"{sid}: shot duration_sec={shot_dur} != timestamps={ts_dur}")

    report.add(
        f"video.{video_id}.shots_schema_and_alignment",
        len(shot_errors) == 0 and len(alignment_errors) == 0,
        f"shots={len(shots)}, schema_errors={shot_errors[:5]}, alignment_errors={alignment_errors[:5]}",
        "voice-and-shots",
    )
    report.add(
        f"video.{video_id}.photorealism_zero_buzzwords",
        len(buzzword_hits) == 0,
        "Zero forbidden buzzwords in shots.json" if not buzzword_hits else f"Hits: {buzzword_hits[:5]}",
        "voice-and-shots",
    )
    report.add(
        f"video.{video_id}.multi_angle_no_repeats",
        len(angle_repeats) == 0,
        f"Angles={[s.get('camera_angle') for s in shots]}" if not angle_repeats else f"Repeats: {angle_repeats}",
        "voice-and-shots",
    )

    # ---- Step D artifacts: renders/{video_id}/ ----
    expected_w, expected_h = (1920, 1080) if expected_aspect == "16:9" else (1080, 1920)
    clip_metrics: dict[str, Any] = {"raw": {}, "graded": {}, "final": {}}
    render_errors: list[str] = []

    # Iterate over shots (multiple per scene possible) instead of scenes
    for shot_idx, shot in enumerate(shots, start=1):
        sid = str(shot.get("scene_id", f"scene_{shot_idx}"))
        shot_num = int(shot.get("shot_number") or 1)
        total_shots = int(shot.get("total_shots_in_scene") or 1)
        shot_suffix = f"{sid}_shot{shot_num}" if total_shots > 1 else sid
        raw_clip = renders_dir / "raw" / f"{shot_suffix}.mp4"
        graded_clip = renders_dir / "graded" / f"{shot_suffix}.mp4"
        ts_dur = float(ts_by_scene.get(sid, {}).get("duration_sec", 0.0))
        shot_dur = float(shot.get("duration_sec") or round(ts_dur / max(1, total_shots), 3))

        if not raw_clip.exists():
            render_errors.append(f"Missing raw clip {raw_clip}")
        else:
            info = ffprobe_media(raw_clip)
            vstreams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
            dur = float(info.get("format", {}).get("duration", 0.0))
            if not vstreams or dur <= 0.1:
                render_errors.append(f"Raw clip {shot_suffix} missing video stream or invalid duration {dur}")
            else:
                vs0 = vstreams[0]
                clip_metrics["raw"][shot_suffix] = {
                    "width": vs0.get("width"),
                    "height": vs0.get("height"),
                    "fps": round(parse_fps(vs0.get("r_frame_rate")), 2),
                    "duration_sec": round(dur, 3),
                }
                if shot_dur and abs(dur - shot_dur) > 0.35:
                    render_errors.append(f"Raw {shot_suffix} duration {dur:.2f}s vs shot duration {shot_dur:.2f}s")

        if not graded_clip.exists():
            render_errors.append(f"Missing graded clip {graded_clip}")
        else:
            info = ffprobe_media(graded_clip)
            vstreams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
            dur = float(info.get("format", {}).get("duration", 0.0))
            if not vstreams:
                render_errors.append(f"Graded clip {shot_suffix} has no video stream")
            else:
                vs0 = vstreams[0]
                w, h = vs0.get("width"), vs0.get("height")
                pix = vs0.get("pix_fmt")
                fps = parse_fps(vs0.get("r_frame_rate"))
                blacks = detect_black_frames(graded_clip)
                black_total = sum(b["duration"] for b in blacks)
                clip_metrics["graded"][shot_suffix] = {
                    "width": w,
                    "height": h,
                    "pix_fmt": pix,
                    "fps": round(fps, 2),
                    "duration_sec": round(dur, 3),
                    "black_frames_total_sec": round(black_total, 3),
                }
                if (w, h) != (expected_w, expected_h):
                    render_errors.append(f"Graded {shot_suffix} size {w}x{h} != {expected_w}x{expected_h}")
                if pix != "yuv420p":
                    render_errors.append(f"Graded {shot_suffix} pix_fmt={pix} != yuv420p")
                if abs(fps - 24.0) > 0.5:
                    render_errors.append(f"Graded {shot_suffix} fps={fps} != 24")
                if shot_dur and abs(dur - shot_dur) > 0.35:
                    render_errors.append(f"Graded {shot_suffix} duration {dur:.2f}s vs shot duration {shot_dur:.2f}s")
                if dur > 0 and black_total > 0.5:
                    render_errors.append(f"Graded {shot_suffix} black frames detected: {black_total:.2f}s")

    # final.mp4
    if not final_path.exists():
        render_errors.append(f"Missing {final_path}")
    else:
        finfo = ffprobe_media(final_path)
        vstreams = [s for s in finfo.get("streams", []) if s.get("codec_type") == "video"]
        astreams = [s for s in finfo.get("streams", []) if s.get("codec_type") == "audio"]
        fdur = float(finfo.get("format", {}).get("duration", 0.0))
        if not vstreams or not astreams:
            render_errors.append(f"final.mp4 missing stream (video={len(vstreams)}, audio={len(astreams)})")
        else:
            vs0 = vstreams[0]
            w, h = vs0.get("width"), vs0.get("height")
            pix = vs0.get("pix_fmt")
            fps = parse_fps(vs0.get("r_frame_rate"))
            blacks = detect_black_frames(final_path)
            black_total = sum(b["duration"] for b in blacks)
            vol = detect_audio_volume(final_path)
            clip_metrics["final"] = {
                "width": w,
                "height": h,
                "pix_fmt": pix,
                "fps": round(fps, 2),
                "duration_sec": round(fdur, 3),
                "audio_codec": astreams[0].get("codec_name"),
                "audio_sample_rate": int(astreams[0].get("sample_rate", 0)),
                "video_codec": vs0.get("codec_name"),
                "size_bytes": final_path.stat().st_size,
                "black_frames_total_sec": round(black_total, 3),
                "audio_mean_volume_db": vol["mean_volume_db"],
                "audio_max_volume_db": vol["max_volume_db"],
            }
            if (w, h) != (expected_w, expected_h):
                render_errors.append(f"final.mp4 size {w}x{h} != {expected_w}x{expected_h}")
            if pix != "yuv420p":
                render_errors.append(f"final.mp4 pix_fmt={pix} != yuv420p")
            if abs(fps - 24.0) > 0.5:
                render_errors.append(f"final.mp4 fps={fps} != 24")
            if declared_total and abs(fdur - declared_total) > 0.75:
                render_errors.append(f"final.mp4 duration {fdur:.2f}s vs audio total {declared_total:.2f}s")
            if fdur > 0 and black_total > 0.5:
                render_errors.append(f"final.mp4 black frames detected: {black_total:.2f}s")
            if not vol["audible"]:
                render_errors.append(f"final.mp4 audio silent/inaudible: {vol}")

    report.metrics[video_id] = clip_metrics
    report.add(
        f"video.{video_id}.render_clips_and_final_ffprobe",
        len(render_errors) == 0,
        f"final={clip_metrics.get('final')}, errors={render_errors[:5]}",
        "render-and-qc",
    )

    # captions.srt
    srt_errors: list[str] = []
    cue_count = 0
    if not captions_path.exists():
        srt_errors.append(f"Missing {captions_path}")
    else:
        raw_srt = captions_path.read_text(encoding="utf-8").replace("\r\n", "\n").strip()
        if not raw_srt:
            srt_errors.append("captions.srt is empty")
        else:
            blocks = [b.strip() for b in re.split(r"\n\s*\n", raw_srt) if b.strip()]
            cue_count = len(blocks)
            prev_t = -1.0
            for b_idx, blk in enumerate(blocks, start=1):
                lines = blk.splitlines()
                if len(lines) < 3:
                    srt_errors.append(f"SRT block {b_idx} has <3 lines")
                    continue
                if not lines[0].strip().isdigit():
                    srt_errors.append(f"SRT block {b_idx} missing numeric index")
                m = SRT_TIME_RE.match(lines[1].strip())
                if not m:
                    srt_errors.append(f"SRT block {b_idx} invalid timing '{lines[1]}'")
                    continue
                t0 = srt_time_to_sec(*m.groups()[:4])
                t1 = srt_time_to_sec(*m.groups()[4:])
                if t1 <= t0 or t0 < prev_t - 0.05:
                    srt_errors.append(f"SRT block {b_idx} non-monotonic {t0} -> {t1}")
                prev_t = t0
                if not " ".join(lines[2:]).strip():
                    srt_errors.append(f"SRT block {b_idx} empty text")
    report.add(
        f"video.{video_id}.captions_srt",
        len(srt_errors) == 0 and cue_count > 0,
        f"valid SRT ({cue_count} cues, {captions_path.stat().st_size if captions_path.exists() else 0} bytes)" if not srt_errors else "; ".join(srt_errors[:5]),
        "render-and-qc",
    )

    # thumbnail.png
    thumb_errors: list[str] = []
    if not thumb_path.exists():
        thumb_errors.append(f"Missing {thumb_path}")
    else:
        try:
            with Image.open(thumb_path) as im:
                im.verify()
            with Image.open(thumb_path) as im2:
                w, h = im2.size
                extrema = im2.convert("RGB").getextrema()
                non_blank = any(lo < hi for lo, hi in extrema)
                if (w, h) != (1280, 720):
                    thumb_errors.append(f"Thumbnail size {w}x{h} != 1280x720")
                if not non_blank:
                    thumb_errors.append("Thumbnail image is blank/solid color")
        except Exception as exc:
            thumb_errors.append(f"Invalid PNG: {exc}")
    report.add(
        f"video.{video_id}.thumbnail_png",
        len(thumb_errors) == 0,
        "1280x720 valid non-blank PNG" if not thumb_errors else "; ".join(thumb_errors),
        "render-and-qc",
    )

    # qc_report.json & metadata.json
    if not qc_path.exists():
        report.add(f"video.{video_id}.qc_report", False, f"Missing {qc_path}", "render-and-qc")
    else:
        try:
            qc = json.loads(qc_path.read_text(encoding="utf-8"))
            qc_passed = bool(qc.get("passed") is True and qc.get("qc_passed", True) is True)
            photo_passed = bool((qc.get("photorealism_audit") or {}).get("passed") is True)
            report.add(
                f"video.{video_id}.qc_report",
                qc_passed and photo_passed,
                f"qc_passed={qc_passed}, photorealism_audit={photo_passed}, checks={qc.get('checks')}",
                "render-and-qc",
            )
            sc = qc.get("skills_coverage")
            if isinstance(sc, dict):
                cov_ok = (
                    sc.get("video_model_used") is False
                    and sc.get("claude_used") is False
                    and int(sc.get("total_discovered_skills", 0)) > 0
                    and bool(sc.get("coverage_passed", False))
                )
                report.add(
                    f"video.{video_id}.skills_coverage",
                    cov_ok,
                    f"total={sc.get('total_discovered_skills')}, applied={sc.get('skills_applied_count')}, video_model_used={sc.get('video_model_used')}, claude_used={sc.get('claude_used')}",
                    "skills-guardrail",
                )
            pt_path = repo / "shots" / video_id / "physics_track.json"
            pe_path = repo / "shots" / video_id / "physics_events.json"
            if pt_path.exists() or pe_path.exists():
                pe_ok = pt_path.exists() and pe_path.exists() and len(json.loads(pe_path.read_text(encoding="utf-8"))) >= 0
                report.add(
                    f"video.{video_id}.physics_bake",
                    pe_ok,
                    f"track={pt_path.exists()}, events={pe_path.exists()}",
                    "physics",
                )
        except Exception as exc:
            report.add(f"video.{video_id}.qc_report", False, f"Invalid JSON: {exc}", "render-and-qc")

    if not metadata_path.exists():
        report.add(f"video.{video_id}.metadata_approval_state", False, f"Missing {metadata_path}", "render-and-qc")
    else:
        try:
            meta = json.loads(metadata_path.read_text(encoding="utf-8"))
            app_status = meta.get("approval_status")
            pub = meta.get("published")
            ready = meta.get("ready_for_upload")
            qc_flag = meta.get("qc_passed")
            cits_sum = (meta.get("citations_summary") or {}).get("total_citations", 0)
            paths_dict = meta.get("paths") or {}
            req_paths = ["script", "timestamps", "shots", "final_mp4", "captions_srt", "thumbnail_png", "qc_report"]
            missing_paths = [k for k in req_paths if not paths_dict.get(k) or not (repo / paths_dict[k]).exists()]
            meta_buzz = find_forbidden_buzzwords(f"{meta.get('title', '')} {meta.get('description', '')}")
            ok = (
                app_status == "pending_human_approval"
                and pub is False
                and ready is False
                and qc_flag is True
                and cits_sum > 0
                and not missing_paths
                and not meta_buzz
            )
            report.add(
                f"video.{video_id}.metadata_approval_state",
                ok,
                f"approval_status={app_status}, published={pub}, ready={ready}, qc_passed={qc_flag}, citations={cits_sum}, missing_paths={missing_paths}, buzzwords={meta_buzz}",
                "render-and-qc",
            )
        except Exception as exc:
            report.add(f"video.{video_id}.metadata_approval_state", False, f"Invalid JSON: {exc}", "render-and-qc")


def audit_guardrails_and_gates(repo: Path, sample_video_id: str, report: AuditReport) -> None:
    # 1. Verify upload-youtube.py QC-only gate (no human approval required)
    upload_script = repo / "scripts" / "upload-youtube.py"
    final_mp4 = repo / "renders" / sample_video_id / "final.mp4"
    meta_path = repo / "renders" / sample_video_id / "metadata.json"

    if upload_script.exists() and final_mp4.exists() and meta_path.exists():
        # Case 1: upload proceeds when QC passes, regardless of approval_status
        proc1 = run_cmd(
            [sys.executable, str(upload_script), "--video", str(final_mp4), "--metadata-json", str(meta_path)],
            cwd=repo,
        )
        out1 = (proc1.stdout + "\n" + proc1.stderr).strip()
        uploads_on_qc_pass = proc1.returncode == 0 or ("YOUTUBE_CLIENT_ID" in out1)
        report.add(
            "gate.upload_proceeds_on_qc_pass",
            uploads_on_qc_pass,
            f"rc={proc1.returncode}, output={out1[:220]}",
            "render-and-qc",
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            # Case 2: failed QC is refused even if approval_status=approved
            tmp_meta_qc = Path(tmpdir) / "metadata_bad_qc.json"
            meta_qc = json.loads(meta_path.read_text(encoding="utf-8"))
            meta_qc["approval_status"] = "approved"
            meta_qc["qc_passed"] = False
            if isinstance(meta_qc.get("qc_report"), dict):
                meta_qc["qc_report"]["passed"] = False
            tmp_meta_qc.write_text(json.dumps(meta_qc, indent=2), encoding="utf-8")

            proc2 = run_cmd(
                [sys.executable, str(upload_script), "--video", str(final_mp4), "--metadata-json", str(tmp_meta_qc)],
                cwd=repo,
            )
            out2 = (proc2.stdout + "\n" + proc2.stderr).strip()
            refused_qc = proc2.returncode != 0 and ("qc" in out2.lower())
            report.add(
                "gate.upload_refuses_failed_qc",
                refused_qc,
                f"rc={proc2.returncode}, output={out2[:220]}",
                "render-and-qc",
            )

            # Case 3: QC passed + valid metadata passes gate and stops only at missing YouTube OAuth env
            env_no_yt = {k: v for k, v in os.environ.items() if not k.startswith("YOUTUBE_")}
            proc3 = subprocess.run(
                [sys.executable, str(upload_script), "--video", str(final_mp4), "--metadata-json", str(meta_path)],
                cwd=str(repo),
                env=env_no_yt,
                text=True,
                capture_output=True,
                timeout=30,
            )
            out3 = (proc3.stdout + "\n" + proc3.stderr).strip()
            passed_gate_to_creds = ("UPLOAD GATE BLOCKED" not in out3) and ("YOUTUBE_CLIENT_ID" in out3)
            report.add(
                "gate.upload_allows_qc_passed_metadata",
                passed_gate_to_creds,
                f"rc={proc3.returncode}, output={out3[:200]}",
                "render-and-qc",
            )
    else:
        report.add(
            "gate.upload_proceeds_on_qc_pass",
            False,
            f"Missing upload script or sample artifacts for {sample_video_id}",
            "render-and-qc",
        )

    # 2. Verify Step A flags partisan/unverified claims & Step B / run_pipeline halt unless --allow-flagged
    step_a = repo / "scripts" / "step_a_draft_verify.mjs"
    step_b = repo / "scripts" / "step_b_voiceover.py"
    runner = repo / "scripts" / "run_pipeline.py"
    flag_vid = "_verify_flagged_test"
    flag_script_path = repo / "scripts" / f"{flag_vid}.json"
    flag_render_dir = repo / "renders" / flag_vid
    flag_audio_dir = repo / "audio" / flag_vid
    flag_shots_dir = repo / "shots" / flag_vid
    queue_path = repo / "topics" / "queue.json"
    orig_queue = queue_path.read_text(encoding="utf-8") if queue_path.exists() else None

    try:
        if step_a.exists() and step_b.exists() and runner.exists():
            # Test run_pipeline.py halting at Step B on a partisan/unverified topic when --allow-flagged is omitted
            proc_halt = run_cmd(
                [
                    sys.executable,
                    str(runner),
                    "--video-id", flag_vid,
                    "--category", "geopolitical_facts",
                    "--topic", "The corrupt regime and evil ruler sparked a heroic triumph without verified date",
                    "--scenes", "2",
                    "--duration", "20",
                    "--skip-media-api",
                ],
                cwd=repo,
            )
            fdata = json.loads(flag_script_path.read_text(encoding="utf-8")) if flag_script_path.exists() else {}
            flagged = bool((fdata.get("verification_summary") or {}).get("requires_human_review"))
            report.add(
                "guardrail.step_a_flags_partisan_or_uncertain",
                flagged,
                f"requires_human_review={flagged}, summary={fdata.get('verification_summary')}",
                "niche-planner",
            )
            halted_cleanly = (
                proc_halt.returncode != 0
                and not flag_shots_dir.exists()
                and not (flag_render_dir / "final.mp4").exists()
            )
            report.add(
                "guardrail.run_pipeline_halts_on_flagged_without_override",
                halted_cleanly,
                f"rc={proc_halt.returncode}, shots_created={flag_shots_dir.exists()}, final_created={(flag_render_dir / 'final.mp4').exists()}",
                "render-and-qc",
            )

            # Force a clean deterministic flagged script to isolate Step B direct halt & override tests
            flagged_payload = {
                "video_id": flag_vid,
                "topic": "Flagged test topic",
                "category": "geopolitical_facts",
                "target_duration_sec": 10,
                "created_at": "2026-12-26T00:00:00Z",
                "neutrality_required": True,
                "verification_summary": {
                    "total_scenes": 1,
                    "verified_count": 0,
                    "flagged_count": 1,
                    "requires_human_review": True,
                },
                "character_cast": [
                    {"cast_id": "historian", "role": "Archivist", "wardrobe": "Dark wool blazer", "appearance": "Middle-aged"}
                ],
                "scenes": [
                    {
                        "scene_id": "scene_1",
                        "scene_number": 1,
                        "title": "Disputed Border Treaty",
                        "narration": "In 1974, archival records note conflicting troop estimates.",
                        "citations": [{"claim": "Conflicting estimates", "source": "UN Archive", "date_or_metric": "1974"}],
                        "verification_flag": "needs_human_review",
                        "review_notes": "Unverified casualty range requires human review.",
                        "neutrality_status": "neutral_dated",
                        "estimated_duration_sec": 5.0,
                    }
                ],
            }
            flag_script_path.write_text(json.dumps(flagged_payload, indent=2), encoding="utf-8")

            proc_b_block = run_cmd(
                [sys.executable, str(step_b), "--video-id", flag_vid, "--skip-align"],
                cwd=repo,
            )
            report.add(
                "guardrail.step_b_halts_on_flagged_without_override",
                proc_b_block.returncode != 0,
                f"rc={proc_b_block.returncode}, out={(proc_b_block.stdout + proc_b_block.stderr).strip()[:180]}",
                "voice-and-shots",
            )

            proc_b_allow = run_cmd(
                [sys.executable, str(step_b), "--video-id", flag_vid, "--allow-flagged", "--skip-align"],
                cwd=repo,
            )
            report.add(
                "guardrail.step_b_allows_with_override_flag",
                proc_b_allow.returncode == 0 and (flag_audio_dir / "scene_1.wav").exists(),
                f"rc={proc_b_allow.returncode}",
                "voice-and-shots",
            )
    finally:
        if orig_queue is not None and queue_path.exists():
            queue_path.write_text(orig_queue, encoding="utf-8")
        flag_script_path.unlink(missing_ok=True)
        shutil.rmtree(flag_render_dir, ignore_errors=True)
        shutil.rmtree(flag_audio_dir, ignore_errors=True)
        shutil.rmtree(flag_shots_dir, ignore_errors=True)


def run_e2e_sample(
    repo: Path,
    video_id: str,
    scenes: int,
    duration: int,
    aspect: str,
    category: str | None,
    topic: str | None,
    burn_captions: bool,
    report: AuditReport,
) -> None:
    runner = repo / "scripts" / "run_pipeline.py"
    if not runner.exists():
        report.add("e2e.run_pipeline_exists", False, "Missing scripts/run_pipeline.py", "render-and-qc")
        return

    cmd = [
        sys.executable,
        str(runner),
        "--video-id", video_id,
        "--scenes", str(scenes),
        "--duration", str(duration),
        "--aspect", aspect,
        "--skip-media-api",
    ]
    if category:
        cmd.extend(["--category", category])
    if topic:
        cmd.extend(["--topic", topic])
    if burn_captions:
        cmd.append("--burn-captions")

    proc = run_cmd(cmd, cwd=repo, timeout=600)
    out = proc.stdout + "\n" + proc.stderr

    # Verify strict execution order A -> B -> C -> D in stdout/logs AND file mtimes
    idx_a = out.find("Step A")
    idx_b = out.find("Step B")
    idx_c = out.find("Step C")
    idx_d = out.find("Step D")
    log_order_ok = (0 <= idx_a < idx_b < idx_c < idx_d)

    p_a = repo / "scripts" / f"{video_id}.json"
    p_b = repo / "audio" / video_id / "timestamps.json"
    p_c = repo / "shots" / video_id / "shots.json"
    p_d = repo / "renders" / video_id / "final.mp4"
    mtime_order_ok = False
    if all(p.exists() for p in (p_a, p_b, p_c, p_d)):
        mtimes = [p.stat().st_mtime for p in (p_a, p_b, p_c, p_d)]
        mtime_order_ok = mtimes[0] <= mtimes[1] <= mtimes[2] <= mtimes[3]

    paused_for_approval = "PAUSED FOR HUMAN APPROVAL" in out and "upload-youtube.py" in out
    report.add(
        f"e2e.{video_id}.execution_order_and_exit",
        proc.returncode == 0 and log_order_ok and mtime_order_ok and paused_for_approval,
        f"rc={proc.returncode}, log_order={log_order_ok}, mtime_order={mtime_order_ok}, paused_summary={paused_for_approval}",
        "render-and-qc",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify documentary video pipeline end-to-end.")
    parser.add_argument("--repo-root", default=str(Path(__file__).resolve().parent.parent))
    parser.add_argument("--video-id", default="sample-voyager-3scene")
    parser.add_argument("--run-e2e", action="store_true", help="Run end-to-end 3-scene sample via run_pipeline.py")
    parser.add_argument("--scenes", type=int, default=3)
    parser.add_argument("--duration", type=int, default=30)
    parser.add_argument("--aspect", default="16:9", choices=["16:9", "9:16"])
    parser.add_argument("--category", default="ancient_civilizations")
    parser.add_argument("--topic", default="The Antikythera Mechanism: Decoding a 2nd-Century BCE Bronze Astronomical Calculator")
    parser.add_argument("--burn-captions", action="store_true")
    parser.add_argument("--skip-static", action="store_true")
    parser.add_argument("--skip-guardrails", action="store_true")
    parser.add_argument("--json-out", help="Optional path to save JSON audit report")
    args = parser.parse_args()

    repo = Path(args.repo_root).resolve()
    report = AuditReport()

    if not args.skip_static:
        audit_static_repo(repo, report)

    if args.run_e2e:
        run_e2e_sample(
            repo=repo,
            video_id=args.video_id,
            scenes=args.scenes,
            duration=args.duration,
            aspect=args.aspect,
            category=args.category,
            topic=args.topic,
            burn_captions=args.burn_captions,
            report=report,
        )

    audit_video_artifacts(repo, args.video_id, args.aspect, report)

    if not args.skip_guardrails:
        audit_guardrails_and_gates(repo, args.video_id, report)

    summary = report.to_dict()
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    for chk in report.checks:
        status = "PASS" if chk.passed else "FAIL"
        owner_tag = f" [{chk.owner}]" if chk.owner else ""
        print(f"[{status}]{owner_tag} {chk.name}: {chk.details}")

    print(
        f"\nOVERALL: {'PASSED' if report.passed else 'FAILED'} "
        f"({summary['passed_count']}/{summary['total_checks']} checks passed)"
    )
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
