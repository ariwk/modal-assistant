"""Local: sounddevice mic capture + playback."""

from __future__ import annotations

import io
import queue

import numpy as np
import sounddevice as sd
import soundfile as sf

CAPTURE_RATE = 16000
BLOCK_SIZE = 512  # matches VAD chunk size


class AudioIO:
    """Mic capture (16kHz) and WAV playback."""

    def __init__(self) -> None:
        self._queue: queue.Queue[np.ndarray] = queue.Queue()
        self._stream: sd.InputStream | None = None

    def start(self) -> None:
        self._stream = sd.InputStream(
            samplerate=CAPTURE_RATE,
            channels=1,
            dtype="float32",
            blocksize=BLOCK_SIZE,
            callback=self._callback,
        )
        self._stream.start()

    def stop(self) -> None:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None

    def get_chunk(self, timeout: float = 0.1) -> np.ndarray | None:
        try:
            return self._queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def drain(self) -> None:
        """Discard any queued audio chunks."""
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break

    def play_wav(self, wav_bytes: bytes) -> None:
        data, rate = sf.read(io.BytesIO(wav_bytes), dtype="float32")
        sd.play(data, samplerate=rate)
        sd.wait()

    def _callback(
        self,
        indata: np.ndarray,
        frames: int,
        time_info: object,
        status: sd.CallbackFlags,
    ) -> None:
        self._queue.put(indata[:, 0].copy())
