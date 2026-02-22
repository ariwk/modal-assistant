# Modal Voice Assistant — POC Spec

A proof-of-concept voice assistant to learn Modal. Speak → transcribe locally → LLM on Modal → TTS → hear response.

---

## Architecture

```
User speaks → [Local: VAD + Whisper] → transcription
                                            ↓
                                     [Modal: Qwen3-8B on A10G] → response text
                                            ↓
                                     [Modal: Kokoro TTS on A10G] → audio
                                            ↓
                                     [Local: playback]
```

**Key patterns:**
- Container warm-up fires in parallel with user speaking (health ping on VAD speech start)
- Voice transcription runs locally for privacy — only text leaves the machine
- Mic paused during playback to prevent feedback loops
- LLM responses optimized for TTS (plain spoken language, no emojis or formatting)

---

## Stack

| Component      | Choice                      | Runs on |
|----------------|-----------------------------|---------|
| Audio capture  | sounddevice (16kHz)         | Local   |
| VAD            | Silero VAD                  | Local   |
| STT            | faster-whisper (base, int8) | Local   |
| LLM            | Qwen3-8B via vLLM           | Modal   |
| TTS            | Kokoro (af_heart, 24kHz)    | Modal   |
| Audio playback | sounddevice                 | Local   |

---

## Constraints

- **Budget:** $30/month free Modal credits (~$1.10/hr on A10G)
- **Scaledown:** Container idles for 60 seconds before shutdown
- **Cold start:** ~2 minutes (model download + loading)
- **VRAM:** Qwen3-8B (~15.3GB) + Kokoro (~0.3GB) at 0.85 utilization on 24GB A10G
- **No idle burn:** Container scales to zero when not in use

---

## Done When

- Can have a multi-turn voice conversation through Modal ✓
- Container doesn't idle-burn credits ✓
- Latency feels conversational (response within a few seconds of finishing speaking) ✓
