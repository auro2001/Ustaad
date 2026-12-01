"""Self-learning: turn a confirmed fix note into graph knowledge, score fixes, supersede old ones."""
from __future__ import annotations

import re
from datetime import datetime, timezone

from ..config import Settings
from . import text as T
from .ids import client_node, machine_type_node, tech_node
from .store import Node, Store, now_iso


# ----------------------------------------------------------------------------- scoring
def compute_confidence(successes: int, failures: int, last_confirmed_at: str | None,
                       settings: Settings) -> float:
    """Laplace-smoothed success rate, optionally decayed by age of last confirmation."""
    base = (successes + 1) / (successes + failures + 2)
    hl = settings.recency_half_life_days
    if hl and last_confirmed_at:
        age = age_days(last_confirmed_at)
        base *= 0.5 + 0.5 * (0.5 ** (age / hl))
    return round(base, 4)


def age_days(iso: str | None) -> float:
    if not iso:
        return 365.0
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return 365.0
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return max(0.0, (datetime.now(timezone.utc) - dt).total_seconds() / 86400)


def stats_for(store: Store, fix_id: str) -> dict:
    return store.get_fix_stats(fix_id) or {"fix_id": fix_id, "successes": 0, "failures": 0,
                                           "times_suggested": 0, "last_confirmed_at": None,
                                           "confidence": 0.5}


def observations(stats: dict) -> int:
    return int(stats["successes"]) + int(stats["failures"])


# ----------------------------------------------------------------------------- matching
def _best_match(candidates: list[Node], text: str, threshold: float) -> tuple[Node | None, float]:
    best, best_s = None, 0.0
    for n in candidates:
        s = max(T.similarity(text, n.label), T.similarity(text, n.text) * 0.95)
        if s > best_s:
            best, best_s = n, s
    return (best, best_s) if best_s >= threshold else (None, best_s)


def _short_label(text: str, max_words: int = 14) -> str:
    words = T.normalize_label(text).split()
    return " ".join(words[:max_words])


def _symptoms_for_type(store: Store, mt: str) -> list[Node]:
    return [n for n in store.nodes_by_type("Symptom") if n.props.get("machine_type") == mt]


def fixes_for_symptom(store: Store, symptom_id: str, include_superseded: bool = True) -> list[tuple[Node, str | None]]:
    """[(fix_node, root_cause_id or None)] for fixes reachable from a symptom."""
    out: dict[str, tuple[Node, str | None]] = {}
    rcs = store.neighbors(symptom_id, "CAUSED_BY")
    for rc in rcs:
        for fid in store.neighbors(rc, "FIXED_BY"):
            n = store.get_node(fid)
            if n and (include_superseded or n.status == "active"):
                out[fid] = (n, rc)
    for fid in store.neighbors(symptom_id, "FIXED_BY"):
        if fid not in out:
            n = store.get_node(fid)
            if n and (include_superseded or n.status == "active"):
                rc_parents = [r for r in store.neighbors(fid, "FIXED_BY", "in") if r in rcs]
                out[fid] = (n, rc_parents[0] if rc_parents else None)
    return list(out.values())


# ----------------------------------------------------------------------------- learning
def learn_fix(store: Store, settings: Settings, *, machine_type: str, symptom: str, fix: str,
              root_cause: str | None, machine_id: str | None, technician_id: str, client_id: str) -> dict:
    """Steps 1-6 of the learning loop. Returns a summary used by the tool and the UI."""
    created: list[str] = []
    ts = now_iso()

    # 1. normalize
    symptom_n = T.normalize_label(symptom)
    cause_n = T.normalize_label(root_cause) if root_cause else ""
    fix_n = T.normalize_label(fix)

    # 2. match or create MachineType / Symptom / RootCause
    mt = T.canonical_machine_type(machine_type) or T.canonical_machine_type(symptom + " " + fix)
    if not mt:
        mt = re.sub(r"[^a-z0-9]+", "_", T.normalize_label(machine_type)).strip("_")[:40] or "other"
    mt_id = machine_type_node(mt)
    if not store.get_node(mt_id):
        store.upsert_node(mt_id, "MachineType", T.MACHINE_TYPE_LABELS.get(mt, machine_type.strip()),
                          machine_type.strip())
        created.append(mt_id)

    sym_candidates = _symptoms_for_type(store, mt) or store.nodes_by_type("Symptom")
    sym, _ = _best_match(sym_candidates, symptom_n, settings.symptom_match_threshold)
    if sym is None:
        sym_id = store.next_id("SYM")
        store.upsert_node(sym_id, "Symptom", _short_label(symptom_n), symptom_n, {"machine_type": mt})
        store.add_edge(mt_id, sym_id, "HAS_SYMPTOM")
        created.append(sym_id)
    else:
        sym_id = sym.id

    rc_id: str | None = None
    if cause_n:
        linked = [n for n in store.get_nodes(store.neighbors(sym_id, "CAUSED_BY")).values()]
        rc, _ = _best_match(linked, cause_n, settings.cause_match_threshold)
        if rc is None:
            rc, _ = _best_match(store.nodes_by_type("RootCause"), cause_n, settings.cause_match_threshold + 7)
        if rc is None:
            rc_id = store.next_id("RC")
            store.upsert_node(rc_id, "RootCause", _short_label(cause_n), cause_n)
            created.append(rc_id)
        else:
            rc_id = rc.id
        store.add_edge(sym_id, rc_id, "CAUSED_BY")

    # 4. deduplicate against fixes for the same symptom (and same cause when known)
    existing = fixes_for_symptom(store, sym_id)
    same_cause = [n for n, r in existing if rc_id is None or r == rc_id or r is None]
    dup, dup_score = _best_match(same_cause, fix_n, settings.fix_dedup_threshold)

    cl, tn = client_node(client_id), tech_node(technician_id)
    if dup is not None:
        fix_id = dup.id
        st = stats_for(store, fix_id)
        st["successes"] += 1
        st["last_confirmed_at"] = ts
        conf = compute_confidence(st["successes"], st["failures"], ts, settings)
        store.put_fix_stats(fix_id, st["successes"], st["failures"], st["times_suggested"], ts, conf)
        deduplicated = True
    else:
        # 3. create the Fix node and its edges
        fix_id = store.next_id("FIX")
        props = {"origin": "field", "machine_type": mt}
        if machine_id:
            props["machine_id"] = machine_id.strip()[:40]
        store.upsert_node(fix_id, "Fix", _short_label(fix_n), fix.strip(), props)
        conf = compute_confidence(1, 0, ts, settings)
        store.put_fix_stats(fix_id, 1, 0, 0, ts, conf)
        created.append(fix_id)
        if rc_id:
            store.add_edge(rc_id, fix_id, "FIXED_BY")
        store.add_edge(sym_id, fix_id, "FIXED_BY")
        chunk = best_manual_chunk(store, mt, f"{symptom_n} {cause_n} {fix_n}")
        if chunk:
            store.add_edge(fix_id, chunk, "DOCUMENTED_IN")
        deduplicated = False

    if store.get_node(tn):
        store.add_edge(fix_id, tn, "REPORTED_BY")
    if store.get_node(cl):
        store.add_edge(fix_id, cl, "SEEN_AT")
        store.add_edge(sym_id, cl, "SEEN_AT")

    # 5. supersede
    superseded = apply_superseding(store, settings, sym_id)

    return {"fix_id": fix_id, "symptom_id": sym_id, "root_cause_id": rc_id, "machine_type_id": mt_id,
            "created": created, "deduplicated": deduplicated, "dedup_similarity": round(dup_score, 1),
            "superseded": superseded, "confidence": conf}


def best_manual_chunk(store: Store, mt: str, text: str) -> str | None:
    qt = T.token_set(text)
    best, best_s = None, 0.0
    for nid, _ in store.fts_search(T.fts_query(text), 40):
        n = store.get_node(nid)
        if not n or n.type != "ManualChunk" or n.props.get("machine_type") != mt:
            continue
        s = T.overlap(qt, n.label + " " + n.text)
        if s > best_s:
            best, best_s = nid, s
    return best if best_s >= 0.3 else None


def record_outcome(store: Store, settings: Settings, fix_id: str, worked: bool) -> dict:
    n = store.get_node(fix_id)
    if not n or n.type != "Fix":
        raise LookupError(f"unknown fix_id {fix_id}")
    st = stats_for(store, fix_id)
    before = st["confidence"]
    if worked:
        st["successes"] += 1
        st["last_confirmed_at"] = now_iso()
    else:
        st["failures"] += 1
    conf = compute_confidence(st["successes"], st["failures"], st["last_confirmed_at"], settings)
    store.put_fix_stats(fix_id, st["successes"], st["failures"], st["times_suggested"],
                        st["last_confirmed_at"], conf)
    superseded: list[str] = []
    for sym in store.neighbors(fix_id, "FIXED_BY", "in"):
        if (s := store.get_node(sym)) and s.type == "Symptom":
            superseded += apply_superseding(store, settings, sym)
    return {"fix_id": fix_id, "confidence_before": before, "confidence": conf,
            "successes": st["successes"], "failures": st["failures"], "superseded": superseded}


def apply_superseding(store: Store, settings: Settings, symptom_id: str) -> list[str]:
    """Mark older fixes superseded when a newer fix for the same symptom and cause clearly wins.

    Rule A: newer fix has >= SUPERSEDE_MIN_OBSERVATIONS observations and confidence at least
            0.1 higher than an older fix for the same root cause.
    Rule B: an older manual-derived fix fails more often than it works and a field fix for the
            same root cause has higher confidence (the field contradicts the manual).
    Superseded nodes are kept for audit and linked with SUPERSEDES.
    """
    fixes = [(n, rc) for n, rc in fixes_for_symptom(store, symptom_id) if n.status == "active"]
    done: list[str] = []
    for new, rc_new in fixes:
        s_new = stats_for(store, new.id)
        for old, rc_old in fixes:
            if old.id == new.id or old.id in done or new.id in done:
                continue
            if rc_new != rc_old:  # alternative fixes for different causes never compete
                continue
            s_old = stats_for(store, old.id)
            rule_a = (observations(s_new) >= settings.supersede_min_observations
                      and s_new["confidence"] >= s_old["confidence"] + 0.1
                      and old.created_at <= new.created_at)
            rule_b = (old.props.get("origin") == "manual" and new.props.get("origin") == "field"
                      and s_old["failures"] > s_old["successes"]
                      and s_new["confidence"] > s_old["confidence"])
            if rule_a or rule_b:
                store.set_status(old.id, "superseded")
                store.add_edge(new.id, old.id, "SUPERSEDES",
                               props={"rule": "A" if rule_a else "B", "at": now_iso()})
                done.append(old.id)
    return done
