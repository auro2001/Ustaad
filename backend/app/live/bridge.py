"""Browser <-> Gemini Live bridge with reconnect, goAway handling, tool dispatch and latency.

Inbound items (from the browser reader in main.py) are put on `inbound`:
    ("audio", bytes) PCM16 16 kHz mono | ("text", str) | ("ptt_end", None) | ("end", None)
The browser reader lives for the whole WebSocket, so audio keeps buffering while we reconnect.
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Awaitable, Callable

from google.genai import types

from ..config import Settings
from ..metrics import MetricsRecorder, detect_language, rms_pcm16
from ..tools.context import ToolContext
from ..tools.registry import DECLARATIONS, WRITE_TOOLS, dispatch, for_model
from .prompts import build_system_prompt
from .session import Connector

log = logging.getLogger("ustaad.bridge")

SendJson = Callable[[dict], Awaitable[None]]
SendBytes = Callable[[bytes], Awaitable[None]]


def build_config(settings: Settings, ctx: ToolContext, handle: str | None) -> types.LiveConnectConfig:
    """Field names verified against google-genai 3.6.1 (see docs/UNVERIFIED.md)."""
    kwargs: dict[str, Any] = dict(
        response_modalities=[types.Modality.AUDIO],
        system_instruction=build_system_prompt(f"{ctx.technician_name}", ctx.client_name),
        tools=[types.Tool(function_declarations=[types.FunctionDeclaration(**d) for d in DECLARATIONS])],
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        context_window_compression=types.ContextWindowCompressionConfig(
            trigger_tokens=settings.compression_trigger_tokens,
            sliding_window=types.SlidingWindow(target_tokens=settings.compression_target_tokens)),
        session_resumption=types.SessionResumptionConfig(handle=handle),
    )
    if settings.live_voice:
        kwargs["speech_config"] = types.SpeechConfig(voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=settings.live_voice)))
    return types.LiveConnectConfig(**kwargs)


class _Vad:
    """Adaptive energy detector used only for the latency reference point (not for turn-taking).

    The noise floor follows the quietest recent level, so steady factory noise is not "speech".
    """

    def __init__(self) -> None:
        self.floor = 300.0

    def voiced(self, rms: float) -> bool:
        if rms < self.floor:
            self.floor = 0.7 * self.floor + 0.3 * rms
        else:
            self.floor = min(self.floor * 1.002 + 0.5, 6000.0)  # slowly rise in sustained noise
        return rms > max(3.0 * self.floor, 600.0)


class Bridge:
    def __init__(self, *, connector: Connector, settings: Settings, ctx: ToolContext,
                 inbound: asyncio.Queue, send_json: SendJson, send_bytes: SendBytes,
                 metrics: MetricsRecorder):
        self.connector, self.s, self.ctx = connector, settings, ctx
        self.inbound, self.send_json, self.send_bytes = inbound, send_json, send_bytes
        self.metrics = metrics
        self.handle: str | None = None
        self.stopped = False
        self.turn_id = 1
        # latency bookkeeping (server monotonic clock, seconds)
        self.vad = _Vad()
        self.user_end_at: float | None = None      # best "user stopped" reference so far
        self.user_end_basis: str | None = None
        self.awaiting_response = False
        self.model_speaking = False
        self.input_kind: str | None = None
        self.turn_lang: str | None = None
        self.turn_latency: float | None = None
        self._in_text = ""

    # ------------------------------------------------------------------ public
    async def run(self) -> None:
        attempts = 0
        first = True
        while not self.stopped:
            reason = "closed"
            try:
                cfg = build_config(self.s, self.ctx, self.handle)
                async with self.connector.connect(cfg) as session:
                    await self.send_json({"type": "ready" if first else "resumed",
                                          "model": self.connector.model, "mode": self.connector.name,
                                          "session_id": self.ctx.session_id})
                    first, attempts = False, 0
                    reason = await self._run_session(session)
            except Exception as e:  # noqa: BLE001 - connection errors trigger a reconnect
                reason = f"error: {type(e).__name__}"
                log.warning("live session ended: %s", e, extra={"session_id": self.ctx.session_id})
                if first:  # never connected: surface the error and stop (bad model id, auth, region)
                    await self._safe_send({"type": "error", "code": "live_connect_failed",
                                           "message": f"{type(e).__name__}: {e}"[:500]})
                    return
            if self.stopped or reason == "stop":
                return
            attempts += 1
            if attempts > self.s.max_reconnects:
                await self._safe_send({"type": "error", "code": "reconnect_failed",
                                       "message": f"Gave up after {self.s.max_reconnects} reconnects ({reason})."})
                return
            await self._safe_send({"type": "reconnecting", "attempt": attempts, "reason": reason,
                                   "resumable": bool(self.handle)})
            await asyncio.sleep(min(0.25 * 2 ** (attempts - 1), 4.0))

    def stop(self) -> None:
        self.stopped = True

    # ------------------------------------------------------------------ one Live connection
    async def _run_session(self, session: Any) -> str:
        pump = asyncio.create_task(self._pump(session), name="pump")
        recv = asyncio.create_task(self._receive(session), name="recv")
        try:
            done, _ = await asyncio.wait({pump, recv}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for t in (pump, recv):
                if not t.done():
                    t.cancel()
            await asyncio.gather(pump, recv, return_exceptions=True)
        task = done.pop()
        exc = task.exception()
        if exc:
            raise exc
        return task.result()

    async def _pump(self, session: Any) -> str:
        """Browser -> Gemini."""
        while True:
            kind, payload = await self.inbound.get()
            now = time.monotonic()
            if kind == "end":
                self.stopped = True
                return "stop"
            if kind == "audio":
                if self.vad.voiced(rms_pcm16(payload)):
                    self._mark_user(now, "last voiced audio frame", "audio")
                await session.send_realtime_input(
                    audio=types.Blob(data=payload, mime_type="audio/pcm;rate=16000"))
            elif kind == "ptt_end":
                self._mark_user(now, "push-to-talk release", "audio")
                await session.send_realtime_input(audio_stream_end=True)
            elif kind == "text":
                self._mark_user(now, "typed text sent", "text")
                self.turn_lang = detect_language(payload)
                if self.s.live_text_input_method == "client_content":
                    await session.send_client_content(
                        turns=types.Content(role="user", parts=[types.Part(text=payload)]), turn_complete=True)
                else:
                    await session.send_realtime_input(text=payload)

    def _mark_user(self, now: float, basis: str, kind: str) -> None:
        # Only the user's speech/text after the model finished counts as "end of the user's turn".
        if self.model_speaking and kind == "audio":
            return
        self.user_end_at, self.user_end_basis = now, basis
        self.awaiting_response = True
        self.input_kind = kind

    async def _receive(self, session: Any) -> str:
        """Gemini -> browser. `session.receive()` ends after each turn, so loop."""
        empty_rounds = 0
        while True:
            got = False
            async for m in session.receive():
                got = True
                r = await self._on_message(session, m)
                if r:
                    return r
            empty_rounds = 0 if got else empty_rounds + 1
            if empty_rounds >= 3:
                raise ConnectionError("live stream closed")

    async def _on_message(self, session: Any, m: types.LiveServerMessage) -> str | None:
        if m.session_resumption_update and m.session_resumption_update.resumable \
                and m.session_resumption_update.new_handle:
            self.handle = m.session_resumption_update.new_handle
        if m.go_away is not None:
            log.info("goAway received, time_left=%s", m.go_away.time_left,
                     extra={"session_id": self.ctx.session_id})
            return "goaway" if self.handle else None
        if m.usage_metadata:  # before turn_complete so usage is attributed to this turn
            usage = m.usage_metadata.model_dump(mode="json", exclude_none=True)
            cost = await asyncio.to_thread(self.metrics.usage, self.turn_id, usage)
            priced = any([self.s.price_input_text, self.s.price_input_audio,
                          self.s.price_output_text, self.s.price_output_audio])
            await self.send_json({"type": "usage", "turn_id": self.turn_id, "usage": usage,
                                  "cost_usd": round(cost, 6) if priced else None})
        sc = m.server_content
        if sc:
            if sc.input_transcription and sc.input_transcription.text:
                txt = sc.input_transcription.text
                self._in_text = (self._in_text + txt)[-400:]
                self.turn_lang = detect_language(self._in_text)
                if not self.model_speaking:
                    # fallback reference when the energy detector saw nothing (very quiet mic)
                    if not self.awaiting_response:
                        self._mark_user(time.monotonic(), "last input transcription", "audio")
                await self.send_json({"type": "transcript_in", "text": txt, "lang": self.turn_lang,
                                      "turn_id": self.turn_id})
            if sc.model_turn and sc.model_turn.parts:
                for p in sc.model_turn.parts:
                    if p.inline_data and p.inline_data.data:
                        await self._on_audio(p.inline_data.data)
            if sc.output_transcription and sc.output_transcription.text:
                await self.send_json({"type": "transcript_out", "text": sc.output_transcription.text,
                                      "turn_id": self.turn_id})
            if sc.interrupted:
                self.model_speaking = False
                await self.send_json({"type": "interrupted", "turn_id": self.turn_id})
            if sc.turn_complete:
                await self._finish_turn()
        if m.tool_call and m.tool_call.function_calls:
            await self._on_tool_call(session, m.tool_call.function_calls)
        return None

    async def _on_audio(self, data: bytes) -> None:
        if not self.model_speaking:
            self.model_speaking = True
            if self.awaiting_response and self.user_end_at is not None:
                # First model audio byte after the user's turn. The number INCLUDES the server-side
                # end-of-speech detection delay (Gemini VAD silence window), model time and any tool
                # time; it EXCLUDES browser<->server network time and client playback buffering.
                self.turn_latency = round((time.monotonic() - self.user_end_at) * 1000, 1)
                self.awaiting_response = False
                await self.send_json({"type": "metrics", "first_audio_latency_ms": self.turn_latency,
                                      "turn_id": self.turn_id, "basis": self.user_end_basis})
        await self.send_bytes(data)

    async def _finish_turn(self) -> None:
        self.model_speaking = False
        await asyncio.to_thread(self.metrics.turn, self.turn_id, self.input_kind, self.turn_lang,
                                self.turn_latency)
        await self.send_json({"type": "turn_complete", "turn_id": self.turn_id})
        self.turn_id += 1
        self.turn_latency, self.input_kind, self._in_text = None, None, ""

    async def _on_tool_call(self, session: Any, calls: list[types.FunctionCall]) -> None:
        responses = []
        for fc in calls:
            args = dict(fc.args or {})
            self.ctx.events = []
            # run in a thread so audio relay never stalls on SQLite
            result, ms = await asyncio.to_thread(dispatch, fc.name or "", args, self.ctx)
            ok = "error" not in result
            resolved = fc.name == "search_knowledge" and bool(result.get("results"))
            await asyncio.to_thread(self.metrics.tool, fc.name or "?", ok, ms, resolved)
            responses.append(types.FunctionResponse(id=fc.id, name=fc.name, response=for_model(result)))
            await self.send_json({"type": "tool_call", "name": fc.name, "args": args,
                                  "result": for_model(result), "latency_ms": ms, "ok": ok,
                                  "write": fc.name in WRITE_TOOLS, "turn_id": self.turn_id})
            if fc.name == "search_knowledge":
                await self.send_json({"type": "sources", "items": result.get("results", []),
                                      "answer": result.get("answer"), "turn_id": self.turn_id})
                await self.send_json({"type": "graph", **result.get("graph", {"nodes": [], "edges": [], "used_ids": []}),
                                      "reason": "answer"})
            for ev in self.ctx.events:
                await self.send_json(ev)
        await session.send_tool_response(function_responses=responses)

    async def _safe_send(self, obj: dict) -> None:
        try:
            await self.send_json(obj)
        except Exception:  # noqa: BLE001 - browser already gone
            pass
