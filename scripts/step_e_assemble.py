#!/usr/bin/env python3
"""
Step E: Assemble rendered clips into final video with transitions & beat sync.

Uses VideoEditor to crossfade, wipe, slide between shots — inspired by
OpenMontage/Remotion professional editing pipeline.

CLI:
  python3 scripts/step_e_assemble.py --video-id <video_id> [--aspect 16:9]

Reads:
  - renders/{video_id}/graded/{shot_suffix}.mp4  (from Step D)
  - renders/{video_id}/metadata.json
  - audio/{video_id}/timestamps.json

Writes:
  - renders/{video_id}/final.mp4
  - renders/{video_id}/assembly_report.json
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent

from video_editor import VideoEditor, beat_sync_cuts


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Step E: Assemble rendered clips with transitions into final video.")
    parser.add_argument("--video-id", required=True, help="Video ID matching renders/<video_id>/")
    parser.add_argument("--aspect", choices=["16:9", "9:16"], default="16:9", help="Target aspect ratio (default: 16:9)")
    args = parser.parse_args()

    video_id = args.video_id.strip()
    renders_dir = REPO_ROOT / "renders" / video_id
    graded_dir = renders_dir / "graded"
    metadata_path = renders_dir / "metadata.json"
    audio_dir = REPO_ROOT / "audio" / video_id
    timestamps_path = audio_dir / "timestamps.json"
    output_path = renders_dir / "final.mp4"

    if not graded_dir.exists():
        print(f"Graded directory not found: {graded_dir}", file=sys.stderr)
        return 1

    # Collect all graded clips in order
    clips = sorted(graded_dir.glob("*.mp4"))
    if not clips:
        print(f"No graded clips found in {graded_dir}", file=sys.stderr)
        return 1

    print(f"[Step E] Found {len(clips)} graded clips to assemble")

    # Load metadata for duration info
    metadata = {}
    if metadata_path.exists():
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    # Detect beat times from audio for synchronized cuts
    beats: list[float] = []
    wav_files = list(audio_dir.glob("*.wav"))
    if wav_files:
        beats = beat_sync_cuts(wav_files[0], min_gap=1.0)
        print(f"[Step E] Detected {len(beats)} beat times for cut synchronization")

    # Build editor with transitions
    target_w, target_h = (1080, 1920) if args.aspect == "9:16" else (1920, 1080)
    editor = VideoEditor(width=target_w, height=target_h, fps=24)

    transitions = ["crossfade", "wipe_left", "slide_right", "fade", "zoom"]
    for i, clip_path in enumerate(clips):
        tr = transitions[i % len(transitions)]
        editor.add_clip(
            str(clip_path),
            transition=tr if i > 0 else "cut",
            transition_duration=0.6 if i > 0 else 0.0,
        )

    # Assemble with audio
    audio_path = None
    if wav_files:
        audio_path = str(wav_files[0])

    editor.assemble(
        str(output_path),
        audio_path=str(audio_path) if audio_path else None,
        beat_sync=len(beats) > 0,
        audio_beats=beats,
    )

    # Write assembly report
    report = {
        "video_id": video_id,
        "aspect_ratio": args.aspect,
        "resolution": f"{target_w}x{target_h}",
        "clip_count": len(clips),
        "clips": [str(c) for c in clips],
        "transitions_used": transitions,
        "beat_count": len(beats),
        "output_path": str(output_path),
        "metadata": metadata,
    }
    report_path = renders_dir / "assembly_report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"[Step E] Final video assembled: {output_path}")
    print(f"[Step E] Report: {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
