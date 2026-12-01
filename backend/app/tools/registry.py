"""Tool declarations (sent once at Live session setup) and the dispatcher."""
from __future__ import annotations

import logging
import time
from typing import Any, Callable

from . import create_work_order, flag_knowledge_gap, log_fix_note, record_fix_outcome, search_knowledge
from .context import ToolContext, ToolError

log = logging.getLogger("ustaad.tools")

HANDLERS: dict[str, Callable[[dict, ToolContext], dict]] = {
    "search_knowledge": search_knowledge.run,
    "create_work_order": create_work_order.run,
    "log_fix_note": log_fix_note.run,
    "record_fix_outcome": record_fix_outcome.run,
    "flag_knowledge_gap": flag_knowledge_gap.run,
}
WRITE_TOOLS = {"create_work_order", "log_fix_note", "record_fix_outcome", "flag_knowledge_gap"}

S = {"type": "STRING"}
B = {"type": "BOOLEAN"}


def _obj(props: dict, required: list[str]) -> dict:
    return {"type": "OBJECT", "properties": props, "required": required}


DECLARATIONS: list[dict[str, Any]] = [
    {"name": "search_knowledge",
     "description": "Search XYZ manuals, past tickets, technician chats and confirmed field fixes "
                    "(a connected knowledge graph). Call this before answering ANY technical "
                    "question. The query MUST be in English even if the technician speaks Hindi, "
                    "Tamil or a mix. Answer only from the results.",
     "parameters": _obj({
         "query": {**S, "description": "English description of the machine and the problem"},
         "machine_type": {**S, "description": "optional: air compressor, UPS, server, label printer"},
         "symptom": {**S, "description": "optional: the symptom in a few English words"},
     }, ["query"])},
    {"name": "create_work_order",
     "description": "Create a work order in the ticketing system for the current client. Only call "
                    "after reading machine, issue and priority back to the technician and hearing a "
                    "clear yes; then set confirmed=true.",
     "parameters": _obj({
         "machine": {**S, "description": "machine name or id, e.g. LP-50 printer on packing line"},
         "issue": {**S, "description": "short English description of the issue"},
         "priority": {**S, "enum": ["low", "medium", "high", "critical"]},
         "confirmed": {**B, "description": "true only after the technician said yes to the read-back"},
     }, ["machine", "issue", "priority", "confirmed"])},
    {"name": "log_fix_note",
     "description": "Save what the technician actually fixed so every other technician benefits. "
                    "Only call after summarising symptom, root cause and fix in one sentence, asking "
                    "'is that correct?' and hearing yes; then confirmed=true. Fields in English.",
     "parameters": _obj({
         "machine_type": {**S, "description": "air compressor, UPS, server, label printer, ..."},
         "machine_id": {**S, "description": "optional model or asset id, e.g. LP-50"},
         "symptom": S, "root_cause": {**S, "description": "optional"}, "fix": S,
         "confirmed": B,
     }, ["machine_type", "symptom", "fix", "confirmed"])},
    {"name": "record_fix_outcome",
     "description": "Record whether a fix you suggested worked, after asking the technician 'did it "
                    "work?'. Use the fix source id from search_knowledge (FIX-n).",
     "parameters": _obj({"fix_id": S, "worked": B, "confirmed": B}, ["fix_id", "worked", "confirmed"])},
    {"name": "flag_knowledge_gap",
     "description": "Log a question the knowledge base could not answer, so a human expert can add "
                    "the knowledge. Call when search_knowledge returns nothing useful.",
     "parameters": _obj({"question": {**S, "description": "the question in English"},
                         "machine_type": {**S, "description": "optional"}}, ["question"])},
]

# Fields the browser needs but the model does not (saves tokens and keeps tool turns fast).
_UI_ONLY = {"graph", "debug"}


def dispatch(name: str, args: dict | None, ctx: ToolContext) -> tuple[dict, float]:
    """Run a tool. Never raises: errors come back as {"error": "..."} the model can act on."""
    t0 = time.perf_counter()
    fn = HANDLERS.get(name)
    if fn is None:
        result: dict = {"error": f"UNKNOWN_TOOL: {name}. Available: {sorted(HANDLERS)}"}
    else:
        try:
            result = fn(dict(args or {}), ctx)
        except ToolError as e:
            result = {"error": str(e)}
        except Exception as e:  # noqa: BLE001 - a tool failure must never kill the voice session
            log.exception("tool %s failed", name)
            result = {"error": f"TOOL_FAILED: {type(e).__name__}. Tell the technician the system "
                               "had a problem and try once more."}
    return result, round((time.perf_counter() - t0) * 1000, 2)


def for_model(result: dict) -> dict:
    return {k: v for k, v in result.items() if k not in _UI_ONLY}
