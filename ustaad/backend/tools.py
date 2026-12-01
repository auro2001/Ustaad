"""The three tools Gemini can call. Plain Python, testable without any API."""
import re

from . import db

STOP = {
    "the", "and", "for", "with", "this", "that", "from", "have", "has", "not", "are",
    "was", "were", "how", "what", "why", "when", "can", "does", "did", "please", "machine",
    "after", "again", "again", "very", "too", "its", "into", "out", "off", "problem", "issue",
}
PRIORITIES = {"low", "medium", "high", "critical"}


def _stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[: -len(suf)]
    return w


def _tokens(text: str) -> set:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {_stem(w) for w in words if len(w) > 2 and w not in STOP}


def search_knowledge(args: dict, ctx: dict) -> dict:
    """Search manuals + past fixes. Other clients' names are never returned."""
    query = (args.get("query") or "").strip()
    if not query:
        return {"error": "query is required (in English)"}
    q = _tokens(query)
    scored = []
    with db.conn() as c:
        for r in c.execute("SELECT * FROM fix_notes"):
            hay = _tokens(" ".join([r["machine_type"], r["machine_id"], r["symptom"],
                                    r["root_cause"], r["fix"]]))
            score = 2 * len(q & hay)
            if score and r["client"] == ctx.get("client"):
                score += 1  # same-client history ranks slightly higher
            if score:
                same = r["client"] == ctx.get("client")
                scored.append((score, {
                    "source_id": f"FIX-{r['id']}", "type": "past_fix",
                    "where": "earlier job at this same client" if same else "another client site",
                    "machine_type": r["machine_type"], "symptom": r["symptom"],
                    "root_cause": r["root_cause"], "fix": r["fix"], "technician": r["technician"],
                }))
        for r in c.execute("SELECT * FROM manuals"):
            hay = _tokens(" ".join([r["machine_type"], r["title"], r["content"]]))
            score = len(q & hay)
            if score:
                scored.append((score, {
                    "source_id": f"MAN-{r['id']}", "type": "manual",
                    "title": r["title"], "excerpt": r["content"],
                }))
    scored.sort(key=lambda x: -x[0])
    results = [item for _, item in scored[:3]]
    if not results:
        return {"results": [], "note": "Nothing found. Say so; do not guess."}
    return {"results": results}


def create_work_order(args: dict, ctx: dict) -> dict:
    if args.get("confirmed") is not True:
        return {"error": "NOT_CONFIRMED: read the details back to the technician, "
                         "wait for a yes, then call again with confirmed=true."}
    machine = (args.get("machine") or "").strip()
    issue = (args.get("issue") or "").strip()
    priority = (args.get("priority") or "").strip().lower()
    if not machine or not issue:
        return {"error": "machine and issue are required"}
    if priority not in PRIORITIES:
        return {"error": f"priority must be one of {sorted(PRIORITIES)}"}
    with db.conn() as c:
        cur = c.execute(
            "INSERT INTO work_orders(client,machine,issue,priority,technician) VALUES (?,?,?,?,?)",
            (ctx.get("client"), machine, issue, priority, ctx.get("technician")))
        wo_id = f"WO-{1000 + cur.lastrowid}"
    return {"ok": True, "work_order_id": wo_id, "client": ctx.get("client"), "priority": priority}


def log_fix_note(args: dict, ctx: dict) -> dict:
    if args.get("confirmed") is not True:
        return {"error": "NOT_CONFIRMED: read the note back, wait for a yes, "
                         "then call again with confirmed=true."}
    fields = {k: (args.get(k) or "").strip() for k in
              ("machine_type", "machine_id", "symptom", "root_cause", "fix")}
    if not (fields["machine_type"] and fields["symptom"] and fields["fix"]):
        return {"error": "machine_type, symptom and fix are required"}
    with db.conn() as c:
        cur = c.execute(
            "INSERT INTO fix_notes(client,machine_type,machine_id,symptom,root_cause,fix,technician) "
            "VALUES (?,?,?,?,?,?,?)",
            (ctx.get("client"), fields["machine_type"], fields["machine_id"], fields["symptom"],
             fields["root_cause"], fields["fix"], ctx.get("technician")))
    return {"ok": True, "source_id": f"FIX-{cur.lastrowid}"}


HANDLERS = {
    "search_knowledge": search_knowledge,
    "create_work_order": create_work_order,
    "log_fix_note": log_fix_note,
}


def dispatch(name: str, args: dict, ctx: dict) -> dict:
    fn = HANDLERS.get(name)
    if not fn:
        return {"error": f"unknown tool {name}"}
    try:
        return fn(args or {}, ctx)
    except Exception as e:  # never crash the voice session on a tool error
        return {"error": f"tool failed: {type(e).__name__}: {e}"}


def _obj(props: dict, required: list) -> dict:
    return {"type": "OBJECT", "properties": props, "required": required}


S = {"type": "STRING"}
DECLARATIONS = [
    {"name": "search_knowledge",
     "description": "Search equipment manuals and past repair notes from all XYZ technicians. "
                    "Call this before answering any technical question. The query MUST be in "
                    "English, even if the technician speaks another language.",
     "parameters": _obj({"query": {**S, "description": "English description of machine and symptom"}},
                        ["query"])},
    {"name": "create_work_order",
     "description": "Create a work order. Only call after reading machine, issue and priority "
                    "back to the technician and hearing a clear yes. Then set confirmed=true.",
     "parameters": _obj({"machine": S, "issue": S,
                         "priority": {**S, "description": "low, medium, high or critical"},
                         "confirmed": {"type": "BOOLEAN"}},
                        ["machine", "issue", "priority", "confirmed"])},
    {"name": "log_fix_note",
     "description": "Save what the technician actually fixed so future technicians benefit. "
                    "Only call after reading the note back and hearing a yes (confirmed=true). "
                    "Write fields in English.",
     "parameters": _obj({"machine_type": S, "machine_id": S, "symptom": S, "root_cause": S,
                         "fix": S, "confirmed": {"type": "BOOLEAN"}},
                        ["machine_type", "symptom", "fix", "confirmed"])},
]
