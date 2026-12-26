#!/usr/bin/env python3
"""
Video Model Backend — supports real generative video models for high-quality output.

Supported providers:
  - Wan2.2 (text-to-video / image-to-video) — open large-scale video generative model
  - CogVideoX (text-to-video / image-to-video) — Z.AI org
  - HunyuanVideo (text-to-video) — Tencent
  - Stable Video Diffusion (image-to-video) — Stability AI
  - HuggingFace Inference API (generic T2V/I2V)
  - Local procedural fallback (existing craft paper renderer)

Usage:
    backend = VideoBackend(provider="wan2_2", api_key=..., model="Wan2.2-T2V-A14B")
    video_path = backend.generate_image_to_video(image_path, prompt, duration_sec=5.0)
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any


class VideoBackend:
    """Unified interface to video generation models."""

    def __init__(
        self,
        provider: str = "procedural",
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
    ) -> None:
        self.provider = provider.lower()
        self.api_key = api_key or os.environ.get("VIDEO_API_KEY", "")
        self.model = model or self._default_model(provider)
        self.base_url = base_url or os.environ.get("VIDEO_BASE_URL", "")

    @staticmethod
    def _default_model(provider: str) -> str:
        defaults = {
            "wan2_2": "Wan2.2-T2V-A14B",
            "cogvideox": "THUDM/CogVideoX-5B",
            "hunyuanvideo": "tencent/HunyuanVideo",
            "svd": "stabilityai/stable-video-diffusion-img2vid",
            "huggingface": "stabilityai/stable-video-diffusion-img2vid",
            "procedural": "local",
        }
        return defaults.get(provider, "local")

    def supports_image_to_video(self) -> bool:
        return self.provider in ("wan2_2", "cogvideox", "svd", "huggingface")

    def supports_text_to_video(self) -> bool:
        return self.provider in ("wan2_2", "cogvideox", "hunyuanvideo", "huggingface")

    def generate(
        self,
        prompt: str,
        negative_prompt: str | None = None,
        duration_sec: float = 5.0,
        width: int = 1920,
        height: int = 1080,
        fps: int = 24,
        image_path: str | Path | None = None,
        output_path: str | Path | None = None,
        seed: int | None = None,
    ) -> str:
        """Generate a video and return the output file path."""
        if output_path is None:
            output_path = Path(tempfile.gettempdir()) / f"video_{hashlib.sha256(prompt.encode()).hexdigest()[:12]}.mp4"
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        if self.provider == "procedural":
            return self._generate_procedural(
                prompt, duration_sec, width, height, fps, output_path, seed
            )

        if image_path and self.supports_image_to_video():
            return self._generate_image_to_video(
                str(image_path), prompt, negative_prompt, duration_sec,
                width, height, fps, output_path, seed,
            )
        if self.supports_text_to_video():
            return self._generate_text_to_video(
                prompt, negative_prompt, duration_sec, width, height, fps, output_path, seed,
            )

        # Fall back to procedural if no provider capability
        return self._generate_procedural(
            prompt, duration_sec, width, height, fps, output_path, seed
        )

    # ------------------------------------------------------------------
    # Text-to-video providers
    # ------------------------------------------------------------------
    def _generate_text_to_video(
        self,
        prompt: str,
        negative_prompt: str | None,
        duration_sec: float,
        width: int,
        height: int,
        fps: int,
        output_path: Path,
        seed: int | None,
    ) -> str:
        if self.provider == "wan2_2":
            return self._wan2_2_t2v(
                prompt, negative_prompt, duration_sec, width, height, fps, output_path, seed
            )
        if self.provider == "cogvideox":
            return self._cogvideox_t2v(
                prompt, negative_prompt, duration_sec, width, height, fps, output_path, seed
            )
        if self.provider == "hunyuanvideo":
            return self._hunyuanvideo_t2v(
                prompt, negative_prompt, duration_sec, width, height, fps, output_path, seed
            )
        if self.provider == "huggingface":
            return self._hf_t2v(
                prompt, negative_prompt, duration_sec, width, height, fps, output_path, seed
            )
        raise ValueError(f"Provider {self.provider} does not support text-to-video")

    def _wan2_2_t2v(
        self,
        prompt: str,
        negative_prompt: str | None,
        duration_sec: float,
        width: int,
        height: int,
        fps: int,
        output_path: Path,
        seed: int | None,
    ) -> str:
        """Wan2.2 text-to-video via HuggingFace inference or local model."""
        try:
            from huggingface_hub import InferenceClient
        except ImportError:
            print("[Wan2.2] huggingface_hub not installed; falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

        client = InferenceClient(api_key=self.api_key, base_url=self.base_url or None)
        kwargs: dict[str, Any] = {
            "prompt": prompt,
            "negative_prompt": negative_prompt or "",
            "num_frames": int(duration_sec * fps),
            "fps": fps,
            "width": width,
            "height": height,
        }
        if seed is not None:
            kwargs["seed"] = seed

        try:
            video_bytes = client.text_to_video(prompt, model=self.model, **kwargs)
            tmp = output_path.with_suffix(".tmp.mp4")
            tmp.write_bytes(video_bytes)
            self._conform_video(tmp, output_path, width, height, fps, duration_sec)
            tmp.unlink(missing_ok=True)
            return str(output_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[Wan2.2] T2V failed ({exc}); falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

    def _cogvideox_t2v(
        self,
        prompt: str,
        negative_prompt: str | None,
        duration_sec: float,
        width: int,
        height: int,
        fps: int,
        output_path: Path,
        seed: int | None,
    ) -> str:
        """CogVideoX text-to-video."""
        try:
            from huggingface_hub import InferenceClient
        except ImportError:
            print("[CogVideoX] huggingface_hub not installed; falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

        client = InferenceClient(api_key=self.api_key, base_url=self.base_url or None)
        try:
            video_bytes = client.text_to_video(
                prompt,
                model=self.model,
                negative_prompt=negative_prompt or "",
                num_frames=int(duration_sec * fps),
                fps=fps,
                width=width,
                height=height,
                seed=seed,
            )
            tmp = output_path.with_suffix(".tmp.mp4")
            tmp.write_bytes(video_bytes)
            self._conform_video(tmp, output_path, width, height, fps, duration_sec)
            tmp.unlink(missing_ok=True)
            return str(output_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[CogVideoX] T2V failed ({exc}); falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

    def _hunyuanvideo_t2v(
        self,
        prompt: str,
        negative_prompt: str | None,
        duration_sec: float,
        width: int,
        height: int,
        fps: int,
        output_path: Path,
        seed: int | None,
    ) -> str:
        """HunyuanVideo text-to-video."""
        try:
            from huggingface_hub import InferenceClient
        except ImportError:
            print("[HunyuanVideo] huggingface_hub not installed; falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

        client = InferenceClient(api_key=self.api_key, base_url=self.base_url or None)
        try:
            video_bytes = client.text_to_video(
                prompt,
                model=self.model,
                negative_prompt=negative_prompt or "",
                num_frames=int(duration_sec * fps),
                fps=fps,
                width=width,
                height=height,
                seed=seed,
            )
            tmp = output_path.with_suffix(".tmp.mp4")
            tmp.write_bytes(video_bytes)
            self._conform_video(tmp, output_path, width, height, fps, duration_sec)
            tmp.unlink(missing_ok=True)
            return str(output_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[HunyuanVideo] T2V failed ({exc}); falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

    def _hf_t2v(
        self,
        prompt: str,
        negative_prompt: str | None,
        duration_sec: float,
        width: int,
        height: int,
        fps: int,
        output_path: Path,
        seed: int | None,
    ) -> str:
        """Generic HuggingFace Inference API text-to-video."""
        try:
            from huggingface_hub import InferenceClient
        except ImportError:
            print("[HF] huggingface_hub not installed; falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

        client = InferenceClient(api_key=self.api_key, base_url=self.base_url or None)
        try:
            video_bytes = client.text_to_video(
                prompt,
                model=self.model,
                negative_prompt=negative_prompt or "",
                num_frames=int(duration_sec * fps),
                fps=fps,
                width=width,
                height=height,
                seed=seed,
            )
            tmp = output_path.with_suffix(".tmp.mp4")
            tmp.write_bytes(video_bytes)
            self._conform_video(tmp, output_path, width, height, fps, duration_sec)
            tmp.unlink(missing_ok=True)
            return str(output_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[HF] T2V failed ({exc}); falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

    # ------------------------------------------------------------------
    # Image-to-video providers
    # ------------------------------------------------------------------
    def _generate_image_to_video(
        self,
        image_path: str,
        prompt: str,
        negative_prompt: str | None,
        duration_sec: float,
        width: int,
        height: int,
        fps: int,
        output_path: Path,
        seed: int | None,
    ) -> str:
        if self.provider == "svd":
            return self._svd_i2v(
                image_path, prompt, negative_prompt, duration_sec, width, height, fps, output_path, seed
            )
        if self.provider == "wan2_2":
            return self._wan2_2_i2v(
                image_path, prompt, negative_prompt, duration_sec, width, height, fps, output_path, seed
            )
        if self.provider == "cogvideox":
            return self._cogvideox_i2v(
                image_path, prompt, negative_prompt, duration_sec, width, height, fps, output_path, seed
            )
        if self.provider == "huggingface":
            return self._hf_i2v(
                image_path, prompt, negative_prompt, duration_sec, width, height, fps, output_path, seed
            )
        raise ValueError(f"Provider {self.provider} does not support image-to-video")

    def _svd_i2v(
        self,
        image_path: str,
        prompt: str,
        negative_prompt: str | None,
        duration_sec: float,
        width: int,
        height: int,
        fps: int,
        output_path: Path,
        seed: int | None,
    ) -> str:
        """Stable Video Diffusion image-to-video via HF Inference API."""
        try:
            from huggingface_hub import InferenceClient
        except ImportError:
            print("[SVD] huggingface_hub not installed; falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

        client = InferenceClient(api_key=self.api_key, base_url=self.base_url or None)
        try:
            image_bytes = Path(image_path).read_bytes()
            video_bytes = client.image_to_video(
                image=image_bytes,
                prompt=prompt,
                negative_prompt=negative_prompt or "",
                num_frames=int(duration_sec * fps),
                fps=fps,
                width=width,
                height=height,
                seed=seed,
                model=self.model,
            )
            tmp = output_path.with_suffix(".tmp.mp4")
            tmp.write_bytes(video_bytes)
            self._conform_video(tmp, output_path, width, height, fps, duration_sec)
            tmp.unlink(missing_ok=True)
            return str(output_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[SVD] I2V failed ({exc}); falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

    def _wan2_2_i2v(
        self,
        image_path: str,
        prompt: str,
        negative_prompt: str | None,
        duration_sec: float,
        width: int,
        height: int,
        fps: int,
        output_path: Path,
        seed: int | None,
    ) -> str:
        """Wan2.2 image-to-video."""
        try:
            from huggingface_hub import InferenceClient
        except ImportError:
            print("[Wan2.2] huggingface_hub not installed; falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

        client = InferenceClient(api_key=self.api_key, base_url=self.base_url or None)
        try:
            image_bytes = Path(image_path).read_bytes()
            video_bytes = client.image_to_video(
                image=image_bytes,
                prompt=prompt,
                negative_prompt=negative_prompt or "",
                num_frames=int(duration_sec * fps),
                fps=fps,
                width=width,
                height=height,
                seed=seed,
                model=self.model,
            )
            tmp = output_path.with_suffix(".tmp.mp4")
            tmp.write_bytes(video_bytes)
            self._conform_video(tmp, output_path, width, height, fps, duration_sec)
            tmp.unlink(missing_ok=True)
            return str(output_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[Wan2.2] I2V failed ({exc}); falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

    def _cogvideox_i2v(
        self,
        image_path: str,
        prompt: str,
        negative_prompt: str | None,
        duration_sec: float,
        width: int,
        height: int,
        fps: int,
        output_path: Path,
        seed: int | None,
    ) -> str:
        """CogVideoX image-to-video."""
        try:
            from huggingface_hub import InferenceClient
        except ImportError:
            print("[CogVideoX] huggingface_hub not installed; falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

        client = InferenceClient(api_key=self.api_key, base_url=self.base_url or None)
        try:
            image_bytes = Path(image_path).read_bytes()
            video_bytes = client.image_to_video(
                image=image_bytes,
                prompt=prompt,
                negative_prompt=negative_prompt or "",
                num_frames=int(duration_sec * fps),
                fps=fps,
                width=width,
                height=height,
                seed=seed,
                model=self.model,
            )
            tmp = output_path.with_suffix(".tmp.mp4")
            tmp.write_bytes(video_bytes)
            self._conform_video(tmp, output_path, width, height, fps, duration_sec)
            tmp.unlink(missing_ok=True)
            return str(output_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[CogVideoX] I2V failed ({exc}); falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

    def _hf_i2v(
        self,
        image_path: str,
        prompt: str,
        negative_prompt: str | None,
        duration_sec: float,
        width: int,
        height: int,
        fps: int,
        output_path: Path,
        seed: int | None,
    ) -> str:
        """Generic HF image-to-video."""
        try:
            from huggingface_hub import InferenceClient
        except ImportError:
            print("[HF] huggingface_hub not installed; falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

        client = InferenceClient(api_key=self.api_key, base_url=self.base_url or None)
        try:
            image_bytes = Path(image_path).read_bytes()
            video_bytes = client.image_to_video(
                image=image_bytes,
                prompt=prompt,
                negative_prompt=negative_prompt or "",
                num_frames=int(duration_sec * fps),
                fps=fps,
                width=width,
                height=height,
                seed=seed,
                model=self.model,
            )
            tmp = output_path.with_suffix(".tmp.mp4")
            tmp.write_bytes(video_bytes)
            self._conform_video(tmp, output_path, width, height, fps, duration_sec)
            tmp.unlink(missing_ok=True)
            return str(output_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[HF] I2V failed ({exc}); falling back to procedural.")
            return self._generate_procedural(prompt, duration_sec, width, height, fps, output_path, seed)

    # ------------------------------------------------------------------
    # Procedural fallback (existing craft paper renderer)
    # ------------------------------------------------------------------
    def _generate_procedural(
        self,
        prompt: str,
        duration_sec: float,
        width: int,
        height: int,
        fps: int,
        output_path: Path,
        seed: int | None,
    ) -> str:
        """Delegate to existing procedural craft paper renderer."""
        from step_d_render_qc import render_craft_paper_clip

        # Build a minimal shot dict for the procedural renderer
        shot = {
            "scene_id": "procedural",
            "motion_prompt": "slow push in",
            "lighting": "natural documentary daylight",
            "visual_prompt": prompt,
            "character_cast": [],
            "style": "craft_paper",
        }
        output_path.parent.mkdir(parents=True, exist_ok=True)
        n_frames = max(1, int(round(duration_sec * fps)))
        render_craft_paper_clip(shot, "documentary", output_path, width, height, n_frames, fps=fps)
        return str(output_path)

    # ------------------------------------------------------------------
    # Utilities
    # ------------------------------------------------------------------
    @staticmethod
    def _conform_video(
        input_path: Path,
        output_path: Path,
        width: int,
        height: int,
        fps: int,
        duration_sec: float,
    ) -> None:
        """Conform any model output to exact spec: resolution, fps, duration, yuv420p."""
        n_frames = max(1, int(round(duration_sec * fps)))
        cmd = [
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-i", str(input_path),
            "-vf",
            f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps},format=yuv420p",
            "-frames:v", str(n_frames),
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


__all__ = ["VideoBackend"]
