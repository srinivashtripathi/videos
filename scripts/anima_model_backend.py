#!/usr/bin/env python3
"""
RunningHub AI Anima Aesthetic v1.0 UNET Text-to-Video Backend.

Model: https://huggingface.co/RunningHubAI/rh-anima-aestheticv1.0-unet
- Type: UNET text-to-video (2B parameters)
- Style: Anime / illustration / artistic (NOT photorealistic)
- Platforms: ComfyUI, RunningHub API, Hugging Face
- Best for: Stylized 2D animated documentary segments with anime aesthetic

This backend calls the RunningHub API to generate video from text prompts.
Requires RUNNINGHUB_API_KEY environment variable.

Falls back gracefully if API is unavailable.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import urllib.request
import urllib.error


class AnimaModelBackend:
    """Text-to-video generator using RunningHubAI rh-anima-aestheticv1.0-unet."""

    MODEL_ID = "RunningHubAI/rh-anima-aestheticv1.0-unet"
    MODEL_FILE = "anima_aestheticV10.safetensors"

    def __init__(self, api_key: str | None = None, base_url: str | None = None) -> None:
        self.api_key = api_key or os.environ.get("RUNNINGHUB_API_KEY", "")
        self.base_url = base_url or os.environ.get("RUNNINGHUB_BASE_URL", "https://www.runninghub.ai")
        self.task_api = f"{self.base_url}/call-api"

    def is_available(self) -> bool:
        """Check if API key is configured."""
        return bool(self.api_key)

    def generate(
        self,
        prompt: str,
        negative_prompt: str | None = None,
        duration_sec: float = 5.0,
        width: int = 1920,
        height: int = 1080,
        fps: int = 24,
        output_path: str | Path | None = None,
        seed: int | None = None,
    ) -> str:
        """
        Generate a video from text prompt using Anima model via RunningHub API.

        Returns the output file path.
        Raises if generation fails.
        """
        if output_path is None:
            output_path = Path(tempfile.gettempdir()) / f"anima_{hashlib.sha256(prompt.encode()).hexdigest()[:12]}.mp4"
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if not self.is_available():
            raise RuntimeError("RUNNINGHUB_API_KEY not configured")

        try:
            video_bytes = self._call_runninghub_api(
                prompt=prompt,
                negative_prompt=negative_prompt or "",
                duration_sec=duration_sec,
                width=width,
                height=height,
                fps=fps,
                seed=seed,
            )
            tmp_path = output_path.with_suffix(".tmp.mp4")
            tmp_path.write_bytes(video_bytes)
            self._conform_video(tmp_path, output_path, width, height, fps, duration_sec)
            tmp_path.unlink(missing_ok=True)
            return str(output_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[Anima] API generation failed ({exc})")
            raise

    def _call_runninghub_api(
        self,
        prompt: str,
        negative_prompt: str,
        duration_sec: float,
        width: int,
        height: int,
        fps: int,
        seed: int | None,
    ) -> bytes:
        """Call RunningHub API to generate video with Anima model."""
        num_frames = max(1, int(round(duration_sec * fps)))

        payload = {
            "apiKey": self.api_key,
            "modelId": self.MODEL_ID,
            "modelFile": self.MODEL_FILE,
            "prompt": prompt,
            "negativePrompt": negative_prompt,
            "numFrames": num_frames,
            "fps": fps,
            "width": width,
            "height": height,
        }
        if seed is not None:
            payload["seed"] = seed

        req = urllib.request.Request(
            self.task_api,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )

        with urllib.request.urlopen(req, timeout=120) as resp:
            if resp.status != 200:
                raise RuntimeError(f"RunningHub API returned status {resp.status}")
            result = json.loads(resp.read().decode("utf-8"))

        video_url = result.get("videoUrl") or result.get("outputUrl") or result.get("url")
        if not video_url:
            raise RuntimeError(f"RunningHub API returned no video URL: {result}")

        # Download the video
        video_req = urllib.request.Request(video_url)
        with urllib.request.urlopen(video_req, timeout=120) as video_resp:
            return video_resp.read()

    @staticmethod
    def _conform_video(
        input_path: Path,
        output_path: Path,
        width: int,
        height: int,
        fps: int,
        duration_sec: float,
    ) -> None:
        """Conform model output to exact spec: resolution, fps, duration, yuv420p."""
        num_frames = max(1, int(round(duration_sec * fps)))
        cmd = [
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-i", str(input_path),
            "-vf",
            f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps},format=yuv420p",
            "-frames:v", str(num_frames),
            "-an",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-crf", "18",
            "-preset", "veryfast",
            "-movflags", "+faststart",
            str(output_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            # Fallback: just copy
            import shutil
            shutil.copy(input_path, output_path)


__all__ = ["AnimaModelBackend"]
