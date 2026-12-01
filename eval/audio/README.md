# Recorded audio clips (for `run_eval.py --live --audio eval/audio`)

No clips are bundled: they need real speakers. Record about 10 clips:

- Format: WAV, **16 kHz, mono, 16-bit PCM**. Example conversion: `ffmpeg -i in.m4a -ar 16000 -ac 1 -sample_fmt s16 q04.wav`.
- Mix: 4 Hinglish or Hindi, 4 Tamil or Tanglish, 2 English. At least 4 clips should be **noisy**: record
  them while `frontend/public/factory-noise.wav` plays from a speaker about 1 m away.
- Each clip is one question from `golden.jsonl`, spoken naturally.

Then write `eval/audio/manifest.jsonl`:

```json
{"file": "q04_hinglish.wav", "golden_id": "q04", "noisy": false}
{"file": "q05_tanglish_noisy.wav", "golden_id": "q05", "noisy": true}
```

Run: `python eval/run_eval.py --live --audio eval/audio`. The clips are streamed in real time as
100 ms frames, followed by 1.5 s of silence so the server's VAD ends the turn.
