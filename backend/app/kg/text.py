"""Text helpers: tokenizing, normalizing, fuzzy matching, machine-type canonicalization."""
from __future__ import annotations

import re

from rapidfuzz import fuzz

STOP = {
    "the", "and", "for", "with", "this", "that", "from", "have", "has", "not", "are", "was", "were",
    "how", "what", "why", "when", "can", "does", "did", "please", "after", "again", "very", "too",
    "its", "into", "out", "off", "problem", "issue", "there", "then", "than", "but", "also", "all",
    "any", "our", "your", "you", "they", "them", "she", "his", "her", "who", "will", "would", "should",
    "could", "just", "like", "get", "got", "one", "some", "is", "it", "to", "of", "in", "on", "a", "an",
    "be", "or", "if", "at", "by", "as", "do", "my", "me", "we", "keep", "keeps", "showing", "coming",
}

# Canonical machine types and the words that point to them.
MACHINE_TYPES: dict[str, list[str]] = {
    "air_compressor": ["air compressor", "compressor", "ac-200", "ac200", "screw compressor"],
    "ups": ["ups", "uninterruptible power", "ups 3kva", "battery backup", "inverter"],
    "server": ["server", "rack server", "rack", "sr-500", "sr500"],
    "label_printer": ["label printer", "printer", "lp-50", "lp50", "barcode printer", "thermal printer"],
}
MACHINE_TYPE_LABELS = {
    "air_compressor": "Air compressor", "ups": "UPS", "server": "Rack server",
    "label_printer": "Label printer",
}


def stem(w: str) -> str:
    for suf in ("ing", "ed", "es", "s", "ly"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[: -len(suf)]
    return w


def tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return [stem(w) for w in words if len(w) > 1 and w not in STOP]


def token_set(text: str) -> set[str]:
    return set(tokens(text))


def normalize_label(text: str) -> str:
    """Canonical English label: trimmed, single spaces, lower-case, no trailing punctuation."""
    t = re.sub(r"\s+", " ", (text or "").strip().lower())
    return t.strip(" .;,:!?")


def similarity(a: str, b: str) -> float:
    """0-100 fuzzy similarity on stemmed, stop-word-free tokens."""
    ta, tb = " ".join(tokens(a)), " ".join(tokens(b))
    if not ta or not tb:
        return 0.0
    return float(fuzz.token_set_ratio(ta, tb))


def overlap(query_tokens: set[str], text: str) -> float:
    """Fraction of query tokens present in text (0..1)."""
    if not query_tokens:
        return 0.0
    return len(query_tokens & token_set(text)) / len(query_tokens)


def canonical_machine_type(text: str | None) -> str | None:
    if not text:
        return None
    t = normalize_label(text).replace("_", " ")
    if t.replace(" ", "_") in MACHINE_TYPES:
        return t.replace(" ", "_")
    best, best_len = None, 0
    for key, words in MACHINE_TYPES.items():
        for w in words:
            if re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", t) and len(w) > best_len:
                best, best_len = key, len(w)
    return best


def fts_query(text: str) -> str:
    """Safe FTS5 query: OR of quoted alphanumeric tokens with prefix match."""
    toks = list(dict.fromkeys(tokens(text)))[:16]
    return " OR ".join(f'"{t}"*' for t in toks if t.isalnum())
