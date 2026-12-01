-- Ustaad knowledge graph + mock ticketing + metrics. SQLite.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS nodes (
    id          TEXT PRIMARY KEY,
    type        TEXT NOT NULL,        -- Machine | MachineType | Symptom | RootCause | Fix | ManualChunk | Ticket | ChatNote | Client | Technician
    label       TEXT NOT NULL,
    text        TEXT NOT NULL DEFAULT '',
    props       TEXT NOT NULL DEFAULT '{}',   -- JSON
    client      TEXT NULL,            -- owning client for client-specific nodes (tickets, chats, machines)
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    status      TEXT NOT NULL DEFAULT 'active'  -- active | superseded
);
CREATE INDEX IF NOT EXISTS idx_nodes_type_status ON nodes(type, status);

CREATE TABLE IF NOT EXISTS edges (
    src        TEXT NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    dst        TEXT NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    rel        TEXT NOT NULL,   -- HAS_SYMPTOM CAUSED_BY FIXED_BY DOCUMENTED_IN MENTIONED_IN SEEN_AT REPORTED_BY SUPERSEDES SIMILAR
    weight     REAL NOT NULL DEFAULT 1.0,
    props      TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    PRIMARY KEY (src, dst, rel)
);
CREATE INDEX IF NOT EXISTS idx_edges_dst ON edges(dst, rel);

-- Full-text index over label + text (kept in sync by store.py).
CREATE VIRTUAL TABLE IF NOT EXISTS nodes_fts USING fts5(
    id UNINDEXED, label, text, tokenize = 'porter unicode61'
);

CREATE TABLE IF NOT EXISTS fix_stats (
    fix_id            TEXT PRIMARY KEY REFERENCES nodes(id) ON DELETE CASCADE,
    successes         INTEGER NOT NULL DEFAULT 0,
    failures          INTEGER NOT NULL DEFAULT 0,
    times_suggested   INTEGER NOT NULL DEFAULT 0,
    last_confirmed_at TEXT NULL,
    confidence        REAL NOT NULL DEFAULT 0.5
);

CREATE TABLE IF NOT EXISTS gaps (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    question     TEXT NOT NULL,
    machine_type TEXT NULL,
    technician   TEXT NULL,
    client       TEXT NULL,
    created_at   TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    status       TEXT NOT NULL DEFAULT 'open'   -- open | task | closed
);

-- Client registry used by masking: every alias of every client.
CREATE TABLE IF NOT EXISTS clients (
    id      TEXT PRIMARY KEY,     -- e.g. client-1
    name    TEXT NOT NULL UNIQUE,
    aliases TEXT NOT NULL DEFAULT '[]'  -- JSON list: site names, short names, client staff names
);

-- Mock ticketing system.
CREATE TABLE IF NOT EXISTS work_orders (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    client     TEXT NOT NULL,
    machine    TEXT NOT NULL,
    issue      TEXT NOT NULL,
    priority   TEXT NOT NULL,
    technician TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'open',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);

-- Metrics (no audio, no transcripts).
CREATE TABLE IF NOT EXISTS turns (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id             TEXT NOT NULL,
    turn_id                INTEGER NOT NULL,
    input_kind             TEXT NULL,      -- audio | text
    language               TEXT NULL,
    first_audio_latency_ms REAL NULL,
    created_at             TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS tool_calls (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    name       TEXT NOT NULL,
    ok         INTEGER NOT NULL,
    latency_ms REAL NOT NULL,
    resolved   INTEGER NOT NULL DEFAULT 0,   -- search that returned grounded results
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
CREATE TABLE IF NOT EXISTS usage (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      TEXT NOT NULL,
    turn_id         INTEGER NOT NULL,
    prompt_tokens   INTEGER NOT NULL DEFAULT 0,
    response_tokens INTEGER NOT NULL DEFAULT 0,
    thoughts_tokens INTEGER NOT NULL DEFAULT 0,
    total_tokens    INTEGER NOT NULL DEFAULT 0,
    cost_usd        REAL NOT NULL DEFAULT 0,
    raw             TEXT NOT NULL DEFAULT '{}',
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
