"""Admin console backend: document approval, glossary management, expert-review loop, usage summary, RBAC."""
from __future__ import annotations

import json
import re
import statistics
from pathlib import Path
from typing import Any

from agri_assistant.channel.store import Store
from agri_assistant.knowledge.ingest import REQUIRED_META, VALID_APPROVAL, parse_front_matter
from agri_assistant.translation.glossary import DEFAULT_PATH as GLOSSARY_PATH

ROOT = Path(__file__).resolve().parents[1]
KB_DIR = ROOT / "data" / "kb"
SAMPLE_DIR = ROOT / "data" / "sample"
PROMOTED = ROOT / "eval" / "promoted.jsonl"

PERMISSIONS = {
    "admin": {"docs:read", "docs:write", "glossary:write", "review", "metrics", "users:delete"},
    "reviewer": {"docs:read", "review", "metrics"},
    "analyst": {"docs:read", "metrics"},
}


def parse_tokens(spec: str) -> dict[str, str]:
    """'admin:tok1,reviewer:tok2' -> {token: role}"""
    out = {}
    for part in spec.split(","):
        if ":" in part:
            role, tok = part.split(":", 1)
            out[tok.strip()] = role.strip()
    return out


def allowed(role: str | None, permission: str) -> bool:
    return bool(role) and permission in PERMISSIONS.get(role or "", set())


def list_documents() -> list[dict[str, Any]]:
    docs = []
    for d in (SAMPLE_DIR, KB_DIR):
        if not d.exists():
            continue
        for f in sorted(d.glob("*.md")):
            if f.name.lower() == "readme.md":
                continue
            meta, _ = parse_front_matter(f.read_text(encoding="utf-8"))
            docs.append({"file": f.name, "dir": d.name, **{k: meta.get(k, "") for k in REQUIRED_META}})
    return docs


def _find(name: str) -> Path:
    safe = Path(name).name  # no path traversal
    for d in (KB_DIR, SAMPLE_DIR):
        if (d / safe).exists():
            return d / safe
    raise FileNotFoundError(name)


def upload_document(name: str, content: str, meta: dict[str, str]) -> str:
    """Store an uploaded document as PENDING. It is not retrievable until an admin approves it."""
    KB_DIR.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", Path(name).name)
    if not safe.endswith(".md"):
        safe += ".md"
    full = {**meta, "approval_status": "pending"}
    missing = [k for k in REQUIRED_META if k not in full]
    if missing:
        raise ValueError(f"missing metadata: {missing}")
    _, body = parse_front_matter(content)
    header = "\n".join(f"{k}: {full[k]}" for k in REQUIRED_META)
    (KB_DIR / safe).write_text(f"---\n{header}\n---\n{body}", encoding="utf-8")
    return safe


def set_approval(name: str, status: str) -> None:
    if status not in VALID_APPROVAL:
        raise ValueError(status)
    path = _find(name)
    text = path.read_text(encoding="utf-8")
    new, n = re.subn(r"(?m)^approval_status:.*$", f"approval_status: {status}", text, count=1)
    if n == 0:
        raise ValueError("document has no approval_status field")
    path.write_text(new, encoding="utf-8")


def get_glossary() -> dict[str, Any]:
    return json.loads(GLOSSARY_PATH.read_text(encoding="utf-8"))  # type: ignore[no-any-return]


def add_glossary_term(term: dict[str, Any]) -> None:
    if not term.get("en") or not term.get("type"):
        raise ValueError("term needs 'type' and 'en'")
    g = get_glossary()
    g["terms"] = [t for t in g["terms"] if t["en"].lower() != term["en"].lower()] + [term]
    GLOSSARY_PATH.write_text(json.dumps(g, ensure_ascii=False, indent=1), encoding="utf-8")


def promote_to_eval(store: Store, interaction_id: int, expected_action: str, expected_answer: str = "", category: str = "promoted") -> dict[str, Any]:
    """Expert-reviewed conversation -> new eval-set item (appended to eval/promoted.jsonl)."""
    row = next((r for r in store.list_interactions(limit=10000) if r.id == interaction_id), None)
    if row is None:
        raise KeyError(interaction_id)
    item = {"id": f"promoted-{interaction_id}", "lang": row.language, "category": category, "question": row.transcript,
            "expected_action": expected_action, "expected_answer": expected_answer or row.corrected_answer or "",
            "source_id": ""}
    PROMOTED.parent.mkdir(parents=True, exist_ok=True)
    with PROMOTED.open("a", encoding="utf-8") as f:
        f.write(json.dumps(item, ensure_ascii=False) + "\n")
    store.set_review(interaction_id, row.corrected_answer, "reviewed")
    return item


def usage_summary(store: Store) -> dict[str, Any]:
    rows = store.list_interactions(limit=100000)
    n = len(rows)
    if not n:
        return {"interactions": 0}
    lat = sorted(r.latency_ms for r in rows)

    def pct(p: float) -> float:
        return lat[min(n - 1, int(p * n))]

    by_action: dict[str, int] = {}
    reasons: dict[str, int] = {}
    for r in rows:
        by_action[r.action] = by_action.get(r.action, 0) + 1
        reasons[r.reason] = reasons.get(r.reason, 0) + 1
    return {
        "interactions": n, "by_action": by_action, "by_reason": reasons,
        "fallback_rate": 1 - by_action.get("ANSWER", 0) / n,
        "latency_ms_p50": statistics.median(lat), "latency_ms_p95": pct(0.95),
        "thumbs_up": sum(1 for r in rows if r.feedback > 0), "thumbs_down": sum(1 for r in rows if r.feedback < 0),
        "cost_usd_total": sum(r.cost_usd for r in rows), "needs_review": sum(1 for r in rows if r.review_status == "needs_review"),
    }


def prometheus_text(store: Store) -> str:
    s = usage_summary(store)
    lines = [f"agri_interactions_total {s.get('interactions', 0)}"]
    for k, v in s.get("by_action", {}).items():
        lines.append(f'agri_interactions_by_action{{action="{k}"}} {v}')
    for k in ("fallback_rate", "latency_ms_p50", "latency_ms_p95", "thumbs_up", "thumbs_down", "cost_usd_total"):
        if k in s:
            lines.append(f"agri_{k} {s[k]}")
    return "\n".join(lines) + "\n"
