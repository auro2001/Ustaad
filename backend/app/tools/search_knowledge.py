from __future__ import annotations

import re

from ..kg.retrieval import Retriever
from .context import ToolContext, ToolError
from .validation import opt_str, reject_unknown, req_str

ARGS = {"query", "machine_type", "symptom"}
_NON_LATIN = re.compile(r"[ऀ-ॿ஀-௿]")  # Devanagari, Tamil


def run(args: dict, ctx: ToolContext) -> dict:
    reject_unknown(args, ARGS)
    query = req_str(args, "query", max_len=300)
    if _NON_LATIN.search(query):
        raise ToolError("INVALID_ARGUMENT: 'query' must be in English. Translate the technician's "
                        "question to English and call again.")
    res = Retriever(ctx.store, ctx.settings).search(
        query, ctx.client_id, machine_type=opt_str(args, "machine_type", 60),
        symptom=opt_str(args, "symptom", 200))
    if res.get("answer"):
        ctx.last_suggested_fix = res["answer"]["best_fix_id"]
    return res
