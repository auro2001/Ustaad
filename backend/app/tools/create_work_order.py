from __future__ import annotations

from .context import ToolContext, ToolError
from .validation import reject_unknown, req_str, require_confirmed

ARGS = {"machine", "issue", "priority", "confirmed"}
PRIORITIES = ("low", "medium", "high", "critical")


def run(args: dict, ctx: ToolContext) -> dict:
    reject_unknown(args, ARGS)
    machine = req_str(args, "machine", max_len=120)
    issue = req_str(args, "issue", max_len=500)
    priority = str(args.get("priority") or "").strip().lower()
    if priority not in PRIORITIES:
        raise ToolError(f"INVALID_ARGUMENT: priority must be one of {list(PRIORITIES)}.")
    require_confirmed(args, "machine, issue and priority")
    wo = ctx.ticketing.create(client=ctx.client_name, machine=machine, issue=issue,
                              priority=priority, technician=ctx.technician_name)
    return {"ok": True, "work_order_id": wo["work_order_id"], "priority": priority,
            "machine": machine, "system": ctx.ticketing.name,
            "say": f"Work order {wo['work_order_id']} created with {priority} priority."}
