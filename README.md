# Ustaad: voice-first knowledge and action agent for field technicians

Ustaad ("master craftsman") is a real-time, voice-to-voice assistant built on the **Gemini Live API**
(native audio). XYZ Field Services technicians ask it about a fault in Hindi, Tamil, English or a mix.
Ustaad answers by voice from a **knowledge graph** of manuals, tickets, chats and confirmed field
fixes. It cites its sources and never names another client. A technician can raise a work order by
voice, after a spoken read-back. When a technician says what they fixed, Ustaad saves it, so the
next technician at another client gets that fix. No model is retrained; the knowledge base is what
improves.

```
Browser (React) ⇄ WSS (PCM16 16 kHz up, 24 kHz down + JSON) ⇄ FastAPI ⇄ Gemini Live (gemini-3.8-live)
                                                                 └─ tools → SQLite knowledge graph + MOCK ticketing
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DECISIONS.md](docs/DECISIONS.md),
[docs/UNVERIFIED.md](docs/UNVERIFIED.md) and [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md).

## What is real and what is mocked

| Part | Status |
|---|---|
| Gemini Live bridge (audio, transcripts, barge-in, tools, compression, resumption, goAway reconnect) | **real** code against google-genai 3.6.1; tested with a fake session; **not yet run against the live service** (no credentials in the build environment) |
| Knowledge graph, retrieval, masking, learning loop, superseding, confidence | **real**, with 52 offline tests |
| Ticketing (work orders) | **MOCK**: a SQLite table behind a `TicketingClient` protocol, labelled "MOCK system" in the UI |
| `LIVE_MODE=mock` | **MOCK** model: an offline rule-based stand-in for Gemini (English text only), labelled "MOCK model" in the header. For UI and pipeline checks without credentials |
| Seed data (4 clients, 4 technicians, 4 manuals, 6 tickets, 5 chats) | fictional |

## Quick start (about 10 minutes)

Requirements: Python 3.11+, Node 20+ (tested with Python 3.15 and Node 24), Chrome.

### 1. Install

```powershell
cd ustaad
python -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements-dev.txt
cd frontend; npm ci; npm run build; cd ..
```

(macOS or Linux: use `.venv/bin/python`, or `make install build`.)

### 2. Try it with no credentials (MOCK model)

```powershell
cd backend
..\.venv\Scripts\python -m app --mock
```

Open http://localhost:8000, press **Start**, then type the "(mock)" lines from the **Demo script**
drawer (each line has a Send button). This exercises the whole pipeline: tools, graph, masking,
learning, work orders, gaps and metrics. Mock mode cannot hear audio.

### 3. Run with Gemini

```powershell
copy .env.example .env
```

Choose one option in `.env`:

- **Vertex AI (recommended):** set `GOOGLE_GENAI_USE_VERTEXAI=true`, `GOOGLE_CLOUD_PROJECT` and
  `GOOGLE_CLOUD_LOCATION`, then run `gcloud auth application-default login`. Your account needs the
  Vertex AI User role, and the Vertex AI API must be enabled in the project.
- **Gemini API key:** set `GOOGLE_GENAI_USE_VERTEXAI=false` and `GOOGLE_API_KEY`. Check that your
  `LIVE_MODEL` exists on the Gemini API (see UNVERIFIED.md).

Check the connection, then start the server:

```powershell
.venv\Scripts\python scripts\live_hello.py
```

```powershell
cd backend
..\.venv\Scripts\python -m app
```

Open http://localhost:8000 in Chrome (localhost counts as a secure context, so the mic works), wear
a headset, and press **Start**. To use a phone, deploy (below) or serve over HTTPS: the microphone
needs HTTPS outside localhost.

For frontend development, run `npm run dev` in `frontend/` and open http://localhost:5173. Vite proxies
`/api` and `/ws` to :8000.

### 4. Reset the knowledge base before a demo

```powershell
cd backend
..\.venv\Scripts\python -m app.kg.ingest --no-llm --reset
```

`python -m app.kg.ingest` (without `--no-llm`) re-extracts entities from the documents with
`EXTRACTION_MODEL` using structured JSON output. Bad or failed extractions fall back to rule-based
extraction, and the pipeline never crashes.

## Tests and evaluation

```powershell
cd backend
..\.venv\Scripts\python -m pytest
```

```powershell
.venv\Scripts\python eval\run_eval.py --offline
```

```powershell
.venv\Scripts\python eval\run_eval.py --mock
```

```powershell
.venv\Scripts\python eval\run_eval.py --live
```

- `pytest`: 52 offline tests. They cover tools and validation, the confirmation guard, graph schema and ingest,
  dedup, expansion depth, ranking, superseding, confidence, **the Person 1 → Person 4 loop**, a
  **privacy regression** (every query × every client, scanned for every other client's names),
  **prompt injection** (a poisoned manual chunk does not cause a write), and a **WebSocket protocol**
  test with a fake Live session (audio relay, interruption, tool round trip, reconnect on goAway,
  limits, auth, origin, rate limit). It also runs the full demo in mock mode.
- `eval/run_eval.py`: offline retrieval accuracy (52 questions in 5 languages), the mock pipeline, or a live
  run with spoken-answer checks, 20 scripted jobs (ask → work order → log fix), latency, usage and
  cost. Reports go to `eval/report_<mode>.md`, and the latest headline appears at `GET /api/metrics`.

## Deploy to Cloud Run

```bash
PROJECT_ID=your-project REGION=us-central1 ./infra/deploy_cloud_run.sh
```

See [infra/README.md](infra/README.md). The deploy uses a service account with `roles/aiplatform.user`
and ADC, gets the demo token from Secret Manager, and sets a 3600 s timeout, 1 minimum instance and session
affinity. HTTPS and WSS come from Cloud Run.

## Install as an app (PWA)

Ustaad is a Progressive Web App, so technicians can put it on the phone's home screen and open it
full screen like a native app.

- **Android / desktop Chrome or Edge:** open the site and press **Install app** in the top bar (or use
  the browser's install icon). On iPhone: **Share**, then **Add to Home Screen**.
- **Opens without signal:** the service worker (`frontend/pwa/sw.template.js`, generated into
  `dist/sw.js` at build time) precaches the app shell (about 1 MB: page, JS, CSS, fonts, icons). The
  site and technician lists are remembered on the device. Answers, work orders and learning still
  need the server: the app says so and reconnects by itself when the signal returns.
- **Never cached:** `/api/*`, `/ws` and `/healthz`, so data is never stale and the voice stream always
  goes to the server.
- **Updates:** a new build shows **Update now** in the top bar. The app never swaps versions in the
  middle of a voice session without asking.
- Requires HTTPS (or `localhost`), which the microphone needs anyway. The service worker registers
  only in production builds (`npm run build`), not on the Vite dev server.
- Icons are drawn by `scripts/make_icons.py` (no image library needed); the manifest is
  `frontend/public/manifest.webmanifest`, with a "Start talking" home-screen shortcut.

## Security and privacy

- The browser talks only to this backend. Credentials stay on the server, and nothing secret is in the frontend.
- Cross-client masking happens in the retrieval layer, for both the model payload and the browser
  graph. It is covered by tests.
- Writes need `confirmed=true`, enforced in code. Every argument is validated, SQL is parameterized,
  and lengths are limited.
- Retrieved text is treated as data. Instruction-like sentences are neutralized, and the system
  prompt says so.
- WebSocket: optional shared token (`DEMO_AUTH_TOKEN`), origin check, per-IP connection rate limit,
  frame size limit, idle and session time caps. CORS is limited to `ALLOWED_ORIGINS`.
- Logs are JSON with a session ID. Audio and transcripts are never logged unless `DEBUG_TRANSCRIPTS=true`.

## Repository layout

```
backend/app/{main,config,metrics,logging_setup}.py
backend/app/live/{bridge,session,prompts}.py
backend/app/tools/{registry,search_knowledge,create_work_order,log_fix_note,record_fix_outcome,flag_knowledge_gap,ticketing,validation,context}.py
backend/app/kg/{schema.sql,store,retrieval,learning,masking,ingest,text,ids}.py
backend/data/{manuals/*.md,tickets.json,chats.json,seed_graph.json}
backend/tests/   backend/Dockerfile
frontend/src/{App.tsx,api.ts,types.ts,audio/,ws/,components/}
eval/{golden.jsonl,jobs.jsonl,run_eval.py,noise/,audio/}
infra/{deploy_cloud_run.sh,cloudbuild.yaml,README.md}
scripts/{live_hello.py,dev_mock.py}
docs/{ARCHITECTURE,DECISIONS,UNVERIFIED,DEMO_SCRIPT}.md
```

The earlier prototype is kept unchanged in `ustaad/ustaad/` for reference.

## Known limitations

- Not yet run against the real Live API, a real microphone or a phone. Per-language speech quality,
  noise robustness and real latency are unmeasured; see UNVERIFIED.md for how to measure them.
- The offline accuracy (52/52) is **in-sample**: I wrote the golden set together with the seed data. Treat
  it as a regression check, not a benchmark.
- Retrieval is lexical plus graph-based. It relies on the Live model turning the question into a good
  English query.
- Without an LLM in the loop, fix-note normalization is light (lower-casing, fuzzy matching). Paraphrases
  that are far apart can create duplicate symptoms.
- The SQLite state on Cloud Run is per instance and lost on restart (demo scope).
- Cost needs the `PRICE_*` constants. Whether `usage_metadata` is cumulative is unverified.
