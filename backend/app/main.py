"""FastAPI app: /healthz, /api/*, /ws, and the built frontend."""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import uuid
from collections import defaultdict, deque
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, Header, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import metrics as M
from .config import REPO_DIR, Settings, get_settings
from .kg.ingest import ensure_seeded
from .kg.masking import Masker
from .kg.retrieval import Retriever
from .kg.store import Store
from .live.bridge import Bridge
from .live.session import Connector, make_connector
from .logging_setup import session_id_var, setup_logging
from .tools.context import ToolContext
from .tools.ticketing import SqliteTicketing

log = logging.getLogger("ustaad.main")


class AppState:
    def __init__(self, settings: Settings, connector_factory=None):
        self.settings = settings
        self.store = Store(settings.db_path)
        ensure_seeded(self.store, settings)
        self.ticketing = SqliteTicketing(self.store)
        self.connector_factory = connector_factory or (lambda: make_connector(settings))
        self._connects: dict[str, deque] = defaultdict(deque)
        seed = json.loads((Path(settings.data_dir) / "seed_graph.json").read_text(encoding="utf-8"))
        self.technicians = {t["id"]: t for t in seed["technicians"]}

    def clients(self) -> dict[str, dict]:
        return {c["id"]: c for c in self.store.clients()}

    def allow_connect(self, ip: str) -> bool:
        q, now = self._connects[ip], time.monotonic()
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= self.settings.ws_connects_per_minute:
            return False
        q.append(now)
        return True


def create_app(settings: Settings | None = None, connector_factory=None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging(settings.log_level)
    state = AppState(settings, connector_factory)
    app = FastAPI(title="Ustaad", version="1.0.0")
    app.state.ustaad = state
    app.add_middleware(CORSMiddleware, allow_origins=settings.origins, allow_credentials=False,
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type", "X-Demo-Token"])
    if not settings.demo_auth_token:
        log.warning("DEMO_AUTH_TOKEN is empty: API and WebSocket auth are DISABLED (local dev only)")

    def check_token(x_demo_token: str | None = Header(default=None), token: str | None = Query(default=None)) -> None:
        if settings.demo_auth_token and (x_demo_token or token) != settings.demo_auth_token:
            raise HTTPException(401, "invalid or missing demo token")

    def resolve_client(client: str | None) -> str:
        cl = state.clients()
        if client is None:
            return "client-4"
        if client not in cl:
            raise HTTPException(400, f"unknown client; use one of {sorted(cl)}")
        return client

    # ------------------------------------------------------------------ HTTP
    @app.get("/healthz")
    def healthz() -> dict:
        return {"ok": True, "live_mode": settings.live_mode, "model": settings.live_model}

    @app.get("/api/config", dependencies=[Depends(check_token)])
    def api_config() -> dict:
        return {
            "clients": [{"id": c["id"], "name": c["name"]} for c in state.clients().values()],
            "technicians": [{"id": t["id"], "name": t["name"], "person": t["person"]}
                            for t in state.technicians.values()],
            "live_mode": settings.live_mode, "model": settings.live_model,
            "ticketing": state.ticketing.name, "auth_required": bool(settings.demo_auth_token),
        }

    @app.get("/api/work_orders", dependencies=[Depends(check_token)])
    def api_work_orders(client: str | None = None) -> dict:
        cid = resolve_client(client)
        name = state.clients()[cid]["name"]
        return {"system": state.ticketing.name, "mock": True, "items": state.ticketing.list(name)}

    @app.get("/api/gaps", dependencies=[Depends(check_token)])
    def api_gaps(client: str | None = None, status: str | None = "open") -> dict:
        """Reviewer view: all clients when `client` is omitted (names masked only in technician views)."""
        if client:
            resolve_client(client)
        return {"items": state.store.list_gaps(client, status)}

    @app.post("/api/gaps/{gap_id}/task", dependencies=[Depends(check_token)])
    def api_gap_to_task(gap_id: int) -> dict:
        gap = state.store.set_gap_status(gap_id, "task")
        if not gap:
            raise HTTPException(404, "gap not found")
        cname = state.clients().get(gap["client"], {}).get("name", gap["client"] or "XYZ")
        wo = state.ticketing.create(client=cname, machine=f"Knowledge gap: {gap['machine_type'] or 'general'}",
                                    issue=f"Add knowledge for: {gap['question']}"[:500], priority="low",
                                    technician="knowledge-team")
        return {"ok": True, "gap": gap, "work_order_id": wo["work_order_id"]}

    @app.get("/api/kb_stats", dependencies=[Depends(check_token)])
    def api_kb_stats() -> dict:
        return state.store.kb_stats()

    @app.get("/api/graph/overview", dependencies=[Depends(check_token)])
    def api_graph_overview(client: str | None = None) -> dict:
        return Retriever(state.store, settings).overview(resolve_client(client))

    @app.get("/api/nodes/{node_id}", dependencies=[Depends(check_token)])
    def api_node(node_id: str, client: str | None = None) -> dict:
        cid = resolve_client(client)
        n = state.store.get_node(node_id)
        if not n or n.type == "Client":
            raise HTTPException(404, "node not found")
        return Masker(state.store.clients(), cid).mask_obj(
            {"id": n.id, "type": n.type, "label": n.label, "text": n.text, "status": n.status})

    @app.get("/api/metrics", dependencies=[Depends(check_token)])
    def api_metrics() -> dict:
        return M.summary(state.store, settings)

    @app.get("/api/demo_script", dependencies=[Depends(check_token)])
    def api_demo_script() -> dict:
        return {"steps": parse_demo_script(REPO_DIR / "docs" / "DEMO_SCRIPT.md")}

    # ------------------------------------------------------------------ WebSocket
    @app.websocket("/ws")
    async def ws_endpoint(ws: WebSocket) -> None:
        ip = ws.client.host if ws.client else "?"
        origin = ws.headers.get("origin")
        same_origin = bool(origin) and urlparse(origin).netloc == ws.headers.get("host")
        if origin and origin not in settings.origins and not same_origin:
            await ws.close(code=1008, reason="origin not allowed")
            return
        if settings.demo_auth_token and ws.query_params.get("token") != settings.demo_auth_token:
            await ws.close(code=1008, reason="invalid token")
            return
        if not state.allow_connect(ip):
            await ws.close(code=1013, reason="too many connections, retry later")
            return
        tech_id = ws.query_params.get("technician", "tech-4")
        client_id = ws.query_params.get("client", "client-4")
        clients = state.clients()
        if tech_id not in state.technicians or client_id not in clients:
            await ws.close(code=1008, reason="unknown technician or client")
            return

        await ws.accept()
        sid = uuid.uuid4().hex[:12]
        session_id_var.set(sid)
        tech = state.technicians[tech_id]
        ctx = ToolContext(store=state.store, settings=settings, ticketing=state.ticketing,
                          technician_id=tech_id, technician_name=f"{tech['person']} ({tech['name']})",
                          client_id=client_id, client_name=clients[client_id]["name"], session_id=sid)
        inbound: asyncio.Queue = asyncio.Queue(maxsize=80)  # ~8 s of audio while reconnecting
        send_lock = asyncio.Lock()

        async def send_json(obj: dict) -> None:
            async with send_lock:
                await ws.send_text(json.dumps(obj, ensure_ascii=False, default=str))

        async def send_bytes(b: bytes) -> None:
            async with send_lock:
                await ws.send_bytes(b)

        try:
            connector: Connector = state.connector_factory()
        except Exception as e:  # noqa: BLE001 - e.g. missing credentials
            await send_json({"type": "error", "code": "live_unavailable", "message": f"{type(e).__name__}: {e}"[:400]})
            await ws.close()
            return
        bridge = Bridge(connector=connector, settings=settings, ctx=ctx, inbound=inbound,
                        send_json=send_json, send_bytes=send_bytes,
                        metrics=M.MetricsRecorder(state.store, settings, sid))
        await send_json({"type": "kb_stats", **state.store.kb_stats(), "delta_nodes": 0})
        log.info("session start tech=%s client=%s mode=%s", tech_id, client_id, connector.name)

        def put(item: tuple[str, Any]) -> None:
            if inbound.full():  # drop the oldest audio rather than block the socket reader
                try:
                    inbound.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            inbound.put_nowait(item)

        async def reader() -> None:
            started = time.monotonic()
            while True:
                remaining = settings.max_session_seconds - (time.monotonic() - started)
                if remaining <= 0:
                    await send_json({"type": "error", "code": "session_limit", "message": "Session time limit reached."})
                    return
                try:
                    msg = await asyncio.wait_for(ws.receive(), timeout=min(settings.idle_timeout_seconds, remaining))
                except asyncio.TimeoutError:
                    await send_json({"type": "error", "code": "idle_timeout", "message": "Closed after inactivity."})
                    return
                if msg["type"] == "websocket.disconnect":
                    return
                if msg.get("bytes") is not None:
                    b = msg["bytes"]
                    if len(b) > settings.max_frame_bytes or len(b) % 2:
                        await send_json({"type": "error", "code": "bad_frame",
                                         "message": f"audio frame rejected ({len(b)} bytes)"})
                        continue
                    put(("audio", b))
                elif msg.get("text") is not None:
                    try:
                        data = json.loads(msg["text"])
                    except ValueError:
                        await send_json({"type": "error", "code": "bad_json", "message": "invalid JSON"})
                        continue
                    t = data.get("type") if isinstance(data, dict) else None
                    if t == "text":
                        text = str(data.get("text") or "").strip()[: settings.max_text_chars]
                        if text:
                            if settings.debug_transcripts:
                                log.info("text input: %s", text)
                            put(("text", text))
                    elif t == "ptt_end":
                        put(("ptt_end", None))
                    elif t == "end_session":
                        return
                    elif t == "ping":
                        await send_json({"type": "pong"})

        rtask = asyncio.create_task(reader(), name="ws-reader")
        btask = asyncio.create_task(bridge.run(), name="bridge")
        try:
            await asyncio.wait({rtask, btask}, return_when=asyncio.FIRST_COMPLETED)
        except WebSocketDisconnect:
            pass
        finally:
            bridge.stop()
            try:
                inbound.put_nowait(("end", None))
            except asyncio.QueueFull:
                pass
            for t in (rtask, btask):
                if not t.done():
                    t.cancel()
            await asyncio.gather(rtask, btask, return_exceptions=True)
            try:
                await ws.close()
            except Exception:  # noqa: BLE001
                pass
            log.info("session end")

    # ------------------------------------------------------------------ frontend
    dist = Path(settings.frontend_dist)
    if (dist / "index.html").exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        # PWA: the service worker and the page must always be revalidated so updates arrive;
        # hashed build assets never change, so browsers may keep them for a year.
        no_cache = {"Cache-Control": "no-cache"}

        @app.middleware("http")
        async def static_cache_headers(request, call_next):
            resp = await call_next(request)
            if request.url.path.startswith("/assets/") and resp.status_code == 200:
                resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            return resp

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            if path.startswith("api/"):
                raise HTTPException(404, "unknown API path")
            f = (dist / path).resolve()
            if path and f.is_file() and dist.resolve() in f.parents:
                if f.name == "sw.js":
                    return FileResponse(f, media_type="text/javascript",
                                        headers={**no_cache, "Service-Worker-Allowed": "/"})
                if f.suffix == ".webmanifest":
                    return FileResponse(f, media_type="application/manifest+json", headers=no_cache)
                return FileResponse(f)
            return FileResponse(dist / "index.html", headers=no_cache)
    else:
        @app.get("/", include_in_schema=False)
        def no_frontend():
            return JSONResponse({"message": "Frontend not built. Run `npm run build` in frontend/ or "
                                            "use the Vite dev server on :5173."})

    return app


_STEP = re.compile(r"^##\s+Step\s+(\d+)\s*[:.-]\s*(.+)$")


def parse_demo_script(path: Path) -> list[dict]:
    """Parse '## Step N: title' sections with '**Say:**' / '**Expect:**' lines."""
    if not path.exists():
        return []
    steps: list[dict] = []
    cur: dict | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        m = _STEP.match(line.strip())
        if m:
            cur = {"n": int(m.group(1)), "title": m.group(2).strip(), "say": [], "expect": [], "setup": []}
            steps.append(cur)
            continue
        if cur is None:
            continue
        s = line.strip()
        for key, label in (("say", "**Say:**"), ("expect", "**Expect:**"), ("setup", "**Setup:**")):
            if s.startswith(label) or s.startswith("- " + label):
                val = s.split(label, 1)[1].strip().strip('"').strip("“”")
                if val:
                    cur[key].append(val)
    return steps


# Run with:  uvicorn app.main:create_app --factory --port 8000
