#!/usr/bin/env python3
"""
End-to-end 5+ minute chapter-synced producer:
1. Generates Kokoro TTS + faster-whisper SRT per chapter in episode_plan.json
2. Generates matching realistic Studio Ghibli-style animated clip per chapter
3. Synthesizes warm ambient background music bed and mixes under narration
4. Concatenates all clips + audio + captions into renders/final-a8.mp4 (>5 min)
"""

import argparse
import json
import math
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parent


def parse_srt_ts(ts: str) -> float:
    h, m, s_ms = ts.strip().split(":")
    s, ms = s_ms.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def fmt_srt_ts(sec: float) -> str:
    ms = int(round(max(0.0, sec) * 1000))
    h = ms // 3_600_000
    ms %= 3_600_000
    m = ms // 60_000
    ms %= 60_000
    s = ms // 1000
    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def build_ambient_pad(total_dur: float, out_wav: Path, sr: int = 24000):
    """Synthesize a warm, gentle lo-fi Ghibli-style chord pad to sit quietly under narration."""
    n = int(total_dur * sr)
    t = np.linspace(0, total_dur, n, endpoint=False, dtype=np.float32)
    chords = [
        (261.63, 329.63, 392.00, 493.88),  # Cmaj7
        (220.00, 261.63, 329.63, 392.00),  # Am7
        (174.61, 220.00, 261.63, 329.63),  # Fmaj7
        (196.00, 246.94, 293.66, 392.00),  # G6
    ]
    buf = np.zeros(n, dtype=np.float32)
    bar_sec = 4.0
    for idx, freqs in enumerate(chords):
        mask = ((t // bar_sec) % len(chords)) == idx
        local_t = (t % bar_sec)
        env = np.sin(np.pi * local_t / bar_sec) ** 0.6
        chord_sig = sum(np.sin(2 * np.pi * f * t) for f in freqs) / len(freqs)
        buf += np.where(mask, chord_sig * env, 0.0)

    # Gentle fade in/out
    fade_n = min(n, sr * 2)
    buf[:fade_n] *= np.linspace(0.0, 1.0, fade_n, dtype=np.float32)
    buf[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)

    pcm = np.clip(buf * 0.055 * 32767.0, -32768, 32767).astype(np.int16)
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def main() -> int:
    parser = argparse.ArgumentParser(description="Produce 5+ min chapter-synced A8 video.")
    parser.add_argument("--episode-dir", required=True)
    parser.add_argument("--ratio", default="16:9")
    parser.add_argument("--voice", default="am_michael")
    args = parser.parse_args()

    ep_dir = Path(args.episode_dir).resolve()
    renders = ep_dir / "renders"
    chapters_dir = renders / "chapters"
    chapters_dir.mkdir(parents=True, exist_ok=True)

    plan = json.loads((ep_dir / "episode_plan.json").read_text(encoding="utf-8"))
    chapters = plan["chapters"]

    w, h = (720, 1280) if args.ratio == "9:16" else (1280, 720)
    merged_srt_lines = []
    srt_idx = 1
    offset_sec = 0.0
    wav_list = []
    clip_list = []

    for idx, ch in enumerate(chapters):
        tag = f"ch_{idx:02d}"
        txt_path = chapters_dir / f"{tag}.txt"
        wav_path = chapters_dir / f"{tag}.wav"
        padded_wav = chapters_dir / f"{tag}_pad.wav"
        clip_path = chapters_dir / f"{tag}.mp4"

        txt_path.write_text(ch["narration"].strip() + "\n", encoding="utf-8")

        tts_out = subprocess.check_output(
            [
                sys.executable,
                str(SCRIPTS_DIR / "tts-voiceover.py"),
                "--text-file", str(txt_path),
                "--out", str(wav_path),
                "--voice", args.voice,
                "--align",
            ],
            text=True,
        )
        tts_meta = json.loads(tts_out)
        speech_dur = float(tts_meta["durationSec"])
        clip_dur = round(speech_dur + 0.6, 3)

        # Pad chapter audio with 0.6s silence so audio & video match exactly
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(wav_path),
                "-af", f"apad=whole_dur={clip_dur}",
                "-ar", "24000", str(padded_wav),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        wav_list.append(padded_wav)

        # Shift chapter SRT timestamps by offset_sec
        srt_file = Path(tts_meta["srt"])
        if srt_file.exists():
            blocks = re.split(r"\n\s*\n", srt_file.read_text(encoding="utf-8").strip())
            for blk in blocks:
                lines = [l.strip() for l in blk.splitlines() if l.strip()]
                if len(lines) >= 3 and "-->" in lines[1]:
                    t0_s, t1_s = lines[1].split("-->")
                    t0 = parse_srt_ts(t0_s) + offset_sec
                    t1 = parse_srt_ts(t1_s) + offset_sec
                    text = " ".join(lines[2:])
                    merged_srt_lines.append(f"{srt_idx}\n{fmt_srt_ts(t0)} --> {fmt_srt_ts(t1)}\n{text}\n")
                    srt_idx += 1

        # Render chapter visual clip
        subprocess.run(
            [
                sys.executable,
                str(SCRIPTS_DIR / "generate-a8-hf.py"),
                "--environment", ch.get("environment", "sunlit timber study"),
                "--action", ch.get("action", "protagonist reflecting"),
                "--aspect", args.ratio,
                "--duration", str(clip_dur),
                "--scene-index", str(idx),
                "--output", str(clip_path),
            ],
            check=True,
        )
        clip_list.append(clip_path)
        offset_sec += clip_dur

    # Concatenate voiceover
    wav_concat = renders / "wav_concat.txt"
    wav_concat.write_text("\n".join(f"file '{Path(p).resolve().as_posix().replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'" for p in wav_list) + "\n", encoding="utf-8")
    voiceover_wav = renders / "voiceover.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(wav_concat), "-c:a", "pcm_s16le", str(voiceover_wav)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    # Ambient music bed + mix
    music_wav = renders / "ambient_pad.wav"
    build_ambient_pad(offset_sec, music_wav)
    mixed_wav = renders / "mixed_audio.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(voiceover_wav), "-i", str(music_wav),
            "-filter_complex", "[0:a]volume=1.0[v];[1:a]volume=0.85[m];[v][m]amix=inputs=2:duration=first:normalize=0[a]",
            "-map", "[a]", "-ar", "24000", str(mixed_wav),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    voiceover_srt = renders / "voiceover.srt"
    voiceover_srt.write_text("\n".join(merged_srt_lines), encoding="utf-8")

    # Concatenate video clips & burn captions
    vid_concat = renders / "vid_concat.txt"
    vid_concat.write_text("\n".join(f"file '{Path(p).resolve().as_posix().replace(chr(39), chr(39) + chr(92) + chr(39) + chr(39))}'" for p in clip_list) + "\n", encoding="utf-8")
    final_mp4 = renders / "final-a8.mp4"
    srt_escaped = voiceover_srt.resolve().as_posix().replace(":", "\\:").replace("'", "\\'")
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0", "-i", str(vid_concat),
            "-i", str(mixed_wav),
            "-vf", f"scale={w}:{h},subtitles='{srt_escaped}':force_style='FontName=DejaVu Sans,FontSize=20,PrimaryColour=&H00FFFFFF,OutlineColour=&H00161616,Outline=2,MarginV=28'",
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-preset", "fast",
            "-c:a", "aac", "-b:a", "192k", "-shortest",
            str(final_mp4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    print(json.dumps({
        "finalMp4": str(final_mp4),
        "totalDurationSec": round(offset_sec, 2),
        "totalMinutes": round(offset_sec / 60.0, 2),
        "chapters": len(chapters),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
