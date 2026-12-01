# Ustaad evaluation report (offline)

Generated 2026-11-30 21:54 by `eval/run_eval.py --offline`.

> **Offline mode** measures retrieval only: the English query a Live model would produce is given directly, and no audio or model is involved. It does not measure spoken-answer quality, per-language speech recognition or end-to-end latency. Run `--live` for those. The golden set was written alongside the seed data, so this accuracy is in-sample.

## Headline

| Metric | Value |
|---|---|
| mode | offline |
| date | 2026-11-30 21:54 |
| model | n/a (retrieval only) |
| answer_accuracy | 1.0 |
| questions | 52 |
| task_completion | None |
| jobs | 0 |
| first_audio_latency_ms | {"median": null, "p95": null, "n": 0} |
| tool_latency_ms | {"median": 7.66, "p95": 9.6} |
| languages | ["en", "hi", "hinglish", "ta", "tanglish"] |
| accuracy_by_language | {"en": "11/11", "hi": "10/10", "hinglish": "11/11", "ta": "10/10", "tanglish": "10/10"} |
| tokens_total | 0 |
| cost_per_resolved_query_usd | None |
| pricing_configured | False |
| privacy_leaks | 0 |
| audio_clips | 0 |
| audio_accuracy | None |

## Questions

| id | lang | ok | got / spoken |
|---|---|---|---|
| q01 | en | ✅ | FIX-12, MAN-lp50-1, FIX-13 |
| q02 | hi | ✅ | FIX-12, MAN-lp50-1, FIX-13 |
| q03 | ta | ✅ | FIX-12, MAN-lp50-1, FIX-13 |
| q04 | hinglish | ✅ | FIX-12, MAN-lp50-1, FIX-13 |
| q05 | tanglish | ✅ | FIX-12, MAN-lp50-1, FIX-13 |
| q06 | en | ✅ | FIX-14, MAN-lp50-2, TKT-106 |
| q07 | hi | ✅ | FIX-14, MAN-lp50-2, TKT-106, FIX-13 |
| q08 | ta | ✅ | FIX-14, MAN-lp50-2, TKT-106, FIX-12 |
| q09 | hinglish | ✅ | FIX-14, MAN-lp50-2, TKT-106, FIX-12 |
| q10 | tanglish | ✅ | FIX-14, MAN-lp50-2, TKT-106, FIX-13 |
| q11 | en | ✅ | FIX-15, MAN-lp50-3, FIX-12 |
| q12 | hi | ✅ | FIX-15, MAN-lp50-3, FIX-12 |
| q13 | ta | ✅ | FIX-15, MAN-lp50-3, FIX-12 |
| q14 | hinglish | ✅ | FIX-15, MAN-lp50-3, FIX-12 |
| q15 | tanglish | ✅ | FIX-15, MAN-lp50-3, FIX-12 |
| q16 | en | ✅ | FIX-1, MAN-ac200-1, TKT-101, FIX-2 |
| q17 | hi | ✅ | FIX-1, MAN-ac200-1, TKT-101, FIX-2 |
| q18 | ta | ✅ | FIX-1, MAN-ac200-1, TKT-101, FIX-2 |
| q19 | hinglish | ✅ | FIX-1, MAN-ac200-1, TKT-101, FIX-2 |
| q20 | tanglish | ✅ | FIX-1, MAN-ac200-1, TKT-101, FIX-2 |
| q21 | en | ✅ | FIX-4, MAN-ac200-2, TKT-102, FIX-3 |
| q22 | hi | ✅ | FIX-4, MAN-ac200-2, TKT-102, FIX-3 |
| q23 | ta | ✅ | FIX-4, MAN-ac200-2, TKT-102, FIX-3 |
| q24 | hinglish | ✅ | FIX-4, MAN-ac200-2, TKT-102, FIX-3 |
| q25 | tanglish | ✅ | FIX-4, MAN-ac200-2, TKT-102, FIX-3 |
| q26 | en | ✅ | FIX-6, MAN-ups3k-2, TKT-103, FIX-7 |
| q27 | hi | ✅ | FIX-6, MAN-ups3k-2, TKT-103, FIX-7 |
| q28 | ta | ✅ | FIX-6, MAN-ups3k-2, TKT-103, FIX-7 |
| q29 | hinglish | ✅ | FIX-6, MAN-ups3k-2, TKT-103, FIX-7 |
| q30 | tanglish | ✅ | FIX-6, MAN-ups3k-2, TKT-103, FIX-7 |
| q31 | en | ✅ | FIX-8, MAN-ups3k-3, TKT-104 |
| q32 | hi | ✅ | FIX-8, MAN-ups3k-3, TKT-104 |
| q33 | ta | ✅ | FIX-8, MAN-ups3k-3, TKT-104 |
| q34 | hinglish | ✅ | FIX-8, MAN-ups3k-3, TKT-104, FIX-6 |
| q35 | tanglish | ✅ | FIX-8, MAN-ups3k-3, TKT-104 |
| q36 | en | ✅ | FIX-9, MAN-sr500-1, TKT-105, FIX-10 |
| q37 | hi | ✅ | FIX-9, MAN-sr500-1, TKT-105 |
| q38 | ta | ✅ | FIX-9, MAN-sr500-1, TKT-105 |
| q39 | hinglish | ✅ | FIX-9, MAN-sr500-1, TKT-105, FIX-10 |
| q40 | tanglish | ✅ | FIX-9, MAN-sr500-1, TKT-105, FIX-10 |
| q41 | en | ✅ | FIX-10, MAN-sr500-2, CHAT-4, FIX-9 |
| q42 | hi | ✅ | FIX-10, MAN-sr500-2, CHAT-4, FIX-9 |
| q43 | ta | ✅ | FIX-10, MAN-sr500-2, CHAT-4, FIX-9 |
| q44 | hinglish | ✅ | FIX-10, MAN-sr500-2, CHAT-4 |
| q45 | tanglish | ✅ | FIX-10, MAN-sr500-2, CHAT-4 |
| q46 | en | ✅ | FIX-11, MAN-sr500-3 |
| q47 | hi | ✅ | FIX-11, MAN-sr500-3 |
| q48 | ta | ✅ | FIX-11, MAN-sr500-3 |
| q49 | hinglish | ✅ | FIX-11, MAN-sr500-3 |
| q50 | tanglish | ✅ | FIX-11, MAN-sr500-3 |
| q51 | hinglish | ✅ |  |
| q52 | en | ✅ |  |

_Cost per resolved query is not computed: set the PRICE_* constants in `.env` from the Google pricing page._
