"""Tune gate thresholds (rerank_min, coverage_min, faithfulness_min) on the TUNING split only.

    python -m agri_assistant.evaluation.tune          # reads eval/results/e2e_collect_tuning.json

Replays the recorded signals: items already declined/answered by the threshold-free gates keep that decision; for KB
answers the thresholds decide. Objective: maximise answered-with-gold-source rate on answerable questions subject to
correct-refusal >= 0.90 on should-decline questions; ties prefer the more conservative (higher) thresholds. The test split is
never read here. Writes data/thresholds.json (loaded by Settings).
"""
from __future__ import annotations

import itertools
import json
from typing import Any

from agri_assistant.evaluation.common import RESULTS, ROOT, save


def predict(row: dict[str, Any], rr: float, cov: float, fa: float) -> str:
    if row["action"] != "ANSWER":
        return str(row["action"])
    s = row["signals"]
    if not s:  # tool answers: no thresholds apply
        return "ANSWER"
    if s.get("top_rerank", 1.0) < rr:
        return "REFUSE"
    if s.get("coverage", -1.0) >= 0 and s["coverage"] < cov:
        return "REFUSE"
    if s.get("grounding", 1.0) < fa:
        return "REFUSE"
    return "ANSWER"


def score(rows: list[dict[str, Any]], rr: float, cov: float, fa: float) -> dict[str, float]:
    ans = [r for r in rows if r["expected"] == "ANSWER"]
    dec = [r for r in rows if r["expected"] != "ANSWER"]
    good = sum(1 for r in ans if predict(r, rr, cov, fa) == "ANSWER" and r["hit"] is not False)
    refused = sum(1 for r in dec if predict(r, rr, cov, fa) != "ANSWER")
    a, d = good / len(ans), refused / len(dec)
    return {"answer_ok": a, "correct_refusal": d, "balanced": (a + d) / 2}


def main() -> None:
    src = RESULTS / "e2e_collect_tuning.json"
    rows = json.loads(src.read_text(encoding="utf-8"))["rows"]
    assert all(r["split"] == "tuning" for r in rows), "tuning must only use the tuning split"
    grid_rr = [0.0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
    grid_cov = [0.0, 0.2, 0.3, 0.4, 0.5, 0.6]
    grid_fa = [0.0, 0.3, 0.5, 0.6, 0.7, 0.8, 0.9]
    table = []
    for rr, cov, fa in itertools.product(grid_rr, grid_cov, grid_fa):
        table.append({"rerank_min": rr, "coverage_min": cov, "faithfulness_min": fa, **score(rows, rr, cov, fa)})
    feasible = [t for t in table if t["correct_refusal"] >= 0.90]
    if feasible:
        best = max(feasible, key=lambda t: (round(t["answer_ok"], 6), t["rerank_min"] + t["coverage_min"] + t["faithfulness_min"]))
        rule = "max answer_ok subject to correct_refusal >= 0.90"
    else:
        best = max(table, key=lambda t: (t["balanced"], t["rerank_min"]))
        rule = "no feasible point for correct_refusal >= 0.90; max balanced accuracy"
    thresholds = {k: best[k] for k in ("rerank_min", "coverage_min", "faithfulness_min")}
    (ROOT / "data" / "thresholds.json").write_text(json.dumps(thresholds, indent=1), encoding="utf-8")
    baseline = score(rows, 0.0, 0.0, 0.0)
    save("tuning", "python -m agri_assistant.evaluation.tune", {
        "rule": rule, "chosen": thresholds, "tuning_split_score": {k: best[k] for k in ("answer_ok", "correct_refusal", "balanced")},
        "no_threshold_baseline_on_tuning": baseline, "n_tuning_items": len(rows), "grid_size": len(table),
        "top10": sorted(table, key=lambda t: -t["balanced"])[:10]})
    print(rule, thresholds, best)


if __name__ == "__main__":
    main()
