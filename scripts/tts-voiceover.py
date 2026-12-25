#!/usr/bin/env python3
"""
Local open-source TTS + word-level caption alignment for Daily Stickman Studio.
Uses Kokoro-82M (kokoro-onnx, Apache 2.0) for studio-quality neural voiceover
and optional faster-whisper (MIT) for exact word-level timestamps (words.json + .srt).
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import soundfile as sf
from kokoro_onnx import Kokoro

DEFAULT_MODEL_DIR = Path("/home/antigravity/.cache/kokoro-onnx")
MODEL_PATH = Path(os.environ.get("KOKORO_MODEL_PATH", DEFAULT_MODEL_DIR / "kokoro-v1.0.onnx"))
VOICES_PATH = Path(os.environ.get("KOKORO_VOICES_PATH", DEFAULT_MODEL_DIR / "voices-v1.0.bin"))


def format_srt_time(seconds: float) -> str:
    ms = int(round(max(0.0, seconds) * 1000))
    hours = ms // 3_600_000
    ms %= 3_600_000
    minutes = ms // 60_000
    ms %= 60_000
    secs = ms // 1000
    ms %= 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def load_audio_16k(audio_path: Path):
    import numpy as np

    proc = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-threads", "0",
            "-i", str(audio_path),
            "-f", "f32le",
            "-ac", "1",
            "-acodec", "pcm_f32le",
            "-ar", "16000",
            "-",
        ],
        check=True,
        capture_output=True,
    )
    return np.frombuffer(proc.stdout, dtype=np.float32)


def align_audio(audio_path: Path, model_size: str = "base.en") -> tuple[Path, Path]:
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    audio_16k = load_audio_16k(audio_path)
    segments, _ = model.transcribe(audio_16k, word_timestamps=True)

    words = []
    srt_lines = []
    seg_idx = 1

    for seg in segments:
        seg_text = seg.text.strip()
        if seg_text:
            srt_lines.append(f"{seg_idx}\n{format_srt_time(seg.start)} --> {format_srt_time(seg.end)}\n{seg_text}\n")
            seg_idx += 1
        if seg.words:
            for w in seg.words:
                token = w.word.strip()
                if token:
                    words.append({
                        "word": token,
                        "start": round(float(w.start), 3),
                        "end": round(float(w.end), 3),
                    })

    words_path = audio_path.with_name(f"{audio_path.stem}.words.json")
    srt_path = audio_path.with_suffix(".srt")
    words_path.write_text(json.dumps({"words": words}, indent=2) + "\n", encoding="utf-8")
    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")
    return words_path, srt_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate local open-source TTS voiceover with Kokoro ONNX.")
    parser.add_argument("--text", help="Text to synthesize")
    parser.add_argument("--text-file", help="Path to UTF-8 text file to synthesize")
    parser.add_argument("--out", help="Output audio path (.wav or .mp3)")
    parser.add_argument("--voice", default="am_michael", help="Kokoro voice ID (default: am_michael)")
    parser.add_argument("--speed", type=float, default=1.0, help="Speech speed multiplier (default: 1.0)")
    parser.add_argument("--lang", default="en-us", help="Language code (default: en-us)")
    parser.add_argument("--align", action="store_true", help="Generate word-level .words.json and .srt using faster-whisper")
    parser.add_argument("--whisper-model", default="base.en", help="Whisper model size for --align (default: base.en)")
    parser.add_argument("--list-voices", action="store_true", help="List available Kokoro voices and exit")
    args = parser.parse_args()

    if not MODEL_PATH.exists() or not VOICES_PATH.exists():
        print(f"Missing Kokoro model files at {MODEL_PATH} / {VOICES_PATH}", file=sys.stderr)
        return 1

    kokoro = Kokoro(str(MODEL_PATH), str(VOICES_PATH))

    if args.list_voices:
        voices = sorted(kokoro.get_voices())
        print(json.dumps({"voices": voices}, indent=2))
        return 0

    text = args.text
    if args.text_file:
        text = Path(args.text_file).read_text(encoding="utf-8").strip()

    if not text:
        print("Provide --text or --text-file (or --list-voices).", file=sys.stderr)
        return 1

    if not args.out:
        print("Provide --out path (e.g., voiceover.wav or voiceover.mp3).", file=sys.stderr)
        return 1

    out_path = Path(args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    samples, sample_rate = kokoro.create(text, voice=args.voice, speed=args.speed, lang=args.lang)

    if out_path.suffix.lower() == ".mp3":
        tmp_wav = out_path.with_suffix(".tmp.wav")
        sf.write(str(tmp_wav), samples, sample_rate)
        subprocess.run(
            ["ffmpeg", "-y", "-i", str(tmp_wav), "-codec:a", "libmp3lame", "-qscale:a", "2", str(out_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        tmp_wav.unlink(missing_ok=True)
    else:
        sf.write(str(out_path), samples, sample_rate)

    duration_sec = round(len(samples) / float(sample_rate), 3)
    result = {
        "audio": str(out_path),
        "voice": args.voice,
        "speed": args.speed,
        "sampleRate": sample_rate,
        "durationSec": duration_sec,
    }

    if args.align:
        words_path, srt_path = align_audio(out_path, args.whisper_model)
        result["wordsJson"] = str(words_path)
        result["srt"] = str(srt_path)

    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
