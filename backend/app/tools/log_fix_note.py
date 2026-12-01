from __future__ import annotations

import re

from ..kg.learning import learn_fix
from ..kg.retrieval import Retriever
from .context import ToolContext, ToolError
from .validation import opt_str, reject_unknown, req_str, require_confirmed

ARGS = {"machine_type", "machine_id", "symptom", "root_cause", "fix", "confirmed"}
_NON_LATIN = re.compile(r"[ऀ-ॿ஀-௿]")


def run(args: dict, ctx: ToolContext) -> dict:
    reject_unknown(args, ARGS)
    machine_type = req_str(args, "machine_type", max_len=60)
    symptom = req_str(args, "symptom", max_len=200, min_len=3)
    fix = req_str(args, "fix", max_len=400, min_len=3)
    root_cause = opt_str(args, "root_cause", 200)
    machine_id = opt_str(args, "machine_id", 40)
    for k, v in (("symptom", symptom), ("fix", fix), ("root_cause", root_cause or "")):
        if _NON_LATIN.search(v):
            raise ToolError(f"INVALID_ARGUMENT: '{k}' must be written in English.")
    require_confirmed(args, "fix note (symptom, root cause and fix)")

    before = ctx.store.kb_stats()
    out = learn_fix(ctx.store, ctx.settings, machine_type=machine_type, symptom=symptom, fix=fix,
                    root_cause=root_cause, machine_id=machine_id,
                    technician_id=ctx.technician_id, client_id=ctx.client_id)
    after = ctx.store.kb_stats()
    graph = Retriever(ctx.store, ctx.settings).subgraph(
        [x for x in (out["fix_id"], out["symptom_id"], out["root_cause_id"], out["machine_type_id"]) if x],
        ctx.client_id)
    ctx.events.append({"type": "kb_stats", **after, "delta_nodes": after["nodes"] - before["nodes"],
                       "learned": out["fix_id"]})
    ctx.events.append({"type": "graph", **graph, "new_ids": out["created"], "reason": "learned"})
    say = (f"Saved as {out['fix_id']}." if not out["deduplicated"]
           else f"This matches existing {out['fix_id']}; I added your confirmation to it.")
    return {"ok": True, "fix_id": out["fix_id"], "deduplicated": out["deduplicated"],
            "new_nodes": out["created"], "superseded": out["superseded"],
            "confidence": out["confidence"], "say": say}
