"""Local: Silero VAD speech detection."""

from __future__ import annotations

from typing import Literal

import torch
from silero_vad import VADIterator, load_silero_vad

SAMPLE_RATE = 16000
CHUNK_SIZE = 512  # 32ms at 16kHz — only supported size


class SpeechDetector:
    """Feed float32 audio chunks, get speech boundary events."""

    def __init__(self, min_silence_ms: int = 500) -> None:
        model = load_silero_vad()
        self._vad = VADIterator(
            model,
            sampling_rate=SAMPLE_RATE,
            min_silence_duration_ms=min_silence_ms,
        )

    def __call__(self, chunk: torch.Tensor) -> Literal["start", "end"] | None:
        result = self._vad(chunk, return_seconds=True)
        if result is None:
            return None
        if "start" in result:
            return "start"
        if "end" in result:
            return "end"
        return None

    def reset(self) -> None:
        self._vad.reset_states()
