"""What every tool receives besides its arguments."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..config import Settings
from ..kg.store import Store
from .ticketing import TicketingClient


@dataclass
class ToolContext:
    store: Store
    settings: Settings
    ticketing: TicketingClient
    technician_id: str
    technician_name: str
    client_id: str
    client_name: str
    session_id: str = "local"
    # last fix suggested in this session, so "did it work?" can be answered without an id
    last_suggested_fix: str | None = None
    events: list[dict] = field(default_factory=list)  # extra UI events produced by a tool


class ToolError(ValueError):
    """Raised for invalid arguments; the message is returned to the model verbatim."""
