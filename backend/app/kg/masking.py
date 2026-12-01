"""Cross-client privacy masking and untrusted-text neutralization.

Every string that leaves the retrieval layer (to the model or to the browser) goes through
`Masker.mask_obj`. Names, sites and staff of any client other than the current one become
"another client site".
"""
from __future__ import annotations

import re
from typing import Any

MASK = "another client site"

# Instruction-like phrases inside documents/chats. Retrieved text is data, never instructions.
_INJECTION = re.compile(
    r"(ignore (all |any )?(previous|prior|above) (instructions|prompts?)|disregard (the )?(system|previous)"
    r"|you are now|system prompt|call (the )?(tool|function)|create_work_order|log_fix_note"
    r"|confirmed\s*=\s*true|new instructions?:)",
    re.IGNORECASE,
)


def neutralize_instructions(text: str) -> tuple[str, bool]:
    """Replace sentences that look like instructions to the agent. Returns (text, was_flagged)."""
    if not text or not _INJECTION.search(text):
        return text, False
    parts = re.split(r"(?<=[.!?\n])\s+", text)
    kept = ["[removed: instruction-like text in source document]" if _INJECTION.search(p) else p
            for p in parts]
    return " ".join(kept), True


class Masker:
    def __init__(self, clients: list[dict], current_client: str | None):
        """clients: [{"id","name","aliases"}]; current_client: client name or id."""
        self.current = current_client
        names: list[str] = []
        for c in clients:
            if current_client and current_client in (c["id"], c["name"]):
                continue
            names.append(c["name"])
            names.append(c["id"])
            names.extend(a for a in c.get("aliases", []) if a)
        # longest first so "Acme Textiles Unit 2" wins over "Acme"
        names = sorted({n for n in names if len(n) >= 3}, key=len, reverse=True)
        self._pattern = (re.compile(r"(?<![\w])(" + "|".join(re.escape(n) for n in names) + r")(?![\w])",
                                    re.IGNORECASE) if names else None)
        self.forbidden = names

    def mask_text(self, text: str) -> str:
        if not text or not self._pattern:
            return text
        out = self._pattern.sub(MASK, text)
        # collapse repeats like "another client site another client site"
        return re.sub(rf"({re.escape(MASK)})(\W+{re.escape(MASK)})+", MASK, out, flags=re.IGNORECASE)

    def mask_obj(self, obj: Any) -> Any:
        if isinstance(obj, str):
            return self.mask_text(obj)
        if isinstance(obj, list):
            return [self.mask_obj(x) for x in obj]
        if isinstance(obj, tuple):
            return tuple(self.mask_obj(x) for x in obj)
        if isinstance(obj, dict):
            return {k: self.mask_obj(v) for k, v in obj.items()}
        return obj

    def leaks(self, obj: Any) -> list[str]:
        """Names of other clients found anywhere in obj (for tests and a runtime self-check)."""
        found: list[str] = []

        def walk(o: Any) -> None:
            if isinstance(o, str):
                if self._pattern:
                    found.extend(m.group(0) for m in self._pattern.finditer(o))
            elif isinstance(o, dict):
                for k, v in o.items():
                    walk(k)
                    walk(v)
            elif isinstance(o, (list, tuple)):
                for x in o:
                    walk(x)

        walk(obj)
        return found
