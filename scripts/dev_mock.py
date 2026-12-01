"""Run the backend from any working directory in MOCK mode (used by the IDE preview)."""
import os
import sys
from pathlib import Path

backend = Path(__file__).resolve().parents[1] / "backend"
os.chdir(backend)
sys.path.insert(0, str(backend))
os.environ.setdefault("LIVE_MODE", "mock")

import uvicorn  # noqa: E402

uvicorn.run("app.main:create_app", factory=True, host="127.0.0.1", port=int(os.getenv("PORT", "8000")))
