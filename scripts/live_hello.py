"""M0 check: one Live API round trip with real credentials (reads ../.env).

    .venv/Scripts/python scripts/live_hello.py            # text in -> audio + transcript out
    .venv/Scripts/python scripts/live_hello.py --tools    # also checks one search_knowledge tool call

Prints the model id, the output transcription, bytes of audio received, time to first audio and
usage metadata. Exit code 0 on success.
"""
import argparse
import asyncio
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from google.genai import types  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.live.session import GeminiConnector  # noqa: E402
from app.tools.registry import DECLARATIONS  # noqa: E402


async def main(with_tools: bool) -> int:
    s = get_settings()
    conn = GeminiConnector(s)
    cfg = types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        output_audio_transcription=types.AudioTranscriptionConfig(),
        system_instruction="You are a test assistant. Reply in one short sentence.",
        tools=[types.Tool(function_declarations=[types.FunctionDeclaration(**d) for d in DECLARATIONS])] if with_tools else None,
    )
    prompt = ("Use search_knowledge to look up 'UPS beeping battery fault' then say the fix."
              if with_tools else "Say hello to the field technician in Hindi.")
    print(f"model={conn.model} vertex={s.google_genai_use_vertexai} location={s.google_cloud_location}")
    t0 = time.monotonic()
    first_audio, audio, text = None, 0, ""
    async with conn.connect(cfg) as session:
        if s.live_text_input_method == "client_content":
            await session.send_client_content(turns=types.Content(role="user", parts=[types.Part(text=prompt)]))
        else:
            await session.send_realtime_input(text=prompt)
        done = False
        while not done:
            async for m in session.receive():
                if m.data:
                    audio += len(m.data)
                    first_audio = first_audio or time.monotonic() - t0
                sc = m.server_content
                if sc and sc.output_transcription and sc.output_transcription.text:
                    text += sc.output_transcription.text
                if m.tool_call:
                    for fc in m.tool_call.function_calls:
                        print(f"tool_call: {fc.name}({dict(fc.args or {})})")
                    await session.send_tool_response(function_responses=[types.FunctionResponse(
                        id=fc.id, name=fc.name,
                        response={"results": [{"source_id": "FIX-6", "fix": "Replace the full battery bank, never a single cell."}]})
                        for fc in m.tool_call.function_calls])
                if m.usage_metadata:
                    print("usage:", m.usage_metadata.model_dump(exclude_none=True))
                if sc and sc.turn_complete:
                    done = True
    print(f"transcript: {text!r}")
    print(f"audio bytes: {audio}  first audio after: {first_audio and round(first_audio * 1000)} ms")
    return 0 if audio else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tools", action="store_true")
    sys.exit(asyncio.run(main(ap.parse_args().tools)))
