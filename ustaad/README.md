# Ustaad: voice knowledge-and-action agent for XYZ Field Services

Story: XYZ technicians repair machines/computers at many client companies.
Person1 fixes something at Client1 and tells Ustaad -> the fix is saved (client name kept
private) -> Person4 at Client4 hits the same problem and gets the answer by voice.

## Run
    python -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env        # fill in Vertex project OR an API key; set LIVE_MODEL
    python -m tests.test_tools  # offline tests, no API needed
    uvicorn backend.main:app --reload --port 8000
    # open http://localhost:8000 in Chrome, use headphones, click "Start talking"

## Demo script (the loop)
1. Pick Person1 / Acme Textiles. Say (Hinglish): "Printer LP-50 ka label blank aa raha hai."
   Agent: finds manual MAN-4. Say: "Ribbon ulta laga tha, maine seedha kar diya." -> confirm the read-back -> FIX saved.
2. Stop. Pick Person4 / Comp4 Foods. Ask the same problem in Tamil/Hinglish.
   Agent cites the new FIX note as "another client site". Interrupt it mid-answer once.
3. Say "Ticket bana do" -> read-back -> yes -> work order appears in the right panel.

## Files
- backend/tools.py  search_knowledge, create_work_order, log_fix_note (+ confirmation guard)
- backend/main.py   WebSocket bridge to Gemini Live API
- frontend/index.html  mic, playback, transcript, sources, actions, latency
- tests/test_tools.py  offline tests, including the Person1 -> Person4 loop

## Not yet verified (needs your credentials/microphone)
- Live audio round trip, interruption behaviour, accent quality (Tamil/Hindi), real latency.
- The exact LIVE_MODEL id available to your account.
