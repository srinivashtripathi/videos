#!/usr/bin/env python3
"""
Assemble A8 Studio Ghibli video clips with Kokoro TTS voiceover and aligned SRT captions.
Usage:
  python3 scripts/assemble-a8.py \
    --clips-dir episodes/<id>/renders/a8_clips \
    --voice episodes/<id>/renders/sample-voice.wav \
    --srt episodes/<id>/renders/sample-voice.srt \
    --out episodes/<id>/renders/final-a8.mp4
"""

import argparse
import json
import subprocess
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description="Stitch A8 clips with voiceover and subtitles.")
    parser.add_argument("--clips-dir", required=True, help="Directory containing ordered .mp4 clips")
    parser.add_argument("--voice", required=True, help="Voiceover .wav/.mp3 path")
    parser.add_argument("--srt", help="Optional .srt subtitle file to burn in")
    parser.add_argument("--out", required=True, help="Output MP4 path")
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=720)
    args = parser.parse_args()

    clips_dir = Path(args.clips_dir).resolve()
    clips = sorted(clips_dir.glob("*.mp4"))
    if not clips:
        raise SystemExit(f"No .mp4 clips found in {clips_dir}")

    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    concat_txt = out_path.with_suffix(".concat.txt")
    concat_txt.write_text(
        "\n".join(f"file '{Path(c).resolve().as_posix().replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'" for c in clips) + "\n",
        encoding="utf-8",
    )

    vf_parts = [f"scale={args.width}:{args.height}:force_original_aspect_ratio=increase,crop={args.width}:{args.height},fps=30"]
    if args.srt and Path(args.srt).exists():
        srt_escaped = Path(args.srt).resolve().as_posix().replace(":", "\\:").replace("'", "\\'")
        vf_parts.append(
            f"subtitles='{srt_escaped}':force_style='FontName=DejaVu Sans,FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H00161616,Outline=2,MarginV=28'"
        )

    cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-i", str(Path(args.voice).resolve()),
        "-vf", ",".join(vf_parts),
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(out_path),
    ]
    subprocess.run(cmd, check=True)
    concat_txt.unlink(missing_ok=True)

    print(json.dumps({
        "outputMp4": str(out_path),
        "clipCount": len(clips),
        "voice": str(Path(args.voice).resolve()),
        "srt": args.srt,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
