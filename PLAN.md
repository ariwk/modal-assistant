# Implementation Plan: Modal Voice Assistant POC

## Context

Build a POC voice assistant to learn Modal. The pipeline: speak → local Whisper STT → Modal (Qwen3-8B LLM + Kokoro TTS on A10G) → play audio response. Budget: $30/month free Modal credits. Uses `uv` for all package management.

## Project Structure

```
src/modal_assistant/
    __init__.py          # empty
    remote.py            # Modal endpoint: Qwen3-8B (vLLM) + Kokoro TTS
    audio.py             # Local: sounddevice mic capture + playback
    vad.py               # Local: Silero VAD speech detection
    transcribe.py        # Local: faster-whisper STT
    client.py            # Local: httpx client for Modal endpoint
    main.py              # Local: main conversation loop
```

## Step 1: Update `pyproject.toml`

- Set `requires-python` to `">=3.12"`
- Add local dependencies: `silero-vad`, `faster-whisper`, `sounddevice`, `soundfile`, `numpy`, `httpx`
- Add `modal` and `pydantic` in dev dependency group (needed for `modal deploy`)
- Add script entry point: `modal-assistant = "modal_assistant.main:main"`
- Add hatchling build system with src layout
- Run `uv sync` to create venv and lockfile

## Step 2: Modal endpoint (`remote.py`)

Single `@app.cls` on A10G with both models loaded in `@modal.enter()`:

- **Image:** CUDA 12.8 base, Python 3.13, espeak-ng, clang, vllm, kokoro, soundfile, fastapi
- **vLLM:** Qwen3-8B, `gpu_memory_utilization=0.85`, `enforce_eager=True`, `max_model_len=2048`
- **Kokoro:** `KPipeline(lang_code='a')`, voice `af_heart`, outputs 24kHz float32
- **POST `/generate`:** Takes `{"text": "...", "history": [...]}`, returns WAV bytes + URL-encoded `X-Response-Text` header
- **GET `/health`:** Returns OK, used for warm-up pings
- **`scaledown_window=60`:** 1 min idle before shutdown
- **Env:** `VLLM_WORKER_MULTIPROC_METHOD=spawn` (required for CUDA in Modal containers)
- **Import order:** vLLM before Kokoro in `setup()` to avoid CUDA fork issues
- Qwen3 thinking mode disabled via `enable_thinking=False`
- System prompt optimized for TTS output (plain spoken language only)
- Deploy with: `uv run modal deploy src/modal_assistant/remote.py`

## Step 3: Local modules (`vad.py`, `transcribe.py`, `audio.py`, `client.py`)

- **`vad.py`:** `SpeechDetector` wrapping Silero `VADIterator`. Float32 chunks → `"start"` / `"end"` / `None`
- **`transcribe.py`:** `Transcriber` wrapping faster-whisper `base` model, CPU, int8. Float32 numpy 16kHz → text. Runs locally for privacy.
- **`audio.py`:** `AudioIO` class. Capture: sounddevice InputStream 16kHz, blocksize=512, queue. Playback: `sd.play()` from WAV bytes. `drain()` to clear stale chunks after playback.
- **`client.py`:** `ModalClient` with separate generate/health URLs. `generate()` → `(wav_bytes, response_text)`. `warm_up()` → fire-and-forget GET `/health`. 300s timeout for cold starts.

## Step 4: Main loop (`main.py`)

1. Capture audio chunks from queue
2. Feed each chunk to VAD
3. On speech `"start"` → buffer chunks + fire warm-up ping in background thread
4. On speech `"end"` → concatenate → Whisper transcribe → POST to Modal → stop mic → play WAV → restart mic
5. Track conversation history via `X-Response-Text` header (URL-decoded)
6. Loop until Ctrl+C
7. Endpoint URLs from `MODAL_GENERATE_URL` and `MODAL_HEALTH_URL` env vars
8. Run with: `uv run modal-assistant`

## Step 5: Deploy and test

1. `uv sync` — install all dependencies
2. `uv run modal deploy src/modal_assistant/remote.py` — deploy endpoint
3. Test with curl: `curl -X POST <url>/generate -H 'Content-Type: application/json' -d '{"text":"hello","history":[]}' -o test.wav`
4. `uv run modal-assistant` — full end-to-end test

## Key Technical Details

- **Privacy:** Voice transcription is local — only text is sent to Modal
- **Feedback prevention:** Mic stops during playback, queue drained, VAD reset before restarting
- **Parallel warm-up:** VAD speech start triggers background health ping so container warms while user speaks
- **VRAM:** Qwen3-8B (~15.3GB) + Kokoro-82M (~0.3GB) at 0.85 utilization on A10G 24GB
- **If OOM:** Reduce `max_model_len` to 1024, or switch to Qwen3-4B
- **Audio rates:** Capture 16kHz (VAD + Whisper), playback 24kHz (Kokoro)
- **Header encoding:** Response text URL-encoded in `X-Response-Text` (HTTP headers are latin-1 only)
