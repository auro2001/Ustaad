"""The learning loop and the cross-client privacy regression."""
import json

import pytest

from app.kg.masking import MASK, Masker
from app.kg.retrieval import Retriever
from app.tools.registry import dispatch, for_model

from .conftest import CLIENT_NAMES

QUERIES = [
    "label printer LP-50 printing blank labels",
    "compressor overheating and tripping",
    "air compressor low pressure hissing drain",
    "UPS beeping continuously battery fault",
    "UPS not switching to battery in power cut",
    "server fan failure alarm after maintenance",
    "server overtemperature warning",
    "power supply redundancy lost",
    "labels skipping printing on the gap",
    "print head error",
]


def all_aliases(store, except_client: str) -> list[str]:
    out = []
    for c in store.clients():
        if c["id"] == except_client:
            continue
        out += [c["name"], *c["aliases"]]
    return out


def test_the_loop_person1_logs_person4_receives(make_ctx):
    p1 = make_ctx("tech-1", "client-1")
    p4 = make_ctx("tech-4", "client-4")
    kb0 = p1.store.kb_stats()

    # Person 1 at Client 1 asks first: answer comes from the manual.
    r, _ = dispatch("search_knowledge", {"query": "label printer LP-50 labels printing blank"}, p1)
    assert any(x["source_id"] == "MAN-lp50-1" for x in r["results"])

    # Unconfirmed log is rejected, confirmed one is saved.
    note = {"machine_type": "label printer", "machine_id": "LP-50", "symptom": "labels printing blank",
            "root_cause": "ribbon loaded upside down", "fix": "flipped the ribbon so the ink side faces the label"}
    assert "NOT_CONFIRMED" in dispatch("log_fix_note", note, p1)[0]["error"]
    saved, _ = dispatch("log_fix_note", {**note, "confirmed": True}, p1)
    assert saved["ok"] and not saved["deduplicated"]
    assert p1.store.kb_stats()["fixes"] == kb0["fixes"] + 1
    assert any(e["type"] == "kb_stats" and e["delta_nodes"] > 0 for e in p1.events)
    assert any(e["type"] == "graph" and saved["fix_id"] in e["new_ids"] for e in p1.events)

    # Person 4 at Client 4 asks the same problem (the Live model translated it to English).
    r, _ = dispatch("search_knowledge", {"query": "LP-50 printer labels coming out blank"}, p4)
    top = r["results"][0]
    assert top["source_id"] == saved["fix_id"]
    assert top["where"] == "another client site"
    assert "ribbon" in top["fix"]
    graph_ids = {n["id"] for n in r["graph"]["nodes"]}
    assert {saved["fix_id"], "SYM-8", "MAN-lp50-1"} <= graph_ids
    used = set(r["graph"]["used_ids"])
    assert saved["fix_id"] in used and "SYM-8" in used and "MAN-lp50-1" in used
    blob = json.dumps(r)
    for name in all_aliases(p4.store, "client-4"):
        assert name.lower() not in blob.lower(), f"leaked {name}"
    assert "CL-1" not in graph_ids


@pytest.mark.parametrize("client_id", list(CLIENT_NAMES))
def test_privacy_regression_every_query_every_client(store, settings, client_id):
    r = Retriever(store, settings)
    forbidden = [n.lower() for n in all_aliases(store, client_id)]
    for q in QUERIES:
        out = r.search(q, client_id)
        blob = json.dumps(out, ensure_ascii=False).lower()
        for name in forbidden:
            assert name not in blob, f"{name!r} leaked for {client_id} on {q!r}"
        for n in out["graph"]["nodes"]:
            assert n["type"] != "Client" or n["id"] == "CL-" + client_id.split("-")[1]
        for e in out["graph"]["edges"]:
            assert e["rel"] != "SEEN_AT" or e["dst"] == "CL-" + client_id.split("-")[1]
    ov = json.dumps(r.overview(client_id)).lower()
    for name in forbidden:
        assert name not in ov


def test_other_client_ticket_is_masked_but_same_client_is_not(store, settings):
    out = Retriever(store, settings).search("compressor overheating and tripping", "client-4")
    tkt = next(x for x in out["results"] if x["source_id"] == "TKT-101")
    assert "Acme" not in tkt["excerpt"] and tkt["where"] == "another client site"
    out1 = Retriever(store, settings).search("compressor overheating and tripping", "client-1")
    tkt1 = next(x for x in out1["results"] if x["source_id"] == "TKT-101")
    assert tkt1["where"] == "earlier job at this same client"


def test_masker_unit():
    m = Masker([{"id": "client-1", "name": "Acme Textiles", "aliases": ["Acme", "Suresh Patil"]},
                {"id": "client-4", "name": "Comp4 Foods", "aliases": ["Comp4"]}], "client-4")
    s = m.mask_text("Suresh Patil at Acme Textiles and Acme; Comp4 is ours. Acmeology stays.")
    assert "Acme Textiles" not in s and "Suresh" not in s and "Comp4 is ours" in s
    assert "Acmeology" in s and MASK in s
    assert m.leaks({"a": ["Acme Textiles"]}) == ["Acme Textiles"]


def test_model_payload_also_masked(make_ctx):
    r, _ = dispatch("search_knowledge", {"query": "UPS beeping continuously battery fault"}, make_ctx())
    blob = json.dumps(for_model(r))
    assert "Bharat" not in blob and "Nisha" not in blob
