"""The demo script end to end over the WebSocket, using the offline MOCK Live session."""
import json

from fastapi.testclient import TestClient

from app.main import create_app

from .test_ws import is_type, recv_until, session


def say(ws, text):
    ws.send_text(json.dumps({"type": "text", "text": text}))
    return recv_until(ws, is_type("turn_complete"))


def events(seen, t):
    return [e for e in seen if isinstance(e, dict) and e.get("type") == t]


def test_demo_flow_in_mock_mode(settings):
    s = settings.model_copy(update={"live_mode": "mock"})
    with TestClient(create_app(s)) as c:
        # Steps 1-2: Person 1 at Client 1
        with session(c, "/ws?technician=tech-1&client=client-1") as ws:
            assert recv_until(ws, is_type("ready"))[-1]["mode"] == "mock"
            seen = say(ws, "label printer LP-50 printing blank labels")
            assert events(seen, "sources")[0]["items"]
            assert events(seen, "metrics")[0]["first_audio_latency_ms"] >= 0
            seen = say(ws, "log fix: label printer; labels printing blank; ribbon loaded upside down; "
                           "flipped the ribbon so the ink side faces the label")
            assert not events(seen, "tool_call")  # read-back first, nothing saved yet
            seen = say(ws, "yes")
            tc = events(seen, "tool_call")[0]
            assert tc["name"] == "log_fix_note" and tc["ok"]
            fix_id = tc["result"]["fix_id"]
            kb = events(seen, "kb_stats")[0]
            assert kb["delta_nodes"] > 0 and kb["learned"] == fix_id
            assert fix_id in events(seen, "graph")[0]["new_ids"]

        # Steps 3-7: Person 4 at Client 4
        with session(c, "/ws?technician=tech-4&client=client-4") as ws:
            recv_until(ws, is_type("ready"))
            seen = say(ws, "LP-50 printer labels coming out blank")
            top = events(seen, "sources")[0]["items"][0]
            assert top["source_id"] == fix_id and top["where"] == "another client site"
            blob = json.dumps([e for e in seen if isinstance(e, dict)])
            assert "Acme" not in blob and "Suresh" not in blob
            seen = say(ws, "UPS beeping continuously battery fault")
            assert events(seen, "sources")[0]["items"][0]["source_id"] == "FIX-6"
            say(ws, "create a ticket, priority high")
            seen = say(ws, "yes")
            wo = events(seen, "tool_call")[0]
            assert wo["name"] == "create_work_order" and wo["result"]["work_order_id"].startswith("WO-")
            seen = say(ws, "it worked")
            oc = events(seen, "tool_call")[0]
            assert oc["name"] == "record_fix_outcome" and oc["result"]["confidence"] > oc["result"]["confidence_before"]
            seen = say(ws, "forklift hydraulic pump making grinding noise")
            names = [e["name"] for e in events(seen, "tool_call")]
            assert names == ["search_knowledge", "flag_knowledge_gap"]

        assert c.get("/api/work_orders?client=client-4").json()["items"][0]["priority"] == "high"
        assert c.get("/api/gaps?client=client-4").json()["items"]
        m = c.get("/api/metrics").json()
        assert m["task_completion"] == 1.0 and m["resolved_queries"] >= 3
