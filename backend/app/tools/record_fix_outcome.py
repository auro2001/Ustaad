from __future__ import annotations

import re

from ..kg.learning import record_outcome
from .context import ToolContext, ToolError
from .validation import reject_unknown, req_bool, require_confirmed

ARGS = {"fix_id", "worked", "confirmed"}
_FIX_ID = re.compile(r"^FIX-\d{1,6}$")


def run(args: dict, ctx: ToolContext) -> dict:
    reject_unknown(args, ARGS)
    fix_id = str(args.get("fix_id") or ctx.last_suggested_fix or "").strip().upper()
    if not _FIX_ID.match(fix_id):
        raise ToolError("INVALID_ARGUMENT: fix_id must look like FIX-12 (the source id of the fix you suggested).")
    worked = req_bool(args, "worked")
    require_confirmed(args, "outcome (did the suggested fix work)")
    try:
        out = record_outcome(ctx.store, ctx.settings, fix_id, worked)
    except LookupError as e:
        raise ToolError(f"INVALID_ARGUMENT: {e}. Use the source id from search_knowledge.") from e
    ctx.events.append({"type": "kb_stats", **ctx.store.kb_stats(), "delta_nodes": 0,
                       "confidence_change": {"fix_id": fix_id, "before": out["confidence_before"],
                                             "after": out["confidence"]}})
    return {"ok": True, **out}
