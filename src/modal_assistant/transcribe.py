"""Local: faster-whisper STT."""

from __future__ import annotations

import numpy as np
from faster_whisper import WhisperModel

SAMPLE_RATE = 16000


class Transcriber:
    """Wraps faster-whisper base model for speech-to-text."""

    def __init__(self) -> None:
        self._model = WhisperModel("base", device="cpu", compute_type="int8")

    def transcribe(self, audio: np.ndarray) -> str:
        """Transcribe 16kHz float32 audio to text."""
        segments, _ = self._model.transcribe(audio, language="en")
        return " ".join(seg.text.strip() for seg in segments)
