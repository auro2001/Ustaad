# Architecture

```
Browser / phone (React)  <--WSS: PCM16 16k frames + JSON events-->  FastAPI backend  <--Live API-->  Gemini (LIVE_MODEL)
  capture.worklet (16 kHz)                                            live/bridge.py
  player (24 kHz, flush on interrupt)                                   ├─ pump: browser -> Gemini (audio, text, audio_stream_end)
  panels: transcript, sources, graph,                                   ├─ receive: Gemini -> browser (audio, transcripts, interrupted,
          work orders, KB, gaps, tool log,                              │            tool calls, usage, goAway/resumption)
          metrics strip, demo drawer                                    └─ reconnect with the latest resumption handle
                                                                      tools/registry.py (validation, confirmation guard)
                                                                        search_knowledge  -> kg/retrieval.py (FTS5 -> 2 hops -> rank -> pack -> mask)
                                                                        create_work_order -> tools/ticketing.py (TicketingClient; MOCK SQLite)
                                                                        log_fix_note      -> kg/learning.py (match/create, dedupe, supersede, score)
                                                                        record_fix_outcome-> kg/learning.py
                                                                        flag_knowledge_gap-> gaps table
                                                                      SQLite: nodes, edges, nodes_fts, fix_stats, gaps, clients,
                                                                              work_orders, turns, tool_calls, usage
```

## Modules

| Path | Responsibility |
|---|---|
| `backend/app/config.py` | every environment variable (pydantic-settings) |
| `backend/app/main.py` | HTTP API, `/ws` endpoint (auth, origin, rate limit, frame limits, idle/session caps), static frontend |
| `backend/app/live/bridge.py` | the Live session config, the two relay tasks, tool dispatch in a thread, latency, usage, reconnect |
| `backend/app/live/session.py` | `GeminiConnector` (google-genai) and `MockConnector` (offline) |
| `backend/app/live/prompts.py` | system prompt |
| `backend/app/tools/*` | one file per tool, `registry.py` with declarations and dispatch |
| `backend/app/kg/schema.sql` | graph, ticketing and metrics tables |
| `backend/app/kg/store.py` | parameterized SQL, one cached connection per thread |
| `backend/app/kg/ingest.py` | manuals chunked by heading, tickets, chats, seed graph (`--no-llm`) or Gemini extraction with rule fallback |
| `backend/app/kg/retrieval.py` | candidates, expansion, ranking, answer pack, sub-graph |
| `backend/app/kg/learning.py` | the learning loop and confidence |
| `backend/app/kg/masking.py` | cross-client masking, instruction neutralization |
| `backend/app/metrics.py` | language detection, cost, `/api/metrics` summary |
| `frontend/src/App.tsx` | state and event handling |
| `frontend/src/audio/*` | worklet capture, gapless player, noise player |
| `frontend/src/ws/client.ts` | reconnecting socket |
| `eval/run_eval.py` | offline / mock / live evaluation |

## WebSocket protocol

Client → server: binary PCM16 16 kHz mono (~100 ms, max `MAX_FRAME_BYTES`); `{"type":"text","text":…}`;
`{"type":"ptt_end"}` (push-to-talk released → `audio_stream_end`); `{"type":"end_session"}`; `{"type":"ping"}`.

Server → client: binary PCM16 24 kHz; JSON `ready|resumed {model, mode, session_id}`,
`transcript_in {text, lang, turn_id}`, `transcript_out {text, turn_id}`, `interrupted`, `turn_complete`,
`tool_call {name, args, result, latency_ms, ok, write}`, `sources {items[], answer}`,
`graph {nodes[], edges[], used_ids[], new_ids?, reason}`, `kb_stats {nodes, fixes, gaps, delta_nodes, learned?, confidence_change?}`,
`metrics {first_audio_latency_ms, turn_id, basis}`, `usage {usage, cost_usd}`, `reconnecting {attempt, reason}`,
`error {code, message}`, `pong`.

## Retrieval in one paragraph

The English query is tokenized (stop words removed, light stemming), and a safe FTS5 `OR` query
finds candidate nodes of every type. The candidates are scored by query-token overlap and seed a
breadth-first walk of up to 2 hops over `CAUSED_BY, FIXED_BY, DOCUMENTED_IN, MENTIONED_IN, SIMILAR,
SUPERSEDES, HAS_SYMPTOM`. Each reachable `Fix` is scored as `text_match + w1·confidence +
w2·same_machine_type + w3·same_client + w4·recency`, and fixes for a different machine type are
dropped. Superseded fixes are used only if nothing else matches. The best fix is packed with its
symptom, root cause, supporting manual chunk and most relevant ticket or chat, plus close
alternatives (at most 4 results). The whole payload and its sub-graph are then masked for the
current client.
