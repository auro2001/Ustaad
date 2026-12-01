"""Offline tests for the tools. Run: python -m tests.test_tools  (from project root)"""
import os, tempfile
os.environ["DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
from backend import db, tools

db.init()
t4 = {"client": "Comp4 Foods", "technician": "Person4"}
t1 = {"client": "Acme Textiles", "technician": "Ravi"}

# 1. Cross-client retrieval + privacy
r = tools.dispatch("search_knowledge", {"query": "air compressor overheating and tripping"}, t4)
top = r["results"][0]
assert top["source_id"].startswith("FIX-") and top["where"] == "another client site", top
assert "Acme" not in str(r), "client name leaked!"

# 2. Same client is labelled as such
r = tools.dispatch("search_knowledge", {"query": "compressor overheating"}, t1)
assert r["results"][0]["where"] == "earlier job at this same client"

# 3. No match -> empty, no guessing
r = tools.dispatch("search_knowledge", {"query": "submarine periscope"}, t4)
assert r["results"] == []

# 4. Confirmation guard
r = tools.dispatch("create_work_order", {"machine": "UPS", "issue": "beeping", "priority": "high"}, t4)
assert "NOT_CONFIRMED" in r["error"]
r = tools.dispatch("create_work_order",
                   {"machine": "UPS", "issue": "beeping", "priority": "urgent", "confirmed": True}, t4)
assert "priority" in r["error"]
r = tools.dispatch("create_work_order",
                   {"machine": "UPS", "issue": "beeping", "priority": "high", "confirmed": True}, t4)
assert r["ok"] and r["work_order_id"].startswith("WO-")

# 5. THE LOOP: person1 logs a fix -> person4 finds it
assert "NOT_CONFIRMED" in tools.dispatch("log_fix_note", {"machine_type": "printer"}, t1)["error"]
r = tools.dispatch("log_fix_note", {
    "machine_type": "printer", "machine_id": "LP-50", "symptom": "labels printing blank",
    "root_cause": "ribbon loaded upside down", "fix": "flipped the ribbon", "confirmed": True}, t1)
assert r["ok"]
r = tools.dispatch("search_knowledge", {"query": "printer printing blank labels"}, t4)
assert r["results"][0]["fix"] == "flipped the ribbon" and r["results"][0]["where"] == "another client site"

# 6. Bad tool / bad args never crash
assert "error" in tools.dispatch("nope", {}, t4)
assert "error" in tools.dispatch("search_knowledge", {}, t4)
print("ALL TESTS PASSED")
