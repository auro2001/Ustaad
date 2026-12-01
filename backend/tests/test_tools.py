from app.tools.registry import DECLARATIONS, HANDLERS, dispatch, for_model


def wo_count(ctx) -> int:
    return ctx.ticketing.count()


def test_declarations_match_handlers():
    assert {d["name"] for d in DECLARATIONS} == set(HANDLERS)


def test_unknown_tool_and_bad_args_never_raise(make_ctx):
    ctx = make_ctx()
    r, ms = dispatch("nope", {}, ctx)
    assert "UNKNOWN_TOOL" in r["error"] and ms >= 0
    assert "error" in dispatch("search_knowledge", {}, ctx)[0]
    assert "error" in dispatch("search_knowledge", {"query": "x" * 1000}, ctx)[0]
    assert "unknown argument" in dispatch("search_knowledge", {"query": "ups", "evil": 1}, ctx)[0]["error"]


def test_search_requires_english(make_ctx):
    r, _ = dispatch("search_knowledge", {"query": "प्रिंटर लेबल खाली"}, make_ctx())
    assert "English" in r["error"]


def test_work_order_confirmation_guard(make_ctx):
    ctx = make_ctx()
    base = {"machine": "UPS-PACK1", "issue": "beeping", "priority": "high"}
    n = wo_count(ctx)
    assert "NOT_CONFIRMED" in dispatch("create_work_order", base, ctx)[0]["error"]
    assert "NOT_CONFIRMED" in dispatch("create_work_order", {**base, "confirmed": False}, ctx)[0]["error"]
    # truthy but not True is still rejected
    assert "NOT_CONFIRMED" in dispatch("create_work_order", {**base, "confirmed": "true"}, ctx)[0]["error"]
    assert wo_count(ctx) == n
    r, _ = dispatch("create_work_order", {**base, "confirmed": True}, ctx)
    assert r["ok"] and r["work_order_id"].startswith("WO-") and r["priority"] == "high"
    assert wo_count(ctx) == n + 1
    row = ctx.ticketing.list("Comp4 Foods")[0]
    assert row["client"] == "Comp4 Foods" and row["technician"] == "Person 4 (Kavya)"


def test_priority_values(make_ctx):
    ctx = make_ctx()
    for p in ("low", "medium", "HIGH", "critical"):
        assert dispatch("create_work_order", {"machine": "m1", "issue": "i1", "priority": p,
                                              "confirmed": True}, ctx)[0]["ok"]
    for p in ("urgent", "", "p1", None):
        r, _ = dispatch("create_work_order", {"machine": "m1", "issue": "i1", "priority": p,
                                              "confirmed": True}, ctx)
        assert "priority" in r["error"]


def test_log_fix_note_guard_and_validation(make_ctx):
    ctx = make_ctx("tech-1", "client-1")
    before = ctx.store.kb_stats()
    assert "NOT_CONFIRMED" in dispatch("log_fix_note", {"machine_type": "printer", "symptom": "blank labels",
                                                        "fix": "flipped ribbon"}, ctx)[0]["error"]
    assert "required" in dispatch("log_fix_note", {"machine_type": "printer", "confirmed": True}, ctx)[0]["error"]
    assert "English" in dispatch("log_fix_note", {"machine_type": "printer", "symptom": "लेबल खाली",
                                                  "fix": "ribbon", "confirmed": True}, ctx)[0]["error"]
    assert ctx.store.kb_stats() == before


def test_record_fix_outcome(make_ctx):
    ctx = make_ctx()
    assert "NOT_CONFIRMED" in dispatch("record_fix_outcome", {"fix_id": "FIX-12", "worked": True}, ctx)[0]["error"]
    assert "fix_id" in dispatch("record_fix_outcome", {"fix_id": "DROP TABLE", "worked": True,
                                                       "confirmed": True}, ctx)[0]["error"]
    assert "unknown" in dispatch("record_fix_outcome", {"fix_id": "FIX-999", "worked": True,
                                                        "confirmed": True}, ctx)[0]["error"]
    assert "true or false" in dispatch("record_fix_outcome", {"fix_id": "FIX-12", "worked": "yes",
                                                              "confirmed": True}, ctx)[0]["error"]
    r, _ = dispatch("record_fix_outcome", {"fix_id": "FIX-12", "worked": True, "confirmed": True}, ctx)
    assert r["ok"] and r["confidence"] > r["confidence_before"]


def test_flag_knowledge_gap(make_ctx):
    ctx = make_ctx()
    r, _ = dispatch("flag_knowledge_gap", {"question": "How to recalibrate a forklift load cell?",
                                           "machine_type": "forklift"}, ctx)
    assert r["ok"] and r["gap_id"] >= 1
    gaps = ctx.store.list_gaps("client-4")
    assert gaps[0]["question"].startswith("How to recalibrate")
    assert ctx.store.kb_stats()["gaps"] == 1


def test_tools_are_fast(make_ctx):
    ctx = make_ctx()
    _, ms = dispatch("search_knowledge", {"query": "ups beeping continuously battery fault"}, ctx)
    assert ms < 300, f"search took {ms} ms"


def test_for_model_strips_ui_fields(make_ctx):
    r, _ = dispatch("search_knowledge", {"query": "server fan alarm"}, make_ctx())
    assert "graph" in r and "graph" not in for_model(r)
