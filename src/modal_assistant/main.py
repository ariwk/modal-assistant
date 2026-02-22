"""Main conversation loop: mic → VAD → Whisper → Modal → playback."""

from __future__ import annotations

import os
import sys

import numpy as np
import torch

from modal_assistant.audio import AudioIO
from modal_assistant.client import ModalClient
from modal_assistant.transcribe import Transcriber
from modal_assistant.vad import SpeechDetector


def main() -> None:
    generate_url = os.environ.get("MODAL_GENERATE_URL")
    health_url = os.environ.get("MODAL_HEALTH_URL")
    if not generate_url or not health_url:
        print(
            "Set MODAL_GENERATE_URL and MODAL_HEALTH_URL to the deployed Modal endpoint URLs.\n"
            "Example:\n"
            "  export MODAL_GENERATE_URL=https://<app>--modal-assistant-assistant-generate.modal.run\n"
            "  export MODAL_HEALTH_URL=https://<app>--modal-assistant-assistant-health.modal.run"
        )
        sys.exit(1)

    print("Loading models…")
    audio = AudioIO()
    vad = SpeechDetector()
    whisper = Transcriber()
    client = ModalClient(generate_url, health_url)

    history: list[dict] = []
    buffer: list[np.ndarray] = []
    speaking = False

    print("Listening — speak and pause to send. Ctrl+C to quit.")
    audio.start()
    try:
        while True:
            chunk = audio.get_chunk()
            if chunk is None:
                continue

            event = vad(torch.from_numpy(chunk))

            if event == "start":
                speaking = True
                buffer.clear()
                buffer.append(chunk)
                client.warm_up()
            elif speaking:
                buffer.append(chunk)
                if event == "end":
                    speaking = False
                    vad.reset()

                    recording = np.concatenate(buffer)
                    text = whisper.transcribe(recording)
                    if not text.strip():
                        continue

                    print(f"You: {text}")
                    print(f"  [history: {len(history)} messages]")
                    wav_bytes, response_text = client.generate(text, history)
                    print(f"Assistant: {response_text}")

                    history.append({"role": "user", "content": text})
                    history.append({"role": "assistant", "content": response_text})

                    # Stop mic during playback to prevent feedback loop
                    audio.stop()
                    audio.play_wav(wav_bytes)
                    vad.reset()
                    audio.drain()
                    audio.start()
    except KeyboardInterrupt:
        print("\nBye!")
    finally:
        audio.stop()
        client.close()


if __name__ == "__main__":
    main()
