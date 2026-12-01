# Ustaad evaluation report (mock)

Generated 2026-11-30 21:50 by `eval/run_eval.py --mock`.

> **Mock mode** runs the full WebSocket bridge and tools against the offline MOCK model (rule-based, English text only). It checks the pipeline, not Gemini.

## Headline

| Metric | Value |
|---|---|
| mode | mock |
| date | 2026-11-30 21:50 |
| model | MOCK |
| answer_accuracy | 1.0 |
| questions | 12 |
| task_completion | 1.0 |
| jobs | 20 |
| first_audio_latency_ms | {"median": 182.6, "p95": 193.7, "n": 12} |
| tool_latency_ms | {"median": null, "p95": null} |
| languages | ["en", "hinglish"] |
| accuracy_by_language | {"en": "11/11", "hinglish": "1/1"} |
| tokens_total | 2370 |
| cost_per_resolved_query_usd | None |
| pricing_configured | False |
| privacy_leaks | 0 |
| audio_clips | 0 |
| audio_accuracy | None |

## Questions

| id | lang | ok | got / spoken |
|---|---|---|---|
| q01 | en | ✅ | FIX-12, MAN-lp50-1, FIX-13 |
| q06 | en | ✅ | FIX-14, MAN-lp50-2, TKT-106 |
| q11 | en | ✅ | FIX-15, MAN-lp50-3, FIX-12 |
| q16 | en | ✅ | FIX-1, MAN-ac200-1, TKT-101, FIX-2 |
| q21 | en | ✅ | FIX-4, MAN-ac200-2, TKT-102, FIX-3 |
| q26 | en | ✅ | FIX-6, MAN-ups3k-2, TKT-103, FIX-7 |
| q31 | en | ✅ | FIX-8, MAN-ups3k-3, TKT-104 |
| q36 | en | ✅ | FIX-9, MAN-sr500-1, TKT-105, FIX-10 |
| q41 | en | ✅ | FIX-10, MAN-sr500-2, CHAT-4, FIX-9 |
| q46 | en | ✅ | FIX-11, MAN-sr500-3 |
| q51 | hinglish | ✅ |  |
| q52 | en | ✅ |  |

## Scripted jobs (ask → work order → log fix)

| id | lang | ok | work order | fix logged | merged into existing fix |
|---|---|---|---|---|---|
| job01 | hinglish | ✅ | True | True | False |
| job02 | en | ✅ | True | True | True |
| job03 | hinglish | ✅ | True | True | False |
| job04 | en | ✅ | True | True | True |
| job05 | hinglish | ✅ | True | True | True |
| job06 | en | ✅ | True | True | True |
| job07 | hinglish | ✅ | True | True | True |
| job08 | en | ✅ | True | True | True |
| job09 | hinglish | ✅ | True | True | False |
| job10 | en | ✅ | True | True | True |
| job11 | hinglish | ✅ | True | True | True |
| job12 | en | ✅ | True | True | True |
| job13 | hinglish | ✅ | True | True | False |
| job14 | en | ✅ | True | True | True |
| job15 | hinglish | ✅ | True | True | True |
| job16 | en | ✅ | True | True | True |
| job17 | hinglish | ✅ | True | True | False |
| job18 | en | ✅ | True | True | True |
| job19 | hinglish | ✅ | True | True | False |
| job20 | en | ✅ | True | True | True |

_Cost per resolved query is not computed: set the PRICE_* constants in `.env` from the Google pricing page._
