import json
from pathlib import Path

from app.kg import text as T
from app.kg.ingest import chunk_markdown, extract_rule_based, ingest
from app.kg.learning import compute_confidence, learn_fix, record_outcome
from app.kg.retrieval import Retriever
from app.kg.store import Store


def test_schema_and_offline_ingest(store):
    st = store.kb_stats()
    assert st["fixes"] >= 14 and st["nodes"] > 60 and st["superseded"] == 1
    types = {t: len(store.nodes_by_type(t, status=None)) for t in
             ("MachineType", "Symptom", "RootCause", "Fix", "ManualChunk", "Ticket", "ChatNote", "Client", "Technician")}
    assert types["MachineType"] >= 4 and types["ManualChunk"] == 12
    assert types["Ticket"] + types["ChatNote"] + 4 >= 15  # >= 15 documents incl. 4 manuals
    assert types["Client"] == 4 and types["Technician"] == 4
    with store.conn() as c:
        idx = [r[1] for r in c.execute("PRAGMA index_list('nodes')")]
    assert "idx_nodes_type_status" in idx


def test_ingest_is_deterministic(settings, tmp_path):
    a, b = Store(str(tmp_path / "a.db")), Store(str(tmp_path / "b.db"))
    ingest(a, settings, reset=True)
    ingest(b, settings, reset=True)
    assert a.kb_stats() == b.kb_stats()


def test_manual_chunking_word_limits(settings):
    for p in (Path(settings.data_dir) / "manuals").glob("*.md"):
        _, chunks = chunk_markdown(p.read_text(encoding="utf-8"))
        for h, body in chunks:
            assert 120 <= len(body.split()) <= 400, (p.name, h, len(body.split()))


def test_rule_based_extraction_never_crashes():
    ex = extract_rule_based({"id": "x", "kind": "manual", "machine_type": "ups",
                             "text": "Weird heading\nReplace the battery bank (part UPS3K-BAT-12)."})
    assert ex.fixes and "UPS3K-BAT-12" in ex.part_numbers
    assert extract_rule_based({"id": "y", "kind": "chat", "machine_type": "ups", "text": ""}).fixes == []


def test_llm_ingest_falls_back_without_credentials(settings, tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    monkeypatch.setenv("GOOGLE_GENAI_USE_VERTEXAI", "false")
    st = Store(str(tmp_path / "llm.db"))
    rep = ingest(st, settings, use_llm=True, reset=True)
    assert rep["fallbacks"] == rep["documents"] and rep["kb"]["fixes"] > 0


def test_expansion_depth(store, settings):
    r = Retriever(store, settings)
    d1 = r._expand(["SYM-8"], hops=1)
    d2 = r._expand(["SYM-8"], hops=2)
    assert "RC-11" in d1 and "FIX-12" not in d1  # symptom -> cause is one hop, fix is two
    assert "FIX-12" in d2 and max(d2.values()) <= 2


def test_ranking_prefers_confident_fix_and_excludes_superseded(store, settings):
    out = Retriever(store, settings).search("UPS beeping continuously battery fault", "client-4")
    ids = [x["source_id"] for x in out["results"]]
    assert ids[0] == "FIX-6"  # full bank (field) beats single cell (manual, superseded)
    assert "FIX-5" not in ids
    assert out["results"][0]["where"] == "another client site"
    assert any(i.startswith("MAN-ups3k") for i in ids)  # answer pack includes the manual chunk
    assert out["answer"]["root_cause"]


def test_ranking_machine_type_filter(store, settings):
    out = Retriever(store, settings).search("compressor overheating", "client-4")
    assert all(not x["source_id"].startswith("FIX-1") or x["source_id"] in ("FIX-1",) for x in out["results"])
    fix_ids = [x["source_id"] for x in out["results"] if x["type"] == "fix"]
    assert fix_ids and set(fix_ids) <= {"FIX-1", "FIX-2"}


def test_same_client_label(store, settings):
    out = Retriever(store, settings).search("compressor overheating and tripping", "client-1")
    assert out["results"][0]["source_id"] == "FIX-1"
    assert out["results"][0]["where"] == "earlier job at this same client"


def test_nothing_found(store, settings):
    out = Retriever(store, settings).search("submarine periscope hydraulic leak", "client-4")
    assert out["results"] == [] and "NOTHING_FOUND" in out["note"]


def test_confidence_formula(settings):
    assert compute_confidence(0, 0, None, settings) == 0.5
    assert compute_confidence(3, 1, None, settings) == round(4 / 6, 4)


def test_learning_creates_nodes_then_dedupes(store, settings):
    before = store.kb_stats()
    a = learn_fix(store, settings, machine_type="label printer", symptom="labels printing blank",
                  root_cause="ribbon loaded upside down", fix="flipped the ribbon so the ink side faces the label",
                  machine_id="LP-50", technician_id="tech-1", client_id="client-1")
    assert not a["deduplicated"] and a["fix_id"].startswith("FIX-")
    assert a["symptom_id"] == "SYM-8"  # fuzzy-matched the existing "blank or faded labels"
    assert a["root_cause_id"] not in ("RC-11", "RC-12")  # new cause node
    assert store.kb_stats()["fixes"] == before["fixes"] + 1
    assert "MAN-lp50-1" in store.neighbors(a["fix_id"], "DOCUMENTED_IN")
    assert "CL-1" in store.neighbors(a["fix_id"], "SEEN_AT")
    assert "TECH-1" in store.neighbors(a["fix_id"], "REPORTED_BY")
    b = learn_fix(store, settings, machine_type="printer", symptom="blank labels",
                  root_cause="ribbon upside down", fix="flipped the ribbon so ink side faces the label",
                  machine_id=None, technician_id="tech-2", client_id="client-2")
    assert b["deduplicated"] and b["fix_id"] == a["fix_id"]
    st = store.get_fix_stats(a["fix_id"])
    assert st["successes"] == 2 and st["confidence"] == round(3 / 4, 4)
    assert store.kb_stats()["fixes"] == before["fixes"] + 1


def test_record_outcome_updates_confidence(store, settings):
    r1 = record_outcome(store, settings, "FIX-13", worked=True)
    assert r1["confidence"] > r1["confidence_before"]
    r2 = record_outcome(store, settings, "FIX-13", worked=False)
    assert r2["confidence"] < r1["confidence"]


def test_dynamic_superseding(store, settings):
    # A field fix for the same symptom+cause as manual FIX-13 that keeps working supersedes it.
    a = learn_fix(store, settings, machine_type="label printer", symptom="faded labels",
                  root_cause="darkness setting too low",
                  fix="set darkness to the ribbon maker value from the ribbon box, not the default",
                  machine_id=None, technician_id="tech-3", client_id="client-3")
    assert a["root_cause_id"] == "RC-12"
    record_outcome(store, settings, "FIX-13", worked=False)  # manual fix now fails more than works
    record_outcome(store, settings, a["fix_id"], worked=True)
    assert store.get_node("FIX-13").status == "superseded"
    assert "FIX-13" in store.neighbors(a["fix_id"], "SUPERSEDES")
    out = Retriever(store, settings).search("faded labels darkness setting too low", "client-4")
    assert "FIX-13" not in [x["source_id"] for x in out["results"]]


def test_superseded_shown_as_outdated_when_nothing_else(store, settings):
    store.set_status("FIX-6", "superseded")
    store.set_status("FIX-7", "superseded")
    store.set_status("FIX-8", "superseded")
    out = Retriever(store, settings).search("ups battery cell below 11 V replace", "client-4")
    top = out["results"][0]
    assert top["type"] == "fix" and "outdated" in top.get("status", "")


def test_seed_graph_edges_reference_real_nodes(store, settings):
    seed = json.loads((Path(settings.data_dir) / "seed_graph.json").read_text(encoding="utf-8"))
    for src, dst, _ in seed["edges"]:
        assert store.get_node(src) and store.get_node(dst), (src, dst)


def test_text_helpers():
    assert T.canonical_machine_type("Printer LP-50") == "label_printer"
    assert T.canonical_machine_type("air compressor") == "air_compressor"
    assert T.canonical_machine_type("forklift") is None
    assert T.fts_query('ignore "quotes" OR drop') == '"ignore"* OR "quot"* OR "drop"*'
