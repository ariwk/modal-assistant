# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
uv sync                                          # Install dependencies
uv run modal-assistant                            # Run the voice assistant (requires env vars below)
uv run modal deploy src/modal_assistant/remote.py # Deploy Modal endpoint
```

**Required env vars for running locally (URLs from `modal deploy` output):**
```bash
export MODAL_GENERATE_URL=https://<your-app>--modal-assistant-assistant-generate.modal.run
export MODAL_HEALTH_URL=https://<your-app>--modal-assistant-assistant-health.modal.run
```

## Architecture

Split into **local** (runs on your machine) and **remote** (runs on Modal A10G GPU). Voice transcription is local for privacy — only text is sent to Modal.

**Local pipeline** (`main.py` orchestrates): mic capture (16kHz) → Silero VAD speech detection → faster-whisper STT → HTTP POST to Modal → WAV playback. Mic is stopped during playback to prevent feedback loops.

**Remote endpoint** (`remote.py`): Single `@app.cls` on A10G with Qwen3-8B (vLLM) + Kokoro TTS. POST `/generate` accepts `{text, history}`, returns WAV bytes with URL-encoded response text in `X-Response-Text` header. GET `/health` for warm-up pings. LLM responses are optimized for TTS output (no emojis, markdown, or special characters).

**Warm-up pattern**: VAD speech start triggers a background health ping so the Modal container warms while the user is still speaking.

## Key Constraints

- `remote.py` runs Python 3.13 on Modal (vLLM doesn't support 3.14 yet); local code runs 3.14
- `remote.py` dependencies are installed in the Modal image, not locally — only `modal` and `pydantic` are in the dev dependency group for `modal deploy` to parse the file
- vLLM must be imported before Kokoro in `setup()` to avoid CUDA fork issues
- `VLLM_WORKER_MULTIPROC_METHOD=spawn` is required in the Modal image env
- `gpu_memory_utilization=0.85` — Qwen3-8B uses ~15.3GB of 24GB A10G; lowering causes OOM for KV cache
- Response text in `X-Response-Text` header must be URL-encoded (HTTP headers are latin-1 only)
- Audio rates: capture 16kHz (VAD + Whisper), Kokoro output 24kHz
- VAD chunk size must be exactly 512 samples at 16kHz
- Container scaledown is 60 seconds; cold start takes ~2 minutes (model download + load)
- HTTP client timeout is 300s to accommodate cold starts
