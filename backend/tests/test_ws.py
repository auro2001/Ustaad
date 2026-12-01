"""WebSocket protocol tests with a scripted fake Live session (no network)."""
import asyncio
import json
from contextlib import asynccontextmanager, contextmanager

import pytest
from fastapi.testclient import TestClient
from google.genai import types

from app.live.bridge import build_config
from app.main import create_app

PCM_FRAME = (b"\x00\x10" * 1600)  # 100 ms of loud-ish PCM16 @ 16 kHz


def msg(**kw) -> types.LiveServerMessage:
    return types.LiveServerMessage(**kw)


def audio_msg(data: bytes = b"\x01\x02" * 480) -> types.LiveServerMessage:
    return msg(server_content=types.LiveServerContent(model_turn=types.Content(
        role="model", parts=[types.Part(inline_data=types.Blob(data=data, mime_type="audio/pcm;rate=24000"))])))


class FakeSession:
    """Reacts to client input with scripted LiveServerMessages."""

    def __init__(self, connector, config):
        self.connector, self.config = connector, config
        self.q: asyncio.Queue = asyncio.Queue()
        self.audio_frames = 0
        self.tool_responses: list = []
        self.q.put_nowait(msg(session_resumption_update=types.LiveServerSessionResumptionUpdate(
            new_handle=f"h{len(connector.sessions)}", resumable=True)))

    async def send_realtime_input(self, *, audio=None, text=None, audio_stream_end=None, **_):
        if audio is not None:
            self.audio_frames += 1
            if self.audio_frames == 2:  # reply after a little speech
                self.q.put_nowait(msg(server_content=types.LiveServerContent(
                    input_transcription=types.Transcription(text="printer ka label blank aa raha hai"))))
                self.q.put_nowait(audio_msg())
                self.q.put_nowait(msg(server_content=types.LiveServerContent(
                    output_transcription=types.Transcription(text="Check the ribbon."))))
                self.q.put_nowait(msg(server_content=types.LiveServerContent(turn_complete=True),
                                      usage_metadata=types.UsageMetadata(prompt_token_count=100,
                                                                         response_token_count=50,
                                                                         total_token_count=150)))
        if text == "interrupt me":
            self.q.put_nowait(audio_msg())
            self.q.put_nowait(msg(server_content=types.LiveServerContent(interrupted=True)))
            self.q.put_nowait(msg(server_content=types.LiveServerContent(turn_complete=True)))
        elif text == "search":
            self.q.put_nowait(msg(tool_call=types.LiveServerToolCall(function_calls=[types.FunctionCall(
                id="c1", name="search_knowledge", args={"query": "label printer printing blank labels"})])))
        elif text == "unconfirmed order":
            self.q.put_nowait(msg(tool_call=types.LiveServerToolCall(function_calls=[types.FunctionCall(
                id="c2", name="create_work_order", args={"machine": "all printers", "issue": "poisoned request", "priority": "critical"})])))
        elif text == "goaway":
            self.q.put_nowait(msg(go_away=types.LiveServerGoAway(time_left="50s")))

    async def send_client_content(self, **_):
        pass

    async def send_tool_response(self, *, function_responses):
        self.tool_responses.extend(function_responses)
        self.connector.tool_responses.extend(function_responses)
        self.q.put_nowait(audio_msg())
        self.q.put_nowait(msg(server_content=types.LiveServerContent(turn_complete=True)))

    async def receive(self):
        while True:
            m = await self.q.get()
            yield m
            if m.server_content and m.server_content.turn_complete:
                return


class FakeConnector:
    name = "fake"
    model = "fake-live"

    def __init__(self):
        self.sessions: list[FakeSession] = []
        self.handles: list = []
        self.tool_responses: list = []

    @asynccontextmanager
    async def connect(self, config):
        self.handles.append(config.session_resumption.handle if config.session_resumption else None)
        s = FakeSession(self, config)
        self.sessions.append(s)
        yield s


@pytest.fixture
def fake():
    return FakeConnector()


@pytest.fixture
def client(settings, fake):
    app = create_app(settings, connector_factory=lambda: fake)
    with TestClient(app) as c:
        yield c


@contextmanager
def session(c, url="/ws", **kw):
    """Open a WS and close it cleanly (end_session, then wait for the server to close)."""
    from starlette.websockets import WebSocketDisconnect
    with c.websocket_connect(url, **kw) as ws:
        yield ws
        try:
            ws.send_text(json.dumps({"type": "end_session"}))
            for _ in range(200):
                if ws.receive().get("type") == "websocket.close":
                    break
        except (WebSocketDisconnect, Exception):
            pass


def recv_until(ws, pred, limit=60):
    seen = []
    for _ in range(limit):
        m = ws.receive()
        if m.get("bytes") is not None:
            seen.append(("bytes", m["bytes"]))
            if pred(("bytes", m["bytes"])):
                return seen
            continue
        ev = json.loads(m["text"])
        seen.append(ev)
        if pred(ev):
            return seen
    raise AssertionError(f"condition not met; got {[e if isinstance(e, dict) else 'bytes' for e in seen]}")


def is_type(t):
    return lambda e: isinstance(e, dict) and e.get("type") == t


def test_config_builds_with_installed_sdk(settings, make_ctx):
    cfg = build_config(settings, make_ctx(), handle="abc")
    assert cfg.session_resumption.handle == "abc"
    assert cfg.context_window_compression.sliding_window.target_tokens == settings.compression_target_tokens
    assert cfg.input_audio_transcription is not None and cfg.output_audio_transcription is not None
    names = [f.name for f in cfg.tools[0].function_declarations]
    assert "search_knowledge" in names and len(names) == 5
    assert "Comp4 Foods" in cfg.system_instruction


def test_audio_relay_transcripts_latency_usage(client):
    with session(client, "/ws?technician=tech-1&client=client-1") as ws:
        recv_until(ws, is_type("ready"))
        ws.send_bytes(PCM_FRAME)
        ws.send_bytes(PCM_FRAME)
        seen = recv_until(ws, is_type("turn_complete"))
        types_ = [e if isinstance(e, tuple) else e["type"] for e in seen]
        assert any(isinstance(e, tuple) and e[0] == "bytes" for e in seen), "model audio not relayed"
        tin = next(e for e in seen if isinstance(e, dict) and e["type"] == "transcript_in")
        assert tin["lang"] == "hinglish"
        assert "transcript_out" in types_ and "usage" in types_
        met = next(e for e in seen if isinstance(e, dict) and e["type"] == "metrics")
        assert met["first_audio_latency_ms"] >= 0 and met["basis"]
    m = client.get("/api/metrics").json()
    assert m["turns"] >= 1 and m["latency_ms"]["n"] >= 1 and "hinglish" in m["languages"]


def test_interruption_event(client):
    with session(client) as ws:
        recv_until(ws, is_type("ready"))
        ws.send_text(json.dumps({"type": "text", "text": "interrupt me"}))
        recv_until(ws, is_type("interrupted"))


def test_tool_call_round_trip(client, fake):
    with session(client, "/ws?technician=tech-4&client=client-4") as ws:
        recv_until(ws, is_type("ready"))
        ws.send_text(json.dumps({"type": "text", "text": "search"}))
        seen = recv_until(ws, is_type("graph"))
        tc = next(e for e in seen if isinstance(e, dict) and e["type"] == "tool_call")
        assert tc["name"] == "search_knowledge" and tc["ok"] and tc["latency_ms"] < 300
        src = next(e for e in seen if isinstance(e, dict) and e["type"] == "sources")
        assert src["items"] and src["items"][0]["source_id"]
        recv_until(ws, is_type("turn_complete"))
    assert fake.tool_responses and fake.tool_responses[0].name == "search_knowledge"
    assert "graph" not in fake.tool_responses[0].response  # UI-only data not sent to the model


def test_unconfirmed_write_rejected_over_ws(client, fake):
    with session(client) as ws:
        recv_until(ws, is_type("ready"))
        ws.send_text(json.dumps({"type": "text", "text": "unconfirmed order"}))
        seen = recv_until(ws, is_type("tool_call"))
        assert "NOT_CONFIRMED" in seen[-1]["result"]["error"]
    assert client.get("/api/work_orders?client=client-4").json()["items"] == []


def test_reconnect_on_goaway_uses_resumption_handle(client, fake):
    with session(client) as ws:
        recv_until(ws, is_type("ready"))
        ws.send_text(json.dumps({"type": "text", "text": "goaway"}))
        recv_until(ws, is_type("reconnecting"))
        recv_until(ws, is_type("resumed"))
        # session continues after the reconnect
        ws.send_text(json.dumps({"type": "text", "text": "interrupt me"}))
        recv_until(ws, is_type("interrupted"))
    assert len(fake.sessions) == 2
    assert fake.handles == [None, "h0"]


def test_frame_limits_and_bad_json(client, settings):
    with session(client) as ws:
        recv_until(ws, is_type("ready"))
        ws.send_bytes(b"\x00" * (settings.max_frame_bytes + 2))
        err = recv_until(ws, is_type("error"))[-1]
        assert err["code"] == "bad_frame"
        ws.send_text("{not json")
        assert recv_until(ws, is_type("error"))[-1]["code"] == "bad_json"


def test_unknown_client_rejected(client):
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws?client=client-99") as ws:
            ws.receive()


def test_token_and_origin(settings, fake):
    s = settings.model_copy(update={"demo_auth_token": "secret"})
    app = create_app(s, connector_factory=lambda: fake)
    from starlette.websockets import WebSocketDisconnect
    with TestClient(app) as c:
        assert c.get("/api/metrics").status_code == 401
        assert c.get("/api/metrics", headers={"X-Demo-Token": "secret"}).status_code == 200
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect("/ws?token=wrong") as ws:
                ws.receive()
        with session(c, "/ws?token=secret") as ws:
            recv_until(ws, is_type("ready"))
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect("/ws?token=secret", headers={"origin": "https://evil.example"}) as ws:
                ws.receive()


def test_rate_limit(settings, fake):
    s = settings.model_copy(update={"ws_connects_per_minute": 2})
    app = create_app(s, connector_factory=lambda: fake)
    from starlette.websockets import WebSocketDisconnect
    with TestClient(app) as c:
        for _ in range(2):
            with session(c) as ws:
                recv_until(ws, is_type("ready"))
        with pytest.raises(WebSocketDisconnect):
            with c.websocket_connect("/ws") as ws:
                ws.receive()


def test_http_endpoints(client):
    cfg = client.get("/api/config").json()
    assert len(cfg["clients"]) == 4 and len(cfg["technicians"]) == 4
    assert client.get("/healthz").json()["ok"]
    ov = client.get("/api/graph/overview?client=client-4").json()
    assert ov["nodes"] and "Acme" not in json.dumps(ov)
    assert client.get("/api/kb_stats").json()["fixes"] >= 14
    steps = client.get("/api/demo_script").json()["steps"]
    assert len(steps) == 7 and steps[0]["say"]
    node = client.get("/api/nodes/TKT-101?client=client-4").json()
    assert "Acme" not in node["text"]
    assert client.get("/api/nodes/CL-1").status_code == 404


def test_pwa_files_served_with_correct_headers(settings, fake, tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><title>Ustaad</title>")
    (dist / "sw.js").write_text("self.addEventListener('fetch',()=>{})")
    (dist / "manifest.webmanifest").write_text('{"name":"Ustaad"}')
    (dist / "assets" / "app-abc123.js").write_text("console.log(1)")
    s = settings.model_copy(update={"frontend_dist": str(dist)})
    with TestClient(create_app(s, connector_factory=lambda: fake)) as c:
        sw = c.get("/sw.js")
        assert sw.status_code == 200 and sw.headers["content-type"].startswith("text/javascript")
        assert sw.headers["cache-control"] == "no-cache" and sw.headers["service-worker-allowed"] == "/"
        man = c.get("/manifest.webmanifest")
        assert man.headers["content-type"].startswith("application/manifest+json")
        assert c.get("/some/deep/link").headers["cache-control"] == "no-cache"  # SPA fallback
        assert "immutable" in c.get("/assets/app-abc123.js").headers["cache-control"]
        assert c.get("/api/does-not-exist").status_code == 404
        assert c.get("/api/kb_stats").status_code == 200
