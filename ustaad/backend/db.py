"""SQLite storage + seed data for the XYZ Field Services story."""
import os
import sqlite3

DB_PATH = os.getenv("DB_PATH", os.path.join(os.path.dirname(__file__), "..", "xyz.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS manuals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    machine_type TEXT, title TEXT, content TEXT
);
CREATE TABLE IF NOT EXISTS fix_notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client TEXT, machine_type TEXT, machine_id TEXT,
    symptom TEXT, root_cause TEXT, fix TEXT,
    technician TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS work_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client TEXT, machine TEXT, issue TEXT, priority TEXT,
    technician TEXT, status TEXT DEFAULT 'open',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
"""

# Documents are in English on purpose: the agent must retrieve across languages.
MANUALS = [
    ("air_compressor", "Air Compressor AC-200 Service Manual",
     "Overheating: check cooling fins for dust, verify fan belt tension, check oil level "
     "and oil cooler. Shut down if discharge temperature exceeds 110 C. Replace air filter "
     "every 500 hours."),
    ("ups", "UPS 3kVA Troubleshooting Guide",
     "Continuous beeping indicates battery fault or overload. Check battery voltage, "
     "inspect for swelling, verify load is under 80 percent. Replace the battery bank if "
     "any cell is below 11 V."),
    ("server", "Rack Server Hardware Guide",
     "Fan failure alarm: reseat the fan module, check the airflow path, replace the module "
     "if the alarm persists. Keep inlet temperature below 27 C."),
    ("printer", "Industrial Label Printer LP-50 Guide",
     "Faded or blank labels: clean the print head with isopropyl alcohol, check ribbon "
     "alignment, verify the heat setting."),
]

# Past fixes from different technicians at different clients (the shared memory).
FIX_NOTES = [
    ("Acme Textiles", "air_compressor", "AC-LINE3", "compressor overheating and tripping",
     "cooling fins clogged with cotton lint",
     "cleaned fins with compressed air and tightened the fan belt; temperature normal",
     "Ravi"),
    ("Bharat Pharma", "ups", "UPS-LAB2", "ups beeping continuously",
     "battery bank swollen, one cell at 9 V",
     "replaced the full battery bank, not a single cell; alarm cleared", "Meena"),
    ("Delta Logistics", "server", "SRV-RACK4", "server fan alarm after restart",
     "fan module not seated after earlier maintenance",
     "reseated fan module 3; alarm cleared, no part needed", "Arjun"),
]


def conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c


def init(reset: bool = False):
    if reset and os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    with conn() as c:
        c.executescript(SCHEMA)
        if c.execute("SELECT COUNT(*) FROM manuals").fetchone()[0] == 0:
            c.executemany("INSERT INTO manuals(machine_type,title,content) VALUES (?,?,?)", MANUALS)
            c.executemany(
                "INSERT INTO fix_notes(client,machine_type,machine_id,symptom,root_cause,fix,technician) "
                "VALUES (?,?,?,?,?,?,?)", FIX_NOTES)


def state():
    """Data for the UI side panels."""
    with conn() as c:
        wos = [dict(r) for r in c.execute("SELECT * FROM work_orders ORDER BY id DESC LIMIT 10")]
        notes = [dict(r) for r in c.execute("SELECT * FROM fix_notes ORDER BY id DESC LIMIT 10")]
    return {"work_orders": wos, "fix_notes": notes}
