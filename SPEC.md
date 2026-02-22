# Modal Voice Assistant — POC Spec

A proof-of-concept voice assistant to learn Modal. Speak → transcribe locally → LLM on Modal → TTS → hear response.

---

## Architecture

```
User speaks → [Local: VAD + Whisper] → transcription
                                            ↓
                                     [Modal: Qwen 3 on A10G] → response text
                                            ↓
                                     [Modal: Kokoro TTS on A10G] → audio
                                            ↓
                                     [Local: playback]
```

**Key pattern:** When a conversation starts, fire off Modal container initialization in parallel with the user speaking. By the time Whisper finishes transcribing, the container should be warm.

---

## Stack

| Component      | Choice               | Runs on |
|----------------|----------------------|---------|
| Audio capture  | sounddevice          | Local   |
| VAD            | Silero VAD           | Local   |
| STT            | Whisper (small/base) | Local   |
| LLM            | Qwen 3 (7B) on A10G | Modal   |
| TTS            | Kokoro               | Modal   |
| Audio playback | sounddevice          | Local   |

---

## Constraints

- **Budget:** $30/month free Modal credits (~$1.10/hr on A10G)
- **Session lifecycle:** Container starts on conversation begin, shuts down on conversation end
- **No idle burn:** Container must not stay alive when not in use

---

## Phases

### Phase 1: Modal Endpoint
- [ ] Deploy Qwen 3 7B on Modal with A10G
- [ ] Define API: send text, receive audio
- [ ] Measure cold start time and inference latency
- [ ] Implement container startup/shutdown lifecycle

### Phase 2: Local Voice Pipeline
- [ ] Capture audio from microphone
- [ ] Detect speech end with VAD (Silero)
- [ ] Transcribe with Whisper locally
- [ ] Play received audio

### Phase 3: Wire It Together
- [ ] Connect pipeline: voice → Whisper → Modal (LLM + TTS) → playback
- [ ] Start Modal container in parallel with user speaking
- [ ] Maintain conversation history (send context each turn)
- [ ] Handle basic errors (Modal timeout, network drop)

---

## Done When

- Can have a multi-turn voice conversation through Modal
- Container doesn't idle-burn credits
- Latency feels conversational (response within a few seconds of finishing speaking)
