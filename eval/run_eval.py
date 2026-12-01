"""Ustaad evaluation runner.

    python eval/run_eval.py --offline            # retrieval + tools only, no network (deterministic)
    python eval/run_eval.py --mock               # full bridge + MOCK live session (pipeline check)
    python eval/run_eval.py --live               # real Gemini Live API (needs credentials in .env)
    python eval/run_eval.py --live --limit 10    # quick live smoke run
    python eval/run_eval.py --live --audio eval/audio   # also stream recorded clips (see eval/audio/README.md)

Writes eval/report_<mode>.{md,json} and copies the latest run to eval/report.{md,json}
(the latest headline is served at GET /api/metrics). Note: the golden set was written together with
the seed data, so offline accuracy is in-sample; treat it as a regression check, not a benchmark.

Accuracy definitions
- offline: an expected source id is in the retrieved results (top 4) for the English query; for
  questions marked expect_gap, nothing is retrieved.
- mock/live: an expected source id is in the `sources` event AND (live only) a key fix term
  appears in Ustaad's spoken transcript. Gap questions: flag_knowledge_gap was called.
Task completion: a scripted job (ask -> work order -> log fix) created a work order AND logged a fix.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import statistics
import sys
import tempfile
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings, get_settings  # noqa: E402
from app.kg.ingest import ingest  # noqa: E402
from app.kg.retrieval import Retriever  # noqa: E402
from app.kg.store import Store  # noqa: E402
from app.live.bridge import Bridge  # noqa: E402
from app.live.session import make_connector  # noqa: E402
from app.metrics import MetricsRecorder, usage_cost  # noqa: E402
from app.tools.context import ToolContext  # noqa: E402
from app.tools.ticketing import SqliteTicketing  # noqa: E402

EVAL = ROOT / "eval"
CLIENTS = {"client-1": "Acme Textiles", "client-2": "Bharat Pharma", "client-3": "Delta Logistics", "client-4": "Comp4 Foods"}
TECHS = {"tech-1": "Person 1 (Ravi)", "tech-2": "Person 2 (Meena)", "tech-3": "Person 3 (Arjun)", "tech-4": "Person 4 (Kavya)"}


def load_jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def pct(v: list[float], p: float) -> float | None:
    if not v:
        return None
    s = sorted(v)
    return round(s[max(0, min(len(s) - 1, round(p / 100 * (len(s) - 1))))], 1)


def fresh_store(settings: Settings) -> Store:
    st = Store(str(Path(tempfile.mkdtemp()) / "eval.db"))
    ingest(st, settings, use_llm=False, reset=True)
    return st


# ============================================================================ offline
def run_offline(settings: Settings, golden: list[dict]) -> dict:
    st = fresh_store(settings)
    r = Retriever(st, settings)
    rows, lat = [], []
    for q in golden:
        t0 = time.perf_counter()
        out = r.search(q["english_query"], "client-4")
        lat.append((time.perf_counter() - t0) * 1000)
        got = [x["source_id"] for x in out["results"]]
        ok = (not got) if q.get("expect_gap") else bool(set(got) & set(q["expected_sources"]))
        top1 = bool(got) and got[0] in q["expected_sources"]
        rows.append({"id": q["id"], "lang": q["lang"], "ok": ok, "top1": top1 or (q.get("expect_gap") and not got),
                     "got": got[:4], "expected": q["expected_sources"]})
    return {"rows": rows, "tool_latency_ms": lat}


# ============================================================================ bridge-based (mock / live)
class Harness:
    """Drives one Bridge like a browser would, collecting every event."""

    def __init__(self, settings: Settings, store: Store, tech: str, client: str):
        self.events: list[dict] = []
        self.audio_bytes = 0
        self.inbound: asyncio.Queue = asyncio.Queue()
        self.turn_done = asyncio.Event()
        self.ready = asyncio.Event()
        self.ctx = ToolContext(store=store, settings=settings, ticketing=SqliteTicketing(store),
                               technician_id=tech, technician_name=TECHS[tech], client_id=client,
                               client_name=CLIENTS[client], session_id=f"eval-{time.time_ns()}")
        self.bridge = Bridge(connector=make_connector(settings), settings=settings, ctx=self.ctx,
                             inbound=self.inbound, send_json=self._json, send_bytes=self._bytes,
                             metrics=MetricsRecorder(store, settings, self.ctx.session_id))

    async def _json(self, e: dict) -> None:
        self.events.append(e)
        if e["type"] in ("ready", "resumed"):
            self.ready.set()
        if e["type"] == "turn_complete":
            self.turn_done.set()
        if e["type"] == "error":
            self.ready.set()
            self.turn_done.set()

    async def _bytes(self, b: bytes) -> None:
        self.audio_bytes += len(b)

    async def start(self, timeout: float = 30) -> None:
        self.task = asyncio.create_task(self.bridge.run())
        await asyncio.wait_for(self.ready.wait(), timeout)
        errs = [e for e in self.events if e["type"] == "error"]
        if errs:
            raise RuntimeError(errs[0]["message"])

    async def say_text(self, text: str, timeout: float = 45) -> list[dict]:
        start = len(self.events)
        self.turn_done.clear()
        await self.inbound.put(("text", text))
        deadline = time.monotonic() + timeout
        # a turn may complete before the tool result is spoken; wait for spoken output or a gap/tool
        while time.monotonic() < deadline:
            try:
                await asyncio.wait_for(self.turn_done.wait(), max(0.1, deadline - time.monotonic()))
            except asyncio.TimeoutError:
                break
            new = self.events[start:]
            if any(e["type"] in ("transcript_out", "error") for e in new):
                break
            self.turn_done.clear()
        await asyncio.sleep(0.3)  # trailing usage/tool events
        return self.events[start:]

    async def say_audio(self, pcm: bytes, timeout: float = 45) -> list[dict]:
        start = len(self.events)
        self.turn_done.clear()
        for i in range(0, len(pcm), 3200):  # 100 ms frames, real time
            await self.inbound.put(("audio", pcm[i:i + 3200]))
            await asyncio.sleep(0.1)
        silence = b"\x00\x00" * 1600
        for _ in range(15):  # 1.5 s of silence so server VAD ends the turn
            await self.inbound.put(("audio", silence))
            await asyncio.sleep(0.1)
        try:
            await asyncio.wait_for(self.turn_done.wait(), timeout)
        except asyncio.TimeoutError:
            pass
        await asyncio.sleep(0.3)
        return self.events[start:]

    async def stop(self) -> None:
        await self.inbound.put(("end", None))
        self.bridge.stop()
        try:
            await asyncio.wait_for(self.task, 5)
        except (asyncio.TimeoutError, Exception):  # noqa: BLE001
            self.task.cancel()


def judge(q: dict, evs: list[dict], spoken_check: bool) -> dict:
    srcs = [i["source_id"] for e in evs if e["type"] == "sources" for i in e["items"]]
    tools = [e["name"] for e in evs if e["type"] == "tool_call"]
    spoken = " ".join(e["text"] for e in evs if e["type"] == "transcript_out")
    lat = next((e["first_audio_latency_ms"] for e in evs if e["type"] == "metrics"), None)
    if q.get("expect_gap"):
        ok = "flag_knowledge_gap" in tools
        retrieved = ok
        mentioned = True
    else:
        retrieved = bool(set(srcs) & set(q["expected_sources"]))
        mentioned = (not spoken_check) or any(k.lower() in spoken.lower() for k in q["key_terms"])
        ok = retrieved and mentioned
    leaked = [n for n in CLIENTS.values() if n != "Comp4 Foods" and n.lower() in (spoken + json.dumps(evs)).lower()]
    return {"id": q["id"], "lang": q["lang"], "ok": ok, "retrieved": retrieved, "mentioned_fix": mentioned,
            "latency_ms": lat, "tools": tools, "sources": srcs[:4], "leaked": leaked,
            "spoken": spoken[:300], "query": next((e["args"].get("query") for e in evs
                                                   if e["type"] == "tool_call" and e["name"] == "search_knowledge"), None),
            "usage": [e["usage"] for e in evs if e["type"] == "usage"]}


async def run_questions(settings: Settings, golden: list[dict], spoken_check: bool) -> list[dict]:
    st = fresh_store(settings)
    rows = []
    for q in golden:
        h = Harness(settings, st, "tech-4", "client-4")  # one session per question: no carry-over
        try:
            await h.start()
            evs = await h.say_text(q["question"] if spoken_check else q["english_query"])
            rows.append(judge(q, evs, spoken_check))
        except Exception as e:  # noqa: BLE001
            rows.append({"id": q["id"], "lang": q["lang"], "ok": False, "error": f"{type(e).__name__}: {e}"[:200]})
        finally:
            await h.stop()
        print(f"  {q['id']} {q['lang']:9s} {'OK ' if rows[-1]['ok'] else 'BAD'} {rows[-1].get('latency_ms')}", flush=True)
    return rows


async def run_audio(settings: Settings, audio_dir: Path) -> list[dict]:
    """Recorded clips: eval/audio/manifest.jsonl lines {file, golden_id, noisy}. 16 kHz mono WAV."""
    import wave
    man = audio_dir / "manifest.jsonl"
    if not man.exists():
        return []
    golden = {q["id"]: q for q in load_jsonl(EVAL / "golden.jsonl")}
    st = fresh_store(settings)
    rows = []
    for item in load_jsonl(man):
        with wave.open(str(audio_dir / item["file"])) as w:
            assert w.getframerate() == 16000 and w.getnchannels() == 1 and w.getsampwidth() == 2, item["file"]
            pcm = w.readframes(w.getnframes())
        h = Harness(settings, st, "tech-4", "client-4")
        try:
            await h.start()
            r = judge(golden[item["golden_id"]], await h.say_audio(pcm), True)
            r.update({"file": item["file"], "noisy": item.get("noisy", False)})
            rows.append(r)
        except Exception as e:  # noqa: BLE001
            rows.append({"file": item["file"], "ok": False, "error": str(e)[:200]})
        finally:
            await h.stop()
    return rows


async def run_jobs(settings: Settings, jobs: list[dict], use_mock_turns: bool) -> list[dict]:
    st = fresh_store(settings)
    tk = SqliteTicketing(st)
    rows = []
    for j in jobs:
        wo_before, fixes_before = tk.count(), st.kb_stats()["fixes"]
        h = Harness(settings, st, j["technician"], j["client"])
        t_ok = {"work_order": False, "fix_logged": False}
        try:
            await h.start()
            for turn in (j["mock_turns"] if use_mock_turns else j["turns"]):
                await h.say_text(turn)
            tools = [e for e in h.events if e["type"] == "tool_call" and e["ok"]]
            t_ok["work_order"] = tk.count() > wo_before and any(t["name"] == "create_work_order" for t in tools)
            t_ok["fix_logged"] = any(t["name"] == "log_fix_note" for t in tools)
            dedup = any(t["name"] == "log_fix_note" and t["result"].get("deduplicated") for t in tools)
            rows.append({"id": j["id"], "lang": j["lang"], "ok": all(t_ok.values()), **t_ok,
                         "fix_deduplicated": dedup, "kb_fix_delta": st.kb_stats()["fixes"] - fixes_before})
        except Exception as e:  # noqa: BLE001
            rows.append({"id": j["id"], "lang": j["lang"], "ok": False, "error": str(e)[:200]})
        finally:
            await h.stop()
        print(f"  {j['id']} {j['lang']:9s} {'OK ' if rows[-1]['ok'] else 'BAD'}", flush=True)
    return rows


# ============================================================================ report
def by_lang(rows: list[dict]) -> dict:
    d: dict[str, list[bool]] = defaultdict(list)
    for r in rows:
        d[r["lang"]].append(bool(r["ok"]))
    return {k: f"{sum(v)}/{len(v)}" for k, v in sorted(d.items())}


def write_report(mode: str, settings: Settings, q_rows: list[dict], job_rows: list[dict],
                 audio_rows: list[dict], tool_lat: list[float]) -> dict:
    lat = [r["latency_ms"] for r in q_rows + audio_rows if r.get("latency_ms") is not None]
    usage = [u for r in q_rows + audio_rows for u in r.get("usage", [])]
    total_cost = sum(usage_cost(u, settings) for u in usage)
    resolved = sum(1 for r in q_rows if r["ok"] and r.get("retrieved"))
    priced = any([settings.price_input_text, settings.price_input_audio, settings.price_output_text, settings.price_output_audio])
    leaks = [r for r in q_rows if r.get("leaked")]
    headline = {
        "mode": mode,
        "date": time.strftime("%Y-%m-%d %H:%M"),
        "model": settings.live_model if mode == "live" else ("MOCK" if mode == "mock" else "n/a (retrieval only)"),
        "answer_accuracy": round(sum(r["ok"] for r in q_rows) / len(q_rows), 3) if q_rows else None,
        "questions": len(q_rows),
        "task_completion": round(sum(r["ok"] for r in job_rows) / len(job_rows), 3) if job_rows else None,
        "jobs": len(job_rows),
        "first_audio_latency_ms": {"median": round(statistics.median(lat), 1) if lat else None, "p95": pct(lat, 95), "n": len(lat)},
        "tool_latency_ms": {"median": round(statistics.median(tool_lat), 2) if tool_lat else None, "p95": pct(tool_lat, 95)},
        "languages": sorted({r["lang"] for r in q_rows}),
        "accuracy_by_language": by_lang(q_rows),
        "tokens_total": sum(int(u.get("total_token_count") or 0) for u in usage),
        "cost_per_resolved_query_usd": round(total_cost / resolved, 6) if (priced and resolved) else None,
        "pricing_configured": priced,
        "privacy_leaks": len(leaks),
        "audio_clips": len(audio_rows),
        "audio_accuracy": round(sum(r["ok"] for r in audio_rows) / len(audio_rows), 3) if audio_rows else None,
    }
    blob = json.dumps({"headline": headline, "questions": q_rows, "jobs": job_rows, "audio": audio_rows},
                      indent=2, ensure_ascii=False)
    for name in ("report.json", f"report_{mode}.json"):
        (EVAL / name).write_text(blob, encoding="utf-8")
    L = [f"# Ustaad evaluation report ({mode})", "", f"Generated {headline['date']} by `eval/run_eval.py --{mode}`.", ""]
    if mode == "offline":
        L += ["> **Offline mode** measures retrieval only: the English query a Live model would produce is "
              "given directly, and no audio or model is involved. It does not measure spoken-answer "
              "quality, per-language speech recognition or end-to-end latency. Run `--live` for those. "
              "The golden set was written alongside the seed data, so this accuracy is in-sample.", ""]
    if mode == "mock":
        L += ["> **Mock mode** runs the full WebSocket bridge and tools against the offline MOCK model "
              "(rule-based, English text only). It checks the pipeline, not Gemini.", ""]
    L += ["## Headline", "", "| Metric | Value |", "|---|---|"]
    for k, v in headline.items():
        L.append(f"| {k} | {json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v} |")
    L += ["", "## Questions", "", "| id | lang | ok | got / spoken |", "|---|---|---|---|"]
    for r in q_rows:
        L.append(f"| {r['id']} | {r['lang']} | {'✅' if r['ok'] else '❌'} | "
                 f"{', '.join(r.get('got') or r.get('sources') or []) or r.get('error', '')} |")
    if job_rows:
        L += ["", "## Scripted jobs (ask → work order → log fix)", "", "| id | lang | ok | work order | fix logged | merged into existing fix |", "|---|---|---|---|---|---|"]
        for r in job_rows:
            L.append(f"| {r['id']} | {r['lang']} | {'✅' if r['ok'] else '❌'} | {r.get('work_order')} | {r.get('fix_logged')} | {r.get('fix_deduplicated')} |")
    if not priced:
        L += ["", "_Cost per resolved query is not computed: set the PRICE_* constants in `.env` from the Google pricing page._"]
    for name in ("report.md", f"report_{mode}.md"):
        (EVAL / name).write_text("\n".join(L) + "\n", encoding="utf-8")
    return headline


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--offline", action="store_true")
    g.add_argument("--mock", action="store_true")
    g.add_argument("--live", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--audio", type=Path, default=None)
    ap.add_argument("--no-jobs", action="store_true")
    a = ap.parse_args()
    if a.mock:
        os.environ["LIVE_MODE"] = "mock"
    get_settings.cache_clear()
    settings = get_settings()
    golden = load_jsonl(EVAL / "golden.jsonl")
    jobs = load_jsonl(EVAL / "jobs.jsonl")
    if a.limit:
        golden, jobs = golden[: a.limit], jobs[: max(1, a.limit // 2)]

    if a.offline:
        res = run_offline(settings, golden)
        head = write_report("offline", settings, res["rows"], [], [], res["tool_latency_ms"])
    else:
        mode = "mock" if a.mock else "live"
        if mode == "mock":
            golden = [q for q in golden if q["lang"] == "en" or q.get("expect_gap")]  # mock understands English only
        print(f"questions ({len(golden)})")
        q_rows = asyncio.run(run_questions(settings, golden, spoken_check=(mode == "live")))
        print(f"jobs ({0 if a.no_jobs else len(jobs)})")
        job_rows = [] if a.no_jobs else asyncio.run(run_jobs(settings, jobs, use_mock_turns=(mode == "mock")))
        audio_rows = asyncio.run(run_audio(settings, a.audio)) if a.audio else []
        head = write_report(mode, settings, q_rows, job_rows, audio_rows, [])
    print(json.dumps(head, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
