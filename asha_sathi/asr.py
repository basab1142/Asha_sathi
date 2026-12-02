"""Speech-to-text. One public function: transcribe(audio_bytes, mime_type) -> str.

Backends:
  - "gemini" (default): cloud, free tier, handles OGG directly. Use synthetic samples only.
  - "indicconformer": TODO (step 2). Local AI4Bharat model; keeps data on the laptop.
      * Convert OGG -> 16 kHz mono WAV with `to_wav16k` below.
      * See https://huggingface.co/ai4bharat (IndicConformer multilingual, Bengali 'bn').
"""
from __future__ import annotations

import os
import subprocess
import tempfile

from . import llm

ASR_BACKEND = os.getenv("ASR_BACKEND", "gemini")


def transcribe(audio: bytes, mime_type: str = "audio/ogg") -> str:
    if ASR_BACKEND == "gemini":
        return llm.transcribe(audio, mime_type)
    if ASR_BACKEND == "indicconformer":
        raise NotImplementedError("Step 2: implement local IndicConformer backend")
    raise ValueError(f"Unknown ASR_BACKEND={ASR_BACKEND!r}")


def to_wav16k(audio: bytes, suffix: str = ".ogg") -> bytes:
    """OGG/Opus voice note -> 16 kHz mono 16-bit WAV, via ffmpeg (for local ASR backends)."""
    with tempfile.TemporaryDirectory() as d:
        src, dst = os.path.join(d, "in" + suffix), os.path.join(d, "out.wav")
        with open(src, "wb") as f:
            f.write(audio)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src,
                        "-ar", "16000", "-ac", "1", "-sample_fmt", "s16", dst], check=True)
        with open(dst, "rb") as f:
            return f.read()
