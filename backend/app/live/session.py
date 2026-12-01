"""Live session connectors.

`GeminiConnector` opens a real Gemini Live API session through google-genai.
`MockConnector` is an offline, rule-based stand-in (LIVE_MODE=mock) that speaks the same message
types, so the whole UI and tool pipeline can be exercised without credentials. It is labelled MOCK
in the UI and the README. It only understands typed English text.
"""
from __future__ import annotations

import asyncio
import math
import re
import struct
import uuid
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Protocol

from google.genai import types

from ..config import Settings


class LiveSessionLike(Protocol):
    async def send_realtime_input(self, **kwargs: Any) -> None: ...
    async def send_client_content(self, **kwargs: Any) -> None: ...
    async def send_tool_response(self, **kwargs: Any) -> None: ...
    def receive(self) -> AsyncIterator[types.LiveServerMessage]: ...


class Connector(Protocol):
    name: str
    model: str

    def connect(self, config: types.LiveConnectConfig) -> Any: ...  # async context manager


class GeminiConnector:
    name = "gemini"

    def __init__(self, settings: Settings):
        from google import genai

        self.model = settings.live_model
        if settings.google_genai_use_vertexai:
            self.client = genai.Client(vertexai=True, project=settings.google_cloud_project or None,
                                       location=settings.google_cloud_location)
        else:
            self.client = genai.Client(api_key=settings.google_api_key or None)

    def connect(self, config: types.LiveConnectConfig):
        return self.client.aio.live.connect(model=self.model, config=config)


# =============================================================================== mock
def _tone(ms: int = 240, hz: float = 660.0, rate: int = 24_000) -> bytes:
    n = int(rate * ms / 1000)
    return b"".join(struct.pack("<h", int(4000 * math.sin(2 * math.pi * hz * i / rate)
                                         * min(1.0, i / 600, (n - i) / 600))) for i in range(n))


_YES = re.compile(r"^\s*(yes|yeah|yep|haan|ha|han|ji|ok|okay|correct|sahi|seri|sari|aama|confirm)\b", re.I)
_NO = re.compile(r"^\s*(no|nahi|nahin|illa|cancel|wrong|galat)\b", re.I)
_WO = re.compile(r"\b(ticket|work order|workorder|wo)\b", re.I)
_PRIORITY = re.compile(r"\b(low|medium|high|critical|urgent)\b", re.I)
_LOGFIX = re.compile(r"^\s*(log fix|fixed|fix note)\s*:\s*(.+)$", re.I)
_OUTCOME_OK = re.compile(r"\b(it worked|worked|fix ho gaya|ho gaya|solved|aachu|sari aachu)\b", re.I)
_OUTCOME_BAD = re.compile(r"\b(did not work|didn't work|not worked|nahi hua|aagala)\b", re.I)


class MockSession:
    """Rule-based fake model. Emits real google.genai LiveServerMessage objects."""

    def __init__(self, config: types.LiveConnectConfig):
        self.config = config
        self.out: asyncio.Queue[types.LiveServerMessage | None] = asyncio.Queue()
        self.tool_waiter: asyncio.Future | None = None
        self.pending: tuple[str, dict] | None = None
        self.last_answer: dict | None = None
        self.last_fix: str | None = None
        self.warned_audio = False
        self._task: asyncio.Task | None = None
        self.out.put_nowait(types.LiveServerMessage(
            session_resumption_update=types.LiveServerSessionResumptionUpdate(
                new_handle="mock-" + uuid.uuid4().hex[:8], resumable=True)))

    # ---- client -> "model"
    async def send_realtime_input(self, *, audio=None, text=None, audio_stream_end=None, **_: Any) -> None:
        if text:
            self._start(text)
        elif audio is not None and not self.warned_audio:
            self.warned_audio = True
            self._start(None, say="Mock mode: I cannot hear audio. Please type your question.")

    async def send_client_content(self, *, turns=None, turn_complete: bool = True, **_: Any) -> None:
        turns = turns if isinstance(turns, list) else [turns]
        text = " ".join(p.text for t in turns if t for p in (t.parts or []) if p.text)
        if text:
            self._start(text)

    async def send_tool_response(self, *, function_responses, **_: Any) -> None:
        if self.tool_waiter and not self.tool_waiter.done():
            frs = function_responses if isinstance(function_responses, list) else [function_responses]
            self.tool_waiter.set_result(frs[0].response if hasattr(frs[0], "response") else frs[0]["response"])

    async def receive(self) -> AsyncIterator[types.LiveServerMessage]:
        while True:
            m = await self.out.get()
            if m is None:
                raise ConnectionError("mock session closed")
            yield m
            if m.server_content and m.server_content.turn_complete:
                return

    # ---- behaviour
    def _start(self, text: str | None, say: str | None = None) -> None:
        if self._task and not self._task.done():
            self._task.cancel()  # barge-in: a new input interrupts the current answer
            self.out.put_nowait(types.LiveServerMessage(server_content=types.LiveServerContent(interrupted=True)))
        self._task = asyncio.create_task(self._respond(text, say))

    async def _call(self, name: str, args: dict) -> dict:
        loop = asyncio.get_running_loop()
        self.tool_waiter = loop.create_future()
        self.out.put_nowait(types.LiveServerMessage(tool_call=types.LiveServerToolCall(
            function_calls=[types.FunctionCall(id="call-" + uuid.uuid4().hex[:6], name=name, args=args)])))
        return await self.tool_waiter

    async def _say(self, text: str) -> None:
        await asyncio.sleep(0.15)  # pretend thinking time
        audio = _tone()
        for i in range(0, len(audio), 4800):
            self.out.put_nowait(types.LiveServerMessage(server_content=types.LiveServerContent(
                model_turn=types.Content(role="model", parts=[types.Part(inline_data=types.Blob(
                    data=audio[i:i + 4800], mime_type="audio/pcm;rate=24000"))]))))
        words = text.split()
        for i in range(0, len(words), 6):
            await asyncio.sleep(0.05)
            self.out.put_nowait(types.LiveServerMessage(server_content=types.LiveServerContent(
                output_transcription=types.Transcription(text=" ".join(words[i:i + 6]) + " "))))
        self.out.put_nowait(types.LiveServerMessage(
            server_content=types.LiveServerContent(turn_complete=True),
            usage_metadata=types.UsageMetadata(prompt_token_count=40 + len(text) // 2,
                                               response_token_count=len(words) * 3,
                                               total_token_count=40 + len(text) // 2 + len(words) * 3)))

    async def _respond(self, text: str | None, say: str | None) -> None:
        try:
            if say or text is None:
                return await self._say(say or "")
            await self._handle(text.strip())
        except asyncio.CancelledError:
            pass

    async def _handle(self, t: str) -> None:
        if self.pending and _YES.search(t):
            kind, args = self.pending
            self.pending = None
            r = await self._call(kind, {**args, "confirmed": True})
            return await self._say(r.get("say") or r.get("error") or "Done.")
        if self.pending and _NO.search(t):
            self.pending = None
            return await self._say("Okay, cancelled. Nothing was saved.")
        if m := _LOGFIX.match(t):
            parts = [p.strip() for p in re.split(r"[;|]", m.group(2))]
            if len(parts) < 3:
                return await self._say("Mock mode format: log fix: machine; symptom; cause; fix")
            machine, symptom = parts[0], parts[1]
            cause, fix = (parts[2], parts[3]) if len(parts) >= 4 else (None, parts[2])
            args = {"machine_type": machine, "symptom": symptom, "fix": fix}
            if cause:
                args["root_cause"] = cause
            self.pending = ("log_fix_note", args)
            return await self._say(f"So on the {machine}, {symptom}" + (f", caused by {cause}" if cause else "")
                                   + f", and you fixed it by: {fix}. Is that correct?")
        if _WO.search(t):
            p = _PRIORITY.search(t)
            pr = (p.group(1).lower() if p else "medium").replace("urgent", "high")
            a = self.last_answer or {}
            args = {"machine": (a.get("machine") or "machine at this site"),
                    "issue": (a.get("symptom") or t)[:200], "priority": pr}
            self.pending = ("create_work_order", args)
            return await self._say(f"Work order for {args['machine']}: {args['issue']}, priority {pr}. Shall I create it?")
        if self.last_fix and (_OUTCOME_BAD.search(t) or _OUTCOME_OK.search(t)):
            worked = not _OUTCOME_BAD.search(t)
            r = await self._call("record_fix_outcome", {"fix_id": self.last_fix, "worked": worked, "confirmed": True})
            if r.get("error"):
                return await self._say(r["error"])
            return await self._say(f"Noted. {self.last_fix} confidence is now {round(r['confidence'] * 100)} percent.")
        r = await self._call("search_knowledge", {"query": t})
        if r.get("results"):
            ans = r.get("answer") or {}
            top = r["results"][0]
            self.last_fix = ans.get("best_fix_id")
            self.last_answer = {"machine": r.get("machine_type") or "machine",
                                "symptom": ans.get("symptom")}
            body = ans.get("fix") or top.get("excerpt") or top.get("summary")
            where = ans.get("where") or top.get("where")
            return await self._say(f"From {top['source_id']}, {where}: {body}")
        g = await self._call("flag_knowledge_gap", {"question": t})
        return await self._say("I do not know this one yet. " + (g.get("say") or ""))

    async def close(self) -> None:
        if self._task:
            self._task.cancel()
        self.out.put_nowait(None)


class MockConnector:
    name = "mock"

    def __init__(self, settings: Settings):
        self.model = "MOCK (offline rule-based, not Gemini)"

    @asynccontextmanager
    async def connect(self, config: types.LiveConnectConfig):
        s = MockSession(config)
        try:
            yield s
        finally:
            await s.close()


def make_connector(settings: Settings) -> Connector:
    if settings.live_mode.lower() == "mock":
        return MockConnector(settings)
    return GeminiConnector(settings)
