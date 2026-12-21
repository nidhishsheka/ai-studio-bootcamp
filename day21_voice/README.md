# Day 21 — Voice pipeline (STT → grounded answer → TTS)

```bash
bash day21_voice/make_clips.sh          # Mac: makes 5 test clips with built-in voices (record real ones too)
python day21_voice/voice_loop.py        # needs SARVAM_API_KEY + ANTHROPIC_API_KEY -> writes latency.md
```

**One turn:** audio → **STT** (Sarvam Saaras v4 in `codemix` mode, so English words inside Tamil speech stay as English; or Deepgram Nova-3 `language=multi`) → **Day 10 RAG** (the same guardrails, refusal and citations) → strip the `[1]` markers and say the source once ("Source: AeroVent V300 manual, page 1.") → **TTS** (Sarvam Bulbul v4 Flash, Tamil or Indian English chosen from the answer's script; or Deepgram Aura-2 for English).

**Measured per clip:** ms for each stage, total, and **WER** (word error rate) against the sentence that was actually spoken. WER makes "Tamil transcription is weak" a number you can compare between providers.

**Latency budget** (target: under ~2.5 s from end of speech to the start of the reply):

| Stage | Where the time goes | How to cut it |
|---|---|---|
| STT | uploading + transcribing the whole clip | streaming STT (send audio while the person speaks) |
| LLM | retrieval (ms) + the model writing the answer | shorter answers (`max_tokens`), stream the text into TTS sentence by sentence |
| TTS | generating the whole audio file | streaming TTS: start playing the first sentence immediately |

Expect the LLM stage to dominate. The quickest win is shorter spoken answers, because voice users don't want 120 words read out anyway.

**Not built yet (next steps):** turn-taking and barge-in (stopping playback when the user starts talking) need streaming audio, not files. Slot filling (hospital, equipment, urgency) can reuse the Day 5 triager on the transcript.

`latency.md` is written by `voice_loop.py` when you run it with your keys. No latency numbers are committed until then, because these stages can't be timed without the real providers.
