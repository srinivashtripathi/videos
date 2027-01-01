#!/usr/bin/env python3
"""
Documentary Pipeline Orchestrator (Strict Order: Step A -> Step B -> Step C -> Step D).

Usage:
  python3 scripts/run_pipeline.py [--video-id <id>] [--category <cat>] [--topic "<text>"]
                                  [--scenes <n>] [--duration <sec>] [--aspect 16:9|9:16]
                                  [--allow-flagged] [--burn-captions] [--skip-media-api]

Stops cleanly after Step D, printing a Human-Approval Summary and exact publish commands.
NEVER uploads automatically to YouTube.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent


def run_step(step_label: str, cmd: list[str]) -> str:
    print(f"\n[PIPELINE] Running {step_label}: {' '.join(cmd)}", flush=True)
    proc = subprocess.Popen(
        cmd,
        cwd=str(REPO_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    assert proc.stdout is not None
    lines: list[str] = []
    for line in proc.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
        lines.append(line)
    rc = proc.wait()
    output = "".join(lines)
    if rc != 0:
        raise subprocess.CalledProcessError(rc, cmd, output=output)
    return output


def extract_video_id_from_output(output: str) -> str | None:
    # Try parsing trailing/embedded JSON objects in stdout
    dec = json.JSONDecoder()
    for idx, ch in enumerate(output):
        if ch == "{":
            try:
                obj, _ = dec.raw_decode(output[idx:])
                if isinstance(obj, dict):
                    vid = obj.get("video_id") or obj.get("videoId")
                    if isinstance(vid, str) and vid.strip():
                        return vid.strip()
            except json.JSONDecodeError:
                continue
    return None


def find_newest_script_video_id(since_epoch: float) -> str | None:
    scripts_dir = REPO_ROOT / "scripts"
    candidates = []
    for p in scripts_dir.glob("*.json"):
        if p.stat().st_mtime >= since_epoch - 1.0:
            candidates.append((p.stat().st_mtime, p.stem))
    if candidates:
        candidates.sort(reverse=True)
        return candidates[0][1]
    return None


def print_flagged_halt_summary(video_id: str) -> None:
    script_path = REPO_ROOT / "scripts" / f"{video_id}.json"
    if not script_path.exists():
        return
    try:
        data = json.loads(script_path.read_text(encoding="utf-8"))
    except Exception:
        return
    vs = data.get("verification_summary") or {}
    print("\n" + "=" * 72, file=sys.stderr)
    print(f"[HUMAN REVIEW HALT] Step B halted on flagged claims for video_id='{video_id}'", file=sys.stderr)
    print(
        f"Verification summary: total={vs.get('total_scenes')}, verified={vs.get('verified_count')}, "
        f"flagged={vs.get('flagged_count')}, requires_human_review={vs.get('requires_human_review')}",
        file=sys.stderr,
    )
    for sc in data.get("scenes") or []:
        if sc.get("verification_flag") != "verified":
            print(
                f"  - {sc.get('scene_id')}: {sc.get('title')} | notes: {sc.get('review_notes')}",
                file=sys.stderr,
            )
    print(
        f"\nInspect {script_path} and re-run with --allow-flagged if you wish to synthesize and render for review:\n"
        f"  python3 scripts/run_pipeline.py --video-id {video_id} --allow-flagged",
        file=sys.stderr,
    )
    print("=" * 72, file=sys.stderr)


def print_human_approval_summary(video_id: str, aspect: str) -> None:
    script_path = REPO_ROOT / "scripts" / f"{video_id}.json"
    qc_path = REPO_ROOT / "renders" / video_id / "qc_report.json"
    meta_path = REPO_ROOT / "renders" / video_id / "metadata.json"

    script_data: dict[str, Any] = json.loads(script_path.read_text(encoding="utf-8")) if script_path.exists() else {}
    qc_data: dict[str, Any] = json.loads(qc_path.read_text(encoding="utf-8")) if qc_path.exists() else {}
    meta_data: dict[str, Any] = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}

    vs = script_data.get("verification_summary") or meta_data.get("verification_summary") or {}
    final_info = qc_data.get("final") or {}
    qc_passed = bool(qc_data.get("passed", False))
    auto_approved = qc_passed and meta_data.get("approval_status") == "approved"

    print("\n" + "=" * 78)
    print("DOCUMENTARY PIPELINE COMPLETE — AUTO-APPROVED ON QC PASS")
    print("=" * 78)
    print(f"Video ID          : {video_id}")
    print(f"Category          : {script_data.get('category', meta_data.get('category', ''))}")
    print(f"Topic             : {script_data.get('topic', meta_data.get('topic', ''))}")
    print(f"Aspect / Size     : {aspect} ({qc_data.get('target_resolution', 'unknown')})")
    print(f"Final Duration    : {final_info.get('duration_sec', 'unknown')}s")
    print(f"QC Passed         : {qc_passed}")
    print(f"Auto-Approved     : {auto_approved}")
    print(f"Photorealism Audit: {(qc_data.get('photorealism_audit') or {}).get('passed', False)}")
    print(
        f"Fact Verification : total={vs.get('total_scenes')}, verified={vs.get('verified_count')}, "
        f"flagged={vs.get('flagged_count')}"
    )
    print("Artifacts         :")
    print(f"  - Video         : renders/{video_id}/final.mp4")
    print(f"  - Captions      : renders/{video_id}/captions.srt")
    print(f"  - Thumbnail     : renders/{video_id}/thumbnail.png")
    print(f"  - QC Report     : renders/{video_id}/qc_report.json")
    print(f"  - Metadata      : renders/{video_id}/metadata.json (approval_status={meta_data.get('approval_status')}, ready_for_upload={meta_data.get('ready_for_upload')})")
    if qc_passed:
        print("\nUpload to YouTube (auto-approved, no human review required):")
        print(f"  python3 scripts/upload-youtube.py --metadata-json renders/{video_id}/metadata.json")
    else:
        print("\nQC failed — fix issues and re-run Step D before upload.")
    print("=" * 78)


def main() -> int:
    cfg: dict[str, Any] = {}
    cfg_path = REPO_ROOT / "channel-config.json"
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        except Exception:
            cfg = {}
    default_pack = str(cfg.get("active_niche_pack") or "mechanics_of_everything")
    default_profile = str(cfg.get("style_profile") or "mechanism_motion")
    default_dur = int(cfg.get("target_duration_s") or 95)

    parser = argparse.ArgumentParser(description="Run strict Step A -> Step B -> Step C -> Step C.5 -> Step D pipeline on any OS.")
    parser.add_argument("--video-id", help="Explicit video_id to draft/process")
    parser.add_argument("--category", help="Category override within selected niche pack")
    parser.add_argument("--topic", help="Custom topic override")
    parser.add_argument("--scenes", type=int, help="Target scene count")
    parser.add_argument("--duration", type=int, default=default_dur, help=f"Target duration in seconds (default: {default_dur})")
    parser.add_argument("--aspect", default=str(cfg.get("defaultAspectRatio") or "9:16"), choices=["16:9", "9:16"], help="Video aspect ratio")
    parser.add_argument("--voice", default=str((cfg.get("audio") or {}).get("defaultVoice") or "am_michael"), help="Kokoro voice ID")
    parser.add_argument("--speed", type=float, default=1.0, help="Kokoro speech speed (default: 1.0)")
    parser.add_argument("--allow-flagged", action="store_true", help="Allow Step B to synthesize scenes flagged for human review")
    parser.add_argument("--burn-captions", action="store_true", help="Burn captions.srt into final.mp4 during Step D")
    parser.add_argument("--skip-media-api", action="store_true", help="Skip MEDIA_TOOL_CMD / HF_TOKEN APIs in Step D")
    parser.add_argument("--skip-align", action="store_true", help="Skip faster-whisper alignment in Step B")
    parser.add_argument("--offline", action="store_true", help="Force deterministic offline mode in Step C/D")
    parser.add_argument("--style", default="craft_paper", choices=["craft_paper", "photorealistic"], help="Legacy visual style")
    parser.add_argument("--style-profile", default=None, help=f"Style profile override (default from pack/config: {default_profile})")
    parser.add_argument("--model", default="blender", choices=["blender", "unreal"], help="Legacy 2D animation backend")
    parser.add_argument("--niche-pack", default=default_pack, help="Niche pack ID (mechanics_of_everything, fable_twist_50s, daily_life_comedy, finance_satire, history_roasts, tech_comedy)")
    parser.add_argument("--lang", default=str(cfg.get("defaultLanguage") or "en"), choices=["en", "hi", "hinglish"], help="Language code")
    parser.add_argument("--tts-backend", default="auto", choices=["auto", "kokoro", "edge"], help="TTS backend (default: auto)")
    parser.add_argument("--render-engine", default="auto", choices=["auto", "blender_gp", "remotion_4angle"], help="Rico Hybrid engine (default: auto)")
    parser.add_argument("--skip-trend-swarm", action="store_true", help="Skip YouTube trend swarm scan and use queue/bank topic directly")
    args = parser.parse_args()

    import shutil
    node_bin = shutil.which("node")
    if not node_bin:
        print("Node.js ('node') not found on PATH. Run `python3 scripts/doctor.py` for setup help.", file=sys.stderr)
        return 1

    style_profile = args.style_profile
    if not style_profile:
        if args.niche_pack == "mechanics_of_everything":
            style_profile = "mechanism_motion"
        elif args.niche_pack == "fable_twist_50s":
            style_profile = "fable_3d_diorama"
        else:
            style_profile = default_profile if args.niche_pack == default_pack else ""

    # Step 0a: Auto-discover all installed & newly added skills (.agents/skills -> .cache/skills_manifest.json)
    try:
        run_step("Step 0 (scripts/skill_registry.py --scan)", [
            sys.executable, str(REPO_ROOT / "scripts" / "skill_registry.py"), "--scan",
        ])
    except subprocess.CalledProcessError as exc:
        print(f"Skill registry scan warning (exit {exc.returncode}); continuing.", file=sys.stderr)

    # Step 0b: YouTube Trend Scanning Swarm — learn dynamic styles from viral docs
    if not args.skip_trend_swarm and args.niche_pack not in ("mechanics_of_everything", "fable_twist_50s"):
        swarm_cmd = [
            sys.executable,
            str(REPO_ROOT / "scripts" / "youtube_trend_swarm.py"),
        ]
        if args.category:
            swarm_cmd.extend(["--category", args.category])
        try:
            run_step("Step 0b (scripts/youtube_trend_swarm.py)", swarm_cmd)
        except subprocess.CalledProcessError as exc:
            print(f"Trend swarm scan failed (exit {exc.returncode}); continuing with queue topic.", file=sys.stderr)

    # Step A: Draft & Verify
    t0 = time.time()
    step_a_cmd = [node_bin, str(REPO_ROOT / "scripts" / "step_a_draft_verify.mjs")]
    if args.video_id:
        step_a_cmd.extend(["--video-id", args.video_id])
    if args.niche_pack:
        step_a_cmd.extend(["--niche-pack", args.niche_pack])
    if style_profile:
        step_a_cmd.extend(["--style-profile", style_profile])
    if args.lang:
        step_a_cmd.extend(["--lang", args.lang])
    if args.category:
        step_a_cmd.extend(["--category", args.category])
    if args.topic:
        step_a_cmd.extend(["--topic", args.topic])
    if args.scenes is not None:
        step_a_cmd.extend(["--scenes", str(args.scenes)])
    if args.duration is not None:
        step_a_cmd.extend(["--duration", str(args.duration)])
    if args.aspect:
        step_a_cmd.extend(["--aspect", args.aspect])
    if args.offline:
        step_a_cmd.append("--offline")

    try:
        step_a_out = run_step("Step A (scripts/step_a_draft_verify.mjs)", step_a_cmd)
    except subprocess.CalledProcessError as exc:
        print(f"Step A failed with exit code {exc.returncode}", file=sys.stderr)
        return exc.returncode

    video_id = args.video_id or extract_video_id_from_output(step_a_out) or find_newest_script_video_id(t0)
    if not video_id:
        print("Could not determine video_id produced by Step A.", file=sys.stderr)
        return 1

    script_path = REPO_ROOT / "scripts" / f"{video_id}.json"
    if not script_path.exists():
        print(f"Step A did not write expected script file: {script_path}", file=sys.stderr)
        return 1

    # Step B: Voiceover & Timestamps
    step_b_cmd = [
        sys.executable,
        str(REPO_ROOT / "scripts" / "step_b_voiceover.py"),
        "--video-id", video_id,
        "--voice", args.voice,
        "--speed", str(args.speed),
        "--lang", args.lang,
        "--tts-backend", args.tts_backend,
    ]
    if args.niche_pack:
        step_b_cmd.extend(["--niche-pack", args.niche_pack])
    if args.allow_flagged:
        step_b_cmd.append("--allow-flagged")
    if args.skip_align:
        step_b_cmd.append("--skip-align")

    try:
        run_step("Step B (scripts/step_b_voiceover.py)", step_b_cmd)
    except subprocess.CalledProcessError as exc:
        print_flagged_halt_summary(video_id)
        print(f"Step B exited with code {exc.returncode}", file=sys.stderr)
        return exc.returncode

    # Step C: Multi-angle Shot Planning + Skill Plan
    step_c_cmd = [
        sys.executable,
        str(REPO_ROOT / "scripts" / "step_c_shots.py"),
        "--video-id", video_id,
        "--aspect", args.aspect,
        "--style", args.style,
        "--lang", args.lang,
    ]
    if args.niche_pack:
        step_c_cmd.extend(["--niche-pack", args.niche_pack])
    if style_profile:
        step_c_cmd.extend(["--style-profile", style_profile])
    if args.offline:
        step_c_cmd.append("--offline")

    try:
        run_step("Step C (scripts/step_c_shots.py)", step_c_cmd)
    except subprocess.CalledProcessError as exc:
        print(f"Step C failed with exit code {exc.returncode}", file=sys.stderr)
        return exc.returncode

    # Step C.5: Deterministic 120 Hz Rapier2D Physics Bake (skipped automatically for mechanism pack)
    if args.niche_pack != "mechanics_of_everything":
        physics_cmd = [
            node_bin,
            str(REPO_ROOT / "scripts" / "physics_bake.mjs"),
            "--video-id", video_id,
            "--aspect", args.aspect,
            "--fps", "24",
        ]
        if args.niche_pack:
            physics_cmd.extend(["--niche-pack", args.niche_pack])
        try:
            run_step("Step C.5 (scripts/physics_bake.mjs)", physics_cmd)
        except subprocess.CalledProcessError as exc:
            print(f"Step C.5 physics bake warning (exit {exc.returncode}); continuing with analytical fallback.", file=sys.stderr)

    # Step D: Render, Grade, Captions, Thumbnail & Automated QC
    step_d_cmd = [
        sys.executable,
        str(REPO_ROOT / "scripts" / "step_d_render_qc.py"),
        "--video-id", video_id,
        "--aspect", args.aspect,
        "--lang", args.lang,
        "--render-engine", args.render_engine,
    ]
    if args.offline:
        step_d_cmd.append("--offline")
    if args.niche_pack:
        step_d_cmd.extend(["--niche-pack", args.niche_pack])
    if style_profile:
        step_d_cmd.extend(["--style-profile", style_profile])
    if args.burn_captions:
        step_d_cmd.append("--burn-captions")
    if args.skip_media_api:
        step_d_cmd.append("--skip-media-api")

    try:
        run_step("Step D (scripts/step_d_render_qc.py)", step_d_cmd)
    except subprocess.CalledProcessError as exc:
        print(f"Step D failed with exit code {exc.returncode}", file=sys.stderr)
        return exc.returncode

    # Step E: Only run legacy VideoEditor assembly for packs that did not already assemble final.mp4
    qc_path = REPO_ROOT / "renders" / video_id / "qc_report.json"
    qc_data = json.loads(qc_path.read_text(encoding="utf-8")) if qc_path.is_file() else {}
    backend = str(qc_data.get("renderer_backend") or "")
    self_assembled = backend in ("remotion_mechanism", "blender_fable_diorama", "rico_25d_puppet", "blender_gp_3d2d")
    if not self_assembled:
        step_e_cmd = [
            sys.executable,
            str(REPO_ROOT / "scripts" / "step_e_assemble.py"),
            "--video-id", video_id,
            "--aspect", args.aspect,
        ]
        try:
            run_step("Step E (scripts/step_e_assemble.py)", step_e_cmd)
        except subprocess.CalledProcessError as exc:
            print(f"Step E failed with exit code {exc.returncode}", file=sys.stderr)
            return exc.returncode

    print_human_approval_summary(video_id, args.aspect)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
