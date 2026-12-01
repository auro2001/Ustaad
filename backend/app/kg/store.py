"""SQLite access for the knowledge graph. Parameterized SQL only."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")[:-4] + "Z"


@dataclass
class Node:
    id: str
    type: str
    label: str
    text: str
    props: dict
    client: str | None
    created_at: str
    updated_at: str
    status: str

    @classmethod
    def from_row(cls, r: sqlite3.Row) -> "Node":
        return cls(r["id"], r["type"], r["label"], r["text"], json.loads(r["props"] or "{}"),
                   r["client"], r["created_at"], r["updated_at"], r["status"])

    def as_dict(self) -> dict:
        return {"id": self.id, "type": self.type, "label": self.label, "text": self.text,
                "props": self.props, "client": self.client, "status": self.status,
                "created_at": self.created_at, "updated_at": self.updated_at}


@dataclass
class Edge:
    src: str
    dst: str
    rel: str
    weight: float = 1.0


class Store:
    """Thin wrapper around one SQLite file. One short-lived connection per operation."""

    def __init__(self, path: str):
        self.path = path
        self._lock = threading.RLock()  # serialize writes from tool threads
        self._local = threading.local()  # one cached connection per thread
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)

    def _connection(self) -> sqlite3.Connection:
        c = getattr(self._local, "conn", None)
        if c is None:
            c = sqlite3.connect(self.path, timeout=10, check_same_thread=False)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA foreign_keys = ON")
            c.execute("PRAGMA synchronous = NORMAL")  # safe with WAL, much faster on Windows
            self._local.conn = c
        return c

    def close(self) -> None:
        c = getattr(self._local, "conn", None)
        if c is not None:
            c.close()
            self._local.conn = None

    @contextmanager
    def conn(self) -> Iterator[sqlite3.Connection]:
        """Yields the thread's connection; commits on success, rolls back on error."""
        with self._lock:
            c = self._connection()
            try:
                yield c
                c.commit()
            except BaseException:
                c.rollback()
                raise

    # ------------------------------------------------------------------ schema
    def init(self, reset: bool = False) -> None:
        if reset and self.path != ":memory:":
            self.close()
            for suffix in ("", "-wal", "-shm"):
                if os.path.exists(self.path + suffix):
                    os.remove(self.path + suffix)
        with self.conn() as c:
            c.execute("PRAGMA journal_mode = WAL")
            c.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

    def is_empty(self) -> bool:
        with self.conn() as c:
            return c.execute("SELECT COUNT(*) FROM nodes").fetchone()[0] == 0

    # ------------------------------------------------------------------ nodes
    def upsert_node(self, id: str, type: str, label: str, text: str = "", props: dict | None = None,
                    client: str | None = None, status: str = "active") -> None:
        ts = now_iso()
        props_json = json.dumps(props or {}, ensure_ascii=False)
        with self.conn() as c:
            c.execute(
                """INSERT INTO nodes(id,type,label,text,props,client,created_at,updated_at,status)
                   VALUES (?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(id) DO UPDATE SET type=excluded.type, label=excluded.label,
                     text=excluded.text, props=excluded.props, client=excluded.client,
                     updated_at=excluded.updated_at, status=excluded.status""",
                (id, type, label, text, props_json, client, ts, ts, status))
            c.execute("DELETE FROM nodes_fts WHERE id = ?", (id,))
            c.execute("INSERT INTO nodes_fts(id,label,text) VALUES (?,?,?)", (id, label, text))

    def set_status(self, node_id: str, status: str) -> None:
        with self.conn() as c:
            c.execute("UPDATE nodes SET status=?, updated_at=? WHERE id=?", (status, now_iso(), node_id))

    def get_node(self, node_id: str) -> Node | None:
        with self.conn() as c:
            r = c.execute("SELECT * FROM nodes WHERE id=?", (node_id,)).fetchone()
        return Node.from_row(r) if r else None

    def get_nodes(self, ids: Iterable[str]) -> dict[str, Node]:
        ids = list(dict.fromkeys(ids))
        if not ids:
            return {}
        out: dict[str, Node] = {}
        with self.conn() as c:
            for i in range(0, len(ids), 500):
                chunk = ids[i:i + 500]
                q = f"SELECT * FROM nodes WHERE id IN ({','.join('?' * len(chunk))})"
                for r in c.execute(q, chunk):
                    out[r["id"]] = Node.from_row(r)
        return out

    def nodes_by_type(self, type: str, status: str | None = "active") -> list[Node]:
        with self.conn() as c:
            if status:
                rows = c.execute("SELECT * FROM nodes WHERE type=? AND status=?", (type, status))
            else:
                rows = c.execute("SELECT * FROM nodes WHERE type=?", (type,))
            return [Node.from_row(r) for r in rows]

    def next_id(self, prefix: str) -> str:
        """Next readable id like FIX-12 (numeric suffix)."""
        with self.conn() as c:
            rows = c.execute("SELECT id FROM nodes WHERE id LIKE ?", (prefix + "-%",)).fetchall()
        nums = [int(r["id"].rsplit("-", 1)[1]) for r in rows if r["id"].rsplit("-", 1)[1].isdigit()]
        return f"{prefix}-{(max(nums) + 1) if nums else 1}"

    def fts_search(self, fts_query: str, limit: int = 40) -> list[tuple[str, float]]:
        """Returns [(node_id, bm25)] - lower bm25 is better."""
        if not fts_query:
            return []
        with self.conn() as c:
            try:
                rows = c.execute(
                    "SELECT id, bm25(nodes_fts) AS score FROM nodes_fts WHERE nodes_fts MATCH ? "
                    "ORDER BY score LIMIT ?", (fts_query, limit)).fetchall()
            except sqlite3.OperationalError:
                return []
        return [(r["id"], r["score"]) for r in rows]

    # ------------------------------------------------------------------ edges
    def add_edge(self, src: str, dst: str, rel: str, weight: float = 1.0, props: dict | None = None) -> None:
        with self.conn() as c:
            c.execute(
                "INSERT INTO edges(src,dst,rel,weight,props) VALUES (?,?,?,?,?) "
                "ON CONFLICT(src,dst,rel) DO UPDATE SET weight=excluded.weight",
                (src, dst, rel, weight, json.dumps(props or {})))

    def edges_of(self, node_ids: Iterable[str], rels: Iterable[str] | None = None) -> list[Edge]:
        ids = list(dict.fromkeys(node_ids))
        if not ids:
            return []
        rels = list(rels) if rels else None
        out: list[Edge] = []
        with self.conn() as c:
            for i in range(0, len(ids), 400):
                chunk = ids[i:i + 400]
                ph = ",".join("?" * len(chunk))
                q = f"SELECT src,dst,rel,weight FROM edges WHERE (src IN ({ph}) OR dst IN ({ph}))"
                params: list[Any] = chunk + chunk
                if rels:
                    q += f" AND rel IN ({','.join('?' * len(rels))})"
                    params += rels
                out += [Edge(r["src"], r["dst"], r["rel"], r["weight"]) for r in c.execute(q, params)]
        # de-dup (an edge between two chunk members appears once per query anyway)
        seen, uniq = set(), []
        for e in out:
            k = (e.src, e.dst, e.rel)
            if k not in seen:
                seen.add(k)
                uniq.append(e)
        return uniq

    def neighbors(self, node_id: str, rel: str, direction: str = "out") -> list[str]:
        with self.conn() as c:
            if direction == "out":
                rows = c.execute("SELECT dst AS n FROM edges WHERE src=? AND rel=?", (node_id, rel))
            else:
                rows = c.execute("SELECT src AS n FROM edges WHERE dst=? AND rel=?", (node_id, rel))
            return [r["n"] for r in rows]

    # ------------------------------------------------------------------ fix stats
    def get_fix_stats(self, fix_id: str) -> dict | None:
        with self.conn() as c:
            r = c.execute("SELECT * FROM fix_stats WHERE fix_id=?", (fix_id,)).fetchone()
        return dict(r) if r else None

    def put_fix_stats(self, fix_id: str, successes: int, failures: int, times_suggested: int,
                      last_confirmed_at: str | None, confidence: float) -> None:
        with self.conn() as c:
            c.execute(
                """INSERT INTO fix_stats(fix_id,successes,failures,times_suggested,last_confirmed_at,confidence)
                   VALUES (?,?,?,?,?,?) ON CONFLICT(fix_id) DO UPDATE SET successes=excluded.successes,
                   failures=excluded.failures, times_suggested=excluded.times_suggested,
                   last_confirmed_at=excluded.last_confirmed_at, confidence=excluded.confidence""",
                (fix_id, successes, failures, times_suggested, last_confirmed_at, confidence))

    def bump_suggested(self, fix_id: str) -> None:
        with self.conn() as c:
            c.execute("UPDATE fix_stats SET times_suggested = times_suggested + 1 WHERE fix_id=?", (fix_id,))

    # ------------------------------------------------------------------ clients
    def put_client(self, id: str, name: str, aliases: list[str]) -> None:
        with self.conn() as c:
            c.execute("INSERT INTO clients(id,name,aliases) VALUES (?,?,?) ON CONFLICT(id) DO UPDATE "
                      "SET name=excluded.name, aliases=excluded.aliases",
                      (id, name, json.dumps(aliases, ensure_ascii=False)))

    def clients(self) -> list[dict]:
        with self.conn() as c:
            return [{"id": r["id"], "name": r["name"], "aliases": json.loads(r["aliases"])}
                    for r in c.execute("SELECT * FROM clients ORDER BY id")]

    # ------------------------------------------------------------------ gaps
    def add_gap(self, question: str, machine_type: str | None, technician: str, client: str) -> int:
        with self.conn() as c:
            cur = c.execute("INSERT INTO gaps(question,machine_type,technician,client) VALUES (?,?,?,?)",
                            (question, machine_type, technician, client))
            return int(cur.lastrowid)

    def list_gaps(self, client: str | None = None, status: str | None = "open") -> list[dict]:
        q, p = "SELECT * FROM gaps WHERE 1=1", []
        if client:
            q += " AND client=?"
            p.append(client)
        if status:
            q += " AND status=?"
            p.append(status)
        with self.conn() as c:
            return [dict(r) for r in c.execute(q + " ORDER BY id DESC LIMIT 100", p)]

    def set_gap_status(self, gap_id: int, status: str) -> dict | None:
        with self.conn() as c:
            c.execute("UPDATE gaps SET status=? WHERE id=?", (status, gap_id))
            r = c.execute("SELECT * FROM gaps WHERE id=?", (gap_id,)).fetchone()
        return dict(r) if r else None

    # ------------------------------------------------------------------ stats
    def kb_stats(self) -> dict:
        with self.conn() as c:
            nodes = c.execute("SELECT COUNT(*) FROM nodes WHERE status='active' AND type NOT IN ('Client')").fetchone()[0]
            fixes = c.execute("SELECT COUNT(*) FROM nodes WHERE type='Fix' AND status='active'").fetchone()[0]
            edges = c.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
            gaps = c.execute("SELECT COUNT(*) FROM gaps WHERE status='open'").fetchone()[0]
            superseded = c.execute("SELECT COUNT(*) FROM nodes WHERE status='superseded'").fetchone()[0]
        return {"nodes": nodes, "fixes": fixes, "edges": edges, "gaps": gaps, "superseded": superseded}
