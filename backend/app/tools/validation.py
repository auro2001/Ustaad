"""Argument validation helpers shared by all tools."""
from __future__ import annotations

from typing import Any

from .context import ToolError


def req_str(args: dict, key: str, max_len: int = 300, min_len: int = 2) -> str:
    v = args.get(key)
    if not isinstance(v, str) or len(v.strip()) < min_len:
        raise ToolError(f"INVALID_ARGUMENT: '{key}' is required (text, at least {min_len} characters).")
    v = v.strip()
    if len(v) > max_len:
        raise ToolError(f"INVALID_ARGUMENT: '{key}' is too long (max {max_len} characters). Shorten it.")
    return v


def opt_str(args: dict, key: str, max_len: int = 300) -> str | None:
    v = args.get(key)
    if v is None or (isinstance(v, str) and not v.strip()):
        return None
    if not isinstance(v, str):
        raise ToolError(f"INVALID_ARGUMENT: '{key}' must be text.")
    v = v.strip()
    if len(v) > max_len:
        raise ToolError(f"INVALID_ARGUMENT: '{key}' is too long (max {max_len} characters).")
    return v


def req_bool(args: dict, key: str) -> bool:
    v: Any = args.get(key)
    if not isinstance(v, bool):
        raise ToolError(f"INVALID_ARGUMENT: '{key}' must be true or false.")
    return v


def require_confirmed(args: dict, what: str) -> None:
    """The confirmation guard lives here, in code, not only in the prompt."""
    if args.get("confirmed") is not True:
        raise ToolError(f"NOT_CONFIRMED: read the {what} back to the technician, wait for a clear "
                        "yes, then call again with confirmed=true. Nothing was saved.")


def reject_unknown(args: dict, allowed: set[str]) -> None:
    extra = set(args) - allowed
    if extra:
        raise ToolError(f"INVALID_ARGUMENT: unknown argument(s) {sorted(extra)}; allowed: {sorted(allowed)}.")
