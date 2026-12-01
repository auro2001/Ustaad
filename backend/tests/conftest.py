import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import Settings  # noqa: E402
from app.kg.ingest import ingest  # noqa: E402
from app.kg.store import Store  # noqa: E402
from app.tools.context import ToolContext  # noqa: E402
from app.tools.ticketing import SqliteTicketing  # noqa: E402

CLIENT_NAMES = {"client-1": "Acme Textiles", "client-2": "Bharat Pharma",
                "client-3": "Delta Logistics", "client-4": "Comp4 Foods"}
TECH_NAMES = {"tech-1": "Person 1 (Ravi)", "tech-2": "Person 2 (Meena)",
              "tech-3": "Person 3 (Arjun)", "tech-4": "Person 4 (Kavya)"}


@pytest.fixture
def settings(tmp_path) -> Settings:
    # isolate from any developer .env
    for k in list(os.environ):
        if k.startswith(("PRICE_", "DEMO_AUTH", "LIVE_", "DB_PATH")):
            os.environ.pop(k)
    return Settings(_env_file=None, DB_PATH=str(tmp_path / "test.db"), FRONTEND_DIST=str(tmp_path / "nodist"))


@pytest.fixture
def store(settings) -> Store:
    st = Store(settings.db_path)
    ingest(st, settings, use_llm=False, reset=True)
    return st


@pytest.fixture
def make_ctx(store, settings):
    def _make(tech: str = "tech-4", client: str = "client-4") -> ToolContext:
        return ToolContext(store=store, settings=settings, ticketing=SqliteTicketing(store),
                           technician_id=tech, technician_name=TECH_NAMES[tech],
                           client_id=client, client_name=CLIENT_NAMES[client])
    return _make
