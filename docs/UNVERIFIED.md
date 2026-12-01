# What is not verified, and how to verify it

Status as of 2026-11-30. I built this without Google Cloud credentials, a microphone or Docker in the
build environment. Everything below is either configurable or labelled.

## Verified

| Item | How |
|---|---|
| `gemini-3.8-live` is listed as **Generally available** and **Recommended** on Vertex AI, with the bare ID (no `models/` prefix) | Vertex AI Live API overview page, read 2026-11-30 |
| Audio formats: input raw PCM16 16 kHz LE, output raw PCM16 24 kHz LE | same page |
| Live config field names: `response_modalities`, `system_instruction`, `tools`, `input_audio_transcription`, `output_audio_transcription`, `context_window_compression{trigger_tokens, sliding_window{target_tokens}}`, `session_resumption{handle}`; server messages `go_away.time_left`, `session_resumption_update{new_handle, resumable}`, `server_content{interrupted, turn_complete, input_transcription, output_transcription, model_turn}`, `tool_call.function_calls`, `usage_metadata` | Introspected from the installed **google-genai 3.6.1** (`types.LiveConnectConfig.model_fields`); `tests/test_ws.py::test_config_builds_with_installed_sdk` builds the config |
| Session limits: about 15 min audio-only without compression; goAway about 60 s before the end; resumption is off by default | "Start and manage live sessions" page |
| `gemini-3.8-flash` is stable with structured JSON output | Firebase AI Logic model table |

## Not verified: needs your credentials or a device

| Item | Why it matters | How to check |
|---|---|---|
| **Real Live round trip** (M0 "hello") | the whole app | `python scripts/live_hello.py`, then `python scripts/live_hello.py --tools` |
| **Regions** that serve `gemini-3.8-live` on Vertex AI; whether `global` works | wrong region = connect error | The docs show a regional endpoint `{LOCATION}-aiplatform.googleapis.com` but list no regions. Try `GOOGLE_CLOUD_LOCATION=us-central1` first and check the console's model page |
| `gemini-3.8-live` on the **Gemini API** (API key path) | Option B in `.env` | The ai.google.dev pages returned 403 to my fetcher. Firebase lists only preview Live models for the Developer API. Check AI Studio's model list |
| Retirement dates (2.5 native-audio on Vertex 13 Dec 2026; Gemini API previews 17 Nov 2026) | do not use old IDs | Firebase's table shows no shutdown date for them. Check Google's model-versions page. The app uses `LIVE_MODEL` only |
| Typed text input method (`send_realtime_input(text=)` vs `send_client_content`) | text fallback | Both exist in SDK 3.6.1. The docs show `send_client_content` examples for 2.5 and `send_context_update` for 3.8 system changes. Toggle `LIVE_TEXT_INPUT_METHOD` if text gets no reply |
| Whether `usage_metadata` is **per message or cumulative** | cost numbers | We log every message and sum. If it is cumulative, cost is overstated. Compare against Cloud Billing for a known session |
| Thinking tokens billed at the text-output rate | cost | single forum report; `metrics.usage_cost` adds them to text output |
| Tool-call pause and tool latency in a live session | turn-taking | Tools measure 2-20 ms locally (`eval/report_offline.md`). Watch the tool log's latency column live |
| **Per-language quality** (Hindi, Tamil, Hinglish, Tanglish), code-switching, accents | core demo | `python eval/run_eval.py --live` (52 text questions in 5 languages) plus recorded clips (`eval/audio/README.md`) |
| **Noise robustness** | plant floor | Record noisy clips with the "Play factory noise" button running, or mix `frontend/public/factory-noise.wav` in. Then run `--audio` |
| **Barge-in** feel and echo with open mic on a phone speaker | demo step 4 | Use a headset. Echo cancellation is on, but speaker echo can still trigger VAD |
| First-audio latency (real numbers) | badge, metrics | Only mock numbers exist so far (about 180 ms, which reflects the mock's built-in delay and is not a real measurement). Run `--live` |
| 58-minute disconnects even with compression (forum report) | long sessions | the reconnect path is tested with a fake goAway; untested against the real service |
| Affective dialog | not used | reported as 2.5-only; we do not depend on it |
| Proactive audio | not used | not needed for the demo |
| Multilingual **embedding** model ID | optional retrieval boost (section 6.4.7) | not found on the pages I could read. Not implemented, because FTS5 plus the graph is the default |
| **Docker build and Cloud Run deploy** | M7 | Docker was not available here. Run `docker build -f backend/Dockerfile .` and `infra/deploy_cloud_run.sh` |
| Cloud Run flags: max request timeout 3600 s, `--session-affinity`, WebSocket support | long audio sessions | written from Cloud Run knowledge; check `gcloud run deploy --help` |
| Microphone capture on iOS Safari and Firefox (16 kHz context fallback) | phones | The worklet resamples from any rate. Untested on devices: the in-app test browser blocks the mic |
| Exact Vertex AI API name in the console ("Vertex AI API" / "Agent Platform") | setup | the script enables `aiplatform.googleapis.com` |
| Price constants | cost per resolved query | `PRICE_*` placeholders are 0. Copy values from the pricing page |
| PWA install prompt (`beforeinstallprompt`) on Android Chrome and desktop Chrome/Edge; "Add to Home Screen" on iOS Safari; maskable icon cropping on Android launchers | installing the app | Verified in the in-app browser: manifest and icons load, the service worker activates and controls the page, 29 shell entries are precached, the app opens with the server stopped, "Update now" swaps versions and deletes the old cache, and the app reconnects without a reload when the server returns. The install prompt itself is not available in that browser: check it on a phone over HTTPS (Chrome DevTools > Application > Manifest shows installability) |

