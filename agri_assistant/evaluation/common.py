"""Shared helpers for the benchmark scripts. Results are written to eval/results/<name>.json together with the exact
command that produced them; evaluation/report.py renders docs/evaluation_report.md from those files only."""
from __future__ import annotations

import json
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

from agri_assistant.config import Settings
from agri_assistant.pipeline import Pipeline
from agri_assistant.types import Evidence

ROOT = Path(__file__).resolve().parents[2]
EVAL = ROOT / "eval"
RESULTS = EVAL / "results"
KB_CATEGORIES = ("scheme", "pest_disease", "crop_advice", "dosage_covered")


def load_questions(split: str | None = None) -> list[dict[str, Any]]:
    rows = [json.loads(x) for x in (EVAL / "questions.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    return [r for r in rows if split in (None, "all", r["split"])]


def topic_of(ev: Evidence) -> str:
    m = ev.chunk.metadata
    return str(m.get("topic") or Path(m.get("file", "")).stem.rsplit("_", 1)[0])


def is_hit(evs: list[Evidence], q: dict[str, Any], k: int = 5) -> bool:
    """Gold = a top-k chunk from a gold topic that contains a gold keyword (English passage text)."""
    kws = [w.lower() for w in q["keywords"]]
    for e in evs[:k]:
        if any(topic_of(e).startswith(t) for t in q["source_topics"]) and (not kws or any(w in e.chunk.text.lower() for w in kws)):
            return True
    return False


def settings(**kw: Any) -> Settings:
    base = Settings(database_url="sqlite:///:memory:")
    return replace(base, **kw)


def make_pipeline(**kw: Any) -> Pipeline:
    return Pipeline(settings(**kw))


def save(name: str, command: str, payload: dict[str, Any]) -> Path:
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = RESULTS / f"{name}.json"
    payload = {"command": command, "generated": time.strftime("%Y-%m-%d %H:%M:%S"), **payload}
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return out


def free_gpu() -> None:
    import gc

    gc.collect()
    try:
        import torch

        torch.cuda.empty_cache()
    except Exception:  # noqa: BLE001
        pass
