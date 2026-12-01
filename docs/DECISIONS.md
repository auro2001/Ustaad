# Decisions

Short records of choices made without asking, so they can be revisited.

1. **Repository location.** The new project lives in `ustaad/` next to the earlier prototype, which
   I left untouched in `ustaad/ustaad/`. The prototype's seed fixes were reused as the seed graph.
2. **Run all milestones in one go.** The build prompt says to stop after M0, but the user asked for a
   complete build. I ran every milestone and ran the test suite after each one.
3. **SQLite + FTS5 + hand-rolled graph** instead of a graph database. It has zero infrastructure, it
   is deterministic in tests, and tools take under 20 ms. `kg/store.py` is the only module that
   touches SQL, so Postgres or AlloyDB can replace it later.
4. **Retrieval ranking is lexical plus graph-based, with no embeddings.** It is deterministic, fast
   and testable offline. The Live model translates Hindi and Tamil into an English `query`. The
   optional embedding stage (spec 6.4.7) is not built because I could not verify a multilingual
   embedding model ID.
5. **Masking happens at the retrieval boundary.** Every string returned to the model or the browser
   goes through `Masker.mask_obj`, which replaces the names, aliases, sites and staff of other
   clients. The browser's graph also drops other clients' `Client` nodes and `SEEN_AT` edges. The
   per-node API (`/api/nodes/{id}`) is masked too.
6. **Untrusted text.** Instruction-like sentences in documents are replaced with a marker
   (`neutralize_instructions`). The system prompt says retrieved text is data. The real guarantee
   is the code-level confirmation guard: no write happens without `confirmed is True`, whatever
   the model says.
7. **Confirmation guard order.** Arguments are validated before the confirmation check, so the model
   gets a specific error ("priority must be one of …") before it reads back to the technician.
8. **Superseding rules.** (A) A newer fix for the same symptom and root cause, with at least
   `SUPERSEDE_MIN_OBSERVATIONS` observations and confidence at least 0.10 higher, supersedes the
   older one. (B) A manual-derived fix that fails more often than it works is superseded by a field
   fix with higher confidence for the same root cause ("contradicts the manual"). Fixes for
   different root causes never compete. A superseded fix is shown only when nothing else matches,
   and then it is marked "outdated".
9. **New fixes start at 1 success** (the technician confirmed it worked), so confidence is 0.67.
10. **Latency definition.** The server measures from the end of the user's turn to the first model
    audio byte. "End of turn" is the last voiced 100 ms frame (an adaptive energy detector whose
    noise floor follows steady factory noise), the push-to-talk release, or the moment typed text
    is sent. The number includes Gemini's end-of-speech detection, model time and tool time. It
    excludes network time to the browser and playback buffering. The UI tooltip states this.
11. **Task completion (live metric)** = successful confirmed writes / write attempts. The eval runner
    uses a stricter per-job definition: a work order was created AND a fix was logged.
12. **Resolved query** = a `search_knowledge` call that returned grounded results. Cost per resolved
    query = total estimated cost / resolved queries, and it is shown only when `PRICE_*` is set.
13. **One Live session per browser WebSocket.** The browser reader outlives Gemini reconnects. Audio
    queues (up to about 8 s) while the bridge resumes with the latest resumption handle. If the
    first connect fails, the error is shown instead of retrying (bad model ID, auth or region).
14. **MOCK mode** (`LIVE_MODE=mock`): a rule-based stand-in that uses the same message types. It lets
    the UI, tools and eval pipeline run without credentials. The header shows a "MOCK model" badge,
    and the README says so. It understands English text only.
15. **Frontend is served by the backend** from `frontend/dist`, one Cloud Run service. That is one
    origin and one TLS certificate, with no CORS issue for WSS. The Vite dev server proxies
    `/api` and `/ws` for local development.
16. **Cytoscape.js** for the graph, because it has built-in layouts, shapes per type (so the legend
    does not depend on colour) and simple animation. No CSS framework: plain CSS with tokens is
    enough for a single page.
17. **Factory noise** is synthesized by `eval/noise/make_factory_noise.py` (brown noise, motor hum
    harmonics, clanks and hiss), so there are no licensing questions.
18. **Client and technician IDs** are fixed (`client-1..4`, `tech-1..4`) and validated on `/ws`.
    Names come from `seed_graph.json`. The pickers show "Client N: Name".
19. **Same-origin WebSocket** is always allowed, and other origins must be in `ALLOWED_ORIGINS`.
    Browsers do not apply CORS to WebSockets, so the server checks `Origin` itself.
20. **State on Cloud Run is ephemeral** (SQLite in `/tmp`, `--max-instances 1`). This is fine for a
    demo; it is documented in `infra/README.md`.
21. **Golden set language coverage.** The 52 text questions cover all 5 languages × 10 problems, plus
    2 gap questions. The 10 recorded audio clips need a human speaker; the format and process
    are in `eval/audio/README.md`.
22. **PWA with a hand-written service worker** instead of a plugin (vite-plugin-pwa/Workbox): about 80
    lines that are easy to audit, with no compatibility risk with Vite 8. A small Vite plugin injects
    the list of built files and a content hash (the cache version). The app shell is precached
    (woff2 fonts only); navigations are network-first with the cached shell as fallback; `/api`,
    `/ws` and `/healthz` bypass the worker. The new worker waits until the user presses "Update now",
    so an update never cuts a live voice session. The last `/api/config` is kept in localStorage so
    the installed app shows the site lists offline.
