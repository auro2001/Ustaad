"""Latency, usage, cost and task-completion metrics. Never stores audio or transcripts."""
from __future__ import annotations

import json
import re
import statistics
from typing import Any

from .config import REPO_DIR, Settings
from .kg.store import Store

_HINGLISH = {"hai", "kar", "ka", "ki", "ke", "nahi", "nahin", "kya", "raha", "rahi", "aa", "maine",
             "diya", "tha", "bana", "do", "haan", "ho", "gaya", "kaise", "mera", "ulta", "seedha",
             "chal", "bhai", "karo", "lagao", "hua", "abhi", "kyun", "achha", "theek"}
_TANGLISH = {"enna", "illa", "panna", "pannunga", "irukku", "aachu", "sari", "romba", "varudhu",
             "varala", "eppadi", "ennachu", "seri", "da", "konjam", "vela", "aagudhu", "aagala",
             "pochu", "theriyala", "podunga", "panniten", "vandhuchu"}


def detect_language(text: str) -> str:
    """Best-effort language label from a transcript snippet."""
    if not text:
        return "unknown"
    deva = len(re.findall(r"[ऀ-ॿ]", text))
    tamil = len(re.findall(r"[஀-௿]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    if tamil > max(deva, 0) and tamil >= latin * 0.3:
        return "ta-mixed" if latin > tamil * 0.3 else "ta"
    if deva and deva >= latin * 0.3:
        return "hi-mixed" if latin > deva * 0.3 else "hi"
    words = set(re.findall(r"[a-z]+", text.lower()))
    if len(words & _TANGLISH) >= 1 and len(words & _TANGLISH) >= len(words & _HINGLISH):
        return "tanglish"
    if len(words & _HINGLISH) >= 2:
        return "hinglish"
    return "en" if latin else "unknown"


def usage_cost(usage: dict, s: Settings) -> float:
    """USD from a usage_metadata dict using PRICE_* constants (placeholders until set)."""
    def modality_sum(details: Any, modality: str) -> int:
        tot = 0
        for d in details or []:
            if str(d.get("modality", "")).upper().endswith(modality):
                tot += int(d.get("token_count") or 0)
        return tot

    prompt = int(usage.get("prompt_token_count") or 0)
    resp = int(usage.get("response_token_count") or 0)
    thoughts = int(usage.get("thoughts_token_count") or 0)
    in_audio = modality_sum(usage.get("prompt_tokens_details"), "AUDIO")
    out_audio = modality_sum(usage.get("response_tokens_details"), "AUDIO")
    in_text = max(prompt - in_audio, 0)
    out_text = max(resp - out_audio, 0) + thoughts  # thoughts billed at text-output rate (reported)
    return (in_text * s.price_input_text + in_audio * s.price_input_audio
            + out_text * s.price_output_text + out_audio * s.price_output_audio) / 1_000_000


class MetricsRecorder:
    def __init__(self, store: Store, settings: Settings, session_id: str):
        self.store, self.s, self.session_id = store, settings, session_id

    def turn(self, turn_id: int, input_kind: str | None, language: str | None, latency_ms: float | None) -> None:
        with self.store.conn() as c:
            c.execute("INSERT INTO turns(session_id,turn_id,input_kind,language,first_audio_latency_ms) "
                      "VALUES (?,?,?,?,?)", (self.session_id, turn_id, input_kind, language, latency_ms))

    def tool(self, name: str, ok: bool, latency_ms: float, resolved: bool = False) -> None:
        with self.store.conn() as c:
            c.execute("INSERT INTO tool_calls(session_id,name,ok,latency_ms,resolved) VALUES (?,?,?,?,?)",
                      (self.session_id, name, int(ok), latency_ms, int(resolved)))

    def usage(self, turn_id: int, usage: dict) -> float:
        cost = usage_cost(usage, self.s)
        with self.store.conn() as c:
            c.execute("INSERT INTO usage(session_id,turn_id,prompt_tokens,response_tokens,thoughts_tokens,"
                      "total_tokens,cost_usd,raw) VALUES (?,?,?,?,?,?,?,?)",
                      (self.session_id, turn_id, int(usage.get("prompt_token_count") or 0),
                       int(usage.get("response_token_count") or 0),
                       int(usage.get("thoughts_token_count") or 0),
                       int(usage.get("total_token_count") or 0), cost, json.dumps(usage, default=str)))
        return cost


def _pct(values: list[float], p: float) -> float | None:
    if not values:
        return None
    v = sorted(values)
    k = max(0, min(len(v) - 1, round(p / 100 * (len(v) - 1))))
    return round(v[k], 1)


def summary(store: Store, settings: Settings) -> dict:
    """Headline numbers for GET /api/metrics and the footer strip."""
    with store.conn() as c:
        lat = [r[0] for r in c.execute(
            "SELECT first_audio_latency_ms FROM turns WHERE first_audio_latency_ms IS NOT NULL")]
        turns = c.execute("SELECT COUNT(*) FROM turns").fetchone()[0]
        langs = sorted({r[0] for r in c.execute("SELECT DISTINCT language FROM turns WHERE language IS NOT NULL")
                        if r[0] not in (None, "unknown")})
        tools = c.execute("SELECT COUNT(*), AVG(latency_ms) FROM tool_calls").fetchone()
        tool_lat = [r[0] for r in c.execute("SELECT latency_ms FROM tool_calls")]
        writes = c.execute("SELECT COUNT(*), SUM(ok) FROM tool_calls WHERE name IN "
                           "('create_work_order','log_fix_note','record_fix_outcome')").fetchone()
        resolved = c.execute("SELECT COUNT(*) FROM tool_calls WHERE resolved=1").fetchone()[0]
        searches = c.execute("SELECT COUNT(*) FROM tool_calls WHERE name='search_knowledge'").fetchone()[0]
        use = c.execute("SELECT COALESCE(SUM(total_tokens),0), COALESCE(SUM(cost_usd),0) FROM usage").fetchone()
    priced = any([settings.price_input_text, settings.price_input_audio, settings.price_output_text,
                  settings.price_output_audio])
    out = {
        "turns": turns,
        "latency_ms": {"last": round(lat[-1], 1) if lat else None,
                       "median": round(statistics.median(lat), 1) if lat else None,
                       "p95": _pct(lat, 95), "n": len(lat)},
        "tool_calls": tools[0] or 0,
        "tool_latency_ms": {"median": round(statistics.median(tool_lat), 1) if tool_lat else None,
                            "p95": _pct(tool_lat, 95)},
        # completed confirmed writes / write attempts (an unconfirmed attempt counts as not completed)
        "task_completion": round((writes[1] or 0) / writes[0], 3) if writes[0] else None,
        "resolved_queries": resolved,
        "searches": searches,
        "languages": langs,
        "tokens_total": use[0],
        "cost_usd_total": round(use[1], 6) if priced else None,
        "cost_per_resolved_query_usd": round(use[1] / resolved, 6) if (priced and resolved) else None,
        "pricing_configured": priced,
    }
    rep = REPO_DIR / "eval" / "report.json"
    if rep.exists():
        try:
            out["eval"] = json.loads(rep.read_text(encoding="utf-8")).get("headline")
        except (ValueError, OSError):
            out["eval"] = None
    return out


def rms_pcm16(frame: bytes) -> float:
    """Root-mean-square amplitude of little-endian PCM16 (0..32768)."""
    import array
    import sys
    n = len(frame) // 2
    if n == 0:
        return 0.0
    a = array.array("h")
    a.frombytes(frame[: n * 2])
    if sys.byteorder == "big":
        a.byteswap()
    # sub-sample for speed: every 4th sample is plenty for a level estimate
    s = sum(x * x for x in a[::4])
    return (s / max(1, len(a[::4]))) ** 0.5
