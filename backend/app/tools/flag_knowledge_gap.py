from __future__ import annotations

from ..kg.text import canonical_machine_type
from .context import ToolContext
from .validation import opt_str, reject_unknown, req_str

ARGS = {"question", "machine_type"}


def run(args: dict, ctx: ToolContext) -> dict:
    reject_unknown(args, ARGS)
    question = req_str(args, "question", max_len=400, min_len=3)
    mt_raw = opt_str(args, "machine_type", 60)
    mt = canonical_machine_type(mt_raw) or mt_raw
    gap_id = ctx.store.add_gap(question, mt, ctx.technician_name, ctx.client_id)
    ctx.events.append({"type": "kb_stats", **ctx.store.kb_stats(), "delta_nodes": 0})
    return {"ok": True, "gap_id": gap_id,
            "say": "I have logged this question for the knowledge team."}
