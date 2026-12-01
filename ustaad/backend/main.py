"""Ustaad voice server: browser <-WebSocket-> this server <-Live API-> Gemini."""
import asyncio
import json
import os

from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket
from fastapi.responses import FileResponse
from google import genai
from google.genai import types

load_dotenv()
from . import db, tools  # noqa: E402

MODEL = os.getenv("LIVE_MODEL", "gemini-3.8-live")
FRONTEND = os.path.join(os.path.dirname(__file__), "..", "frontend")

SYSTEM_PROMPT = """You are Ustaad, a hands-free voice assistant for field technicians of XYZ Field \
Services, who repair machinery and computers at client companies.
Technician: {technician}. Current client site: {client}.

LANGUAGE: Always reply in the language the technician is speaking (Hindi, Tamil, English or a mix \
such as Hinglish/Tanglish). Switch if they switch.
STYLE: Spoken, short, max 3 sentences. No lists, no markdown. The technician is busy and the \
place is noisy.
KNOWLEDGE: For any technical question, call search_knowledge first, with the query in English. \
Answer ONLY from the results. Mention the source id briefly (for example "fix note 2" or \
"manual 1"). If results say another client site, say "another client site", never a client name. \
If nothing is found, say so honestly; do not guess.
ACTIONS: Before create_work_order, read back machine, issue and priority and wait for a clear yes; \
only then call it with confirmed=true. After the technician says they fixed something, summarise \
machine type, symptom, root cause and fix in one sentence, ask if it is correct, and only after a \
yes call log_fix_note with confirmed=true (fields in English). After a repair is discussed and no \
fix is logged yet, ask once what was fixed so other technicians can benefit.
If the technician interrupts, stop and listen."""

CONFIG = {
    "response_modalities": ["AUDIO"],
    "tools": [{"function_declarations": tools.DECLARATIONS}],
    "input_audio_transcription": {},
    "output_audio_transcription": {},
}

app = FastAPI()
db.init()


@app.get("/")
async def index():
    return FileResponse(os.path.join(FRONTEND, "index.html"))


@app.get("/api/state")
async def api_state():
    return db.state()


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    ctx = {
        "technician": ws.query_params.get("technician", "Technician"),
        "client": ws.query_params.get("client", "Unknown client"),
    }
    config = dict(CONFIG)
    config["system_instruction"] = SYSTEM_PROMPT.format(**ctx)

    async def send_json(obj):
        await ws.send_text(json.dumps(obj))

    try:
        client = genai.Client()  # reads GOOGLE_API_KEY or Vertex env vars
        async with client.aio.live.connect(model=MODEL, config=config) as session:
            await send_json({"type": "ready", "model": MODEL})

            async def browser_to_gemini():
                while True:
                    msg = await ws.receive()
                    if msg["type"] == "websocket.disconnect":
                        return
                    if msg.get("bytes"):
                        await session.send_realtime_input(
                            audio=types.Blob(data=msg["bytes"], mime_type="audio/pcm;rate=16000"))

            async def gemini_to_browser():
                while True:  # receive() ends each turn; loop for the whole conversation
                    async for m in session.receive():
                        if m.data:
                            await ws.send_bytes(m.data)
                        sc = m.server_content
                        if sc:
                            if sc.interrupted:
                                await send_json({"type": "interrupted"})
                            if sc.input_transcription and sc.input_transcription.text:
                                await send_json({"type": "in", "text": sc.input_transcription.text})
                            if sc.output_transcription and sc.output_transcription.text:
                                await send_json({"type": "out", "text": sc.output_transcription.text})
                            if sc.turn_complete:
                                await send_json({"type": "turn_complete"})
                        if m.tool_call:
                            responses = []
                            for fc in m.tool_call.function_calls:
                                args = dict(fc.args or {})
                                result = tools.dispatch(fc.name, args, ctx)
                                await send_json({"type": "tool", "name": fc.name,
                                                 "args": args, "result": result})
                                responses.append(types.FunctionResponse(
                                    id=fc.id, name=fc.name, response=result))
                            await session.send_tool_response(function_responses=responses)

            tasks = [asyncio.create_task(browser_to_gemini()),
                     asyncio.create_task(gemini_to_browser())]
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for t in pending:
                t.cancel()
            for t in done:
                if t.exception():
                    raise t.exception()
    except Exception as e:  # surface setup errors (bad model id, auth) in the UI
        try:
            await send_json({"type": "error", "text": f"{type(e).__name__}: {e}"})
        except Exception:
            pass
    finally:
        try:
            await ws.close()
        except Exception:
            pass
