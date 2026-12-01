"""Mock ticketing system behind a protocol so ServiceNow / Jira / a CMMS can replace it."""
from __future__ import annotations

from typing import Protocol

from ..kg.store import Store


class TicketingClient(Protocol):
    name: str

    def create(self, *, client: str, machine: str, issue: str, priority: str, technician: str) -> dict: ...

    def list(self, client: str | None = None, limit: int = 50) -> list[dict]: ...


class SqliteTicketing:
    """MOCK: stores work orders in the local SQLite table `work_orders`."""

    name = "mock-sqlite"

    def __init__(self, store: Store):
        self.store = store

    @staticmethod
    def format_id(row_id: int) -> str:
        return f"WO-{1000 + row_id}"

    def create(self, *, client: str, machine: str, issue: str, priority: str, technician: str) -> dict:
        with self.store.conn() as c:
            cur = c.execute(
                "INSERT INTO work_orders(client,machine,issue,priority,technician) VALUES (?,?,?,?,?)",
                (client, machine, issue, priority, technician))
            row = c.execute("SELECT * FROM work_orders WHERE id=?", (cur.lastrowid,)).fetchone()
        d = dict(row)
        d["work_order_id"] = self.format_id(d["id"])
        return d

    def list(self, client: str | None = None, limit: int = 50) -> list[dict]:
        q, p = "SELECT * FROM work_orders", []
        if client:
            q += " WHERE client=?"
            p.append(client)
        with self.store.conn() as c:
            rows = [dict(r) for r in c.execute(q + " ORDER BY id DESC LIMIT ?", (*p, limit))]
        for r in rows:
            r["work_order_id"] = self.format_id(r["id"])
        return rows

    def count(self) -> int:
        with self.store.conn() as c:
            return c.execute("SELECT COUNT(*) FROM work_orders").fetchone()[0]
