"""Modal endpoint: Qwen3-8B (vLLM) + Kokoro TTS on A10G."""

import modal
from pydantic import BaseModel

MINUTE = 60

image = (
    modal.Image.from_registry(
        "nvidia/cuda:12.8.0-devel-ubuntu22.04", add_python="3.13"
    )
    .entrypoint([])
    .apt_install("espeak-ng", "clang")
    .uv_pip_install(
        "vllm",
        "kokoro",
        "soundfile",
        "fastapi[standard]",
    )
    .env({"VLLM_WORKER_MULTIPROC_METHOD": "spawn"})
)

app = modal.App("modal-assistant")


class GenerateRequest(BaseModel):
    text: str
    history: list[dict] = []


SYSTEM_PROMPT = (
    "You are a helpful voice assistant. You have full access to the conversation "
    "history provided in this chat. When the user asks about previous messages, "
    "refer to the conversation history above. Keep responses concise and natural "
    "for spoken conversation — one to three sentences unless more detail is asked for. "
    "Your responses will be converted to speech via TTS, so use only plain spoken "
    "language. No emojis, markdown, bullet points, code blocks, or special characters."
)


@app.cls(image=image, gpu="A10G", scaledown_window=MINUTE)
class Assistant:
    @modal.enter()
    def setup(self):
        from vllm import LLM

        # Load vLLM first — before any other torch/CUDA imports
        self.llm = LLM(
            model="Qwen/Qwen3-8B",
            gpu_memory_utilization=0.85,
            enforce_eager=True,
            max_model_len=2048,
        )

        from kokoro import KPipeline

        self.tts = KPipeline(lang_code="a")
        self.voice = "af_heart"

    @modal.fastapi_endpoint(method="POST")
    async def generate(self, req: GenerateRequest):
        import io

        import numpy as np
        import soundfile as sf
        from fastapi.responses import Response
        from vllm import SamplingParams

        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(req.history)
        messages.append({"role": "user", "content": req.text})
        print(f"[generate] {len(req.history)} history msgs, user: {req.text!r}")

        params = SamplingParams(max_tokens=512, temperature=0.7)
        output = self.llm.chat(
            messages,
            sampling_params=params,
            chat_template_kwargs={"enable_thinking": False},
        )
        response_text = output[0].outputs[0].text

        segments = []
        for _, _, audio in self.tts(response_text, voice=self.voice):
            if audio is not None:
                segments.append(audio.numpy())
        full_audio = np.concatenate(segments)

        buf = io.BytesIO()
        sf.write(buf, full_audio, samplerate=24000, format="WAV")
        wav_bytes = buf.getvalue()

        from urllib.parse import quote

        return Response(
            content=wav_bytes,
            media_type="audio/wav",
            headers={"X-Response-Text": quote(response_text)},
        )

    @modal.fastapi_endpoint()
    async def health(self):
        return {"status": "ok"}
