# Ustaad demo script (and manual test checklist)

Before you start:

- Reset the knowledge base: `python -m app.kg.ingest --no-llm --reset` (from `backend/`), then restart the server.
- Use a headset to avoid echo. Chrome on desktop or Android over HTTPS (or `http://localhost`).
- The app's "Demo script" drawer shows these steps with copy buttons. In **MOCK mode** (`LIVE_MODE=mock`) type the English lines marked *mock* instead of speaking.

Each step is in the format the drawer parses: `## Step N: title`, then `**Setup:**`, `**Say:**` and `**Expect:**` lines.

## Step 1: Person 1 asks in Hinglish

**Setup:** Technician = Person 1 (Ravi), Client = Client 1 (Acme Textiles). Press Start.

**Say:** "Printer LP-50 ka label blank aa raha hai."

**Say:** (mock) "label printer LP-50 printing blank labels"

**Expect:** Ustaad answers in Hinglish in 3 sentences or fewer and cites the manual (MAN-lp50-1) or FIX-12. The Sources panel shows the manual card ("manual (applies to all clients)"). The graph highlights Label printer → blank or faded labels → cause → fix → manual. The latency badge shows a number.

## Step 2: Person 1 logs the fix

**Say:** "Ribbon ulta laga tha, maine seedha kar diya."

**Say:** (mock) "log fix: label printer; labels printing blank; ribbon loaded upside down; flipped the ribbon so the ink side faces the label"

**Expect:** Ustaad reads back one sentence (symptom, cause, fix) and asks "is that correct?". Say "haan" (mock: "yes"). The tool log shows `log_fix_note` with confirmed=true. The KB counter pulses "+N just learned", and new nodes animate into the graph.

## Step 3: Person 4 asks the same problem in Tamil or Tanglish, with noise

**Setup:** Press Stop. Switch to Person 4 (Kavya) and Client 4 (Comp4 Foods). Press Start. Turn on "Play factory noise".

**Say:** "LP-50 printer la label blank-a varudhu, enna pannanum?"

**Say:** (mock) "LP-50 printer labels coming out blank"

**Expect:** The answer cites the new fix id from step 2 and says "another client site". No client name appears anywhere on screen. The graph highlights symptom → cause → fix → manual. The latency badge updates.

## Step 4: Interrupt mid-answer

**Say:** While Ustaad is talking: "Ruko, UPS beep kar raha hai, kya karu?"

**Say:** (mock) Send "UPS beeping continuously battery fault" while the previous reply is still playing.

**Expect:** Playback stops immediately (an `interrupted` event in the tool log/state). The new answer cites FIX-6 (replace the full battery bank). The outdated manual advice FIX-5 is not suggested.

## Step 5: Raise a work order by voice

**Say:** "Ticket bana do, priority high."

**Say:** (mock) "create a ticket, priority high"

**Expect:** Ustaad reads back machine, issue and priority and waits. Say "haan" (mock: "yes"). A new WO-xxxx row appears in the Work orders table (labelled MOCK system).

## Step 6: Report the outcome

**Say:** "Haan, fix ho gaya."

**Say:** (mock) "it worked"

**Expect:** Ustaad asks whether the suggested fix worked (live) and calls `record_fix_outcome`. The tool log shows the confidence before and after, and the confidence bar on the source card rises.

## Step 7: Ask something the knowledge base does not know

**Say:** "Forklift ka hydraulic pump awaaz kar raha hai."

**Say:** (mock) "forklift hydraulic pump making grinding noise"

**Expect:** Ustaad says it does not know and does not guess. `flag_knowledge_gap` appears in the tool log and the question shows in the Open gaps list. "Make task" turns it into a low-priority work order for the knowledge team.
