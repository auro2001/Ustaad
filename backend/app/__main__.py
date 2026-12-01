"""Convenience launcher:  python -m app [--mock] [--port 8000] [--reload]

Equivalent to `uvicorn app.main:create_app --factory`. `--mock` sets LIVE_MODE=mock
(offline rule-based stand-in for Gemini, labelled MOCK in the UI).
"""
import argparse
import os

import uvicorn


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true", help="use the offline MOCK live session")
    ap.add_argument("--host", default=os.getenv("HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.getenv("PORT", "8000")))
    ap.add_argument("--reload", action="store_true")
    a = ap.parse_args()
    if a.mock:
        os.environ["LIVE_MODE"] = "mock"
    uvicorn.run("app.main:create_app", factory=True, host=a.host, port=a.port, reload=a.reload,
                ws_max_size=1_048_576, proxy_headers=True, forwarded_allow_ips="*")


if __name__ == "__main__":
    main()
