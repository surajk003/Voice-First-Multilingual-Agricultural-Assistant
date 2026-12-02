"""Retrieval benchmark on the real approved KB.

    python -m agri_assistant.evaluation.bench_retrieval --embedders hash,bge-m3,e5 --reranker bge-reranker --translator nllb

Per embedder: direct multilingual retrieval with {dense, bm25, hybrid} x {rerank on/off}, plus translate-first
(query -> English with the translator, retrieve over English documents) using hybrid + rerank.
Reported per split (tuning / test) and per language: Recall@5, MRR.
"""
from __future__ import annotations

import argparse
import sys
import time
from typing import Any

from agri_assistant.evaluation.common import (
    KB_CATEGORIES,
    free_gpu,
    is_hit,
    load_questions,
    make_pipeline,
    save,
)
from agri_assistant.evaluation.metrics import percentile


def _rr(evs: list, q: dict) -> float:
    from agri_assistant.evaluation.common import is_hit as h

    for i in range(1, len(evs) + 1):
        if h(evs[:i], q, i) and h(evs[i - 1 : i], q, 1):
            return 1.0 / i
    return 0.0


def run_config(p: Any, qs: list[dict], *, method: str, rerank: bool, translate_first: bool) -> dict[str, Any]:
    per: list[dict[str, Any]] = []
    lat = []
    for q in qs:
        t0 = time.perf_counter()
        u = p.understander.understand(q["question"])
        text, lang = u.normalized_query, None
        if translate_first and u.language != "en":
            text, lang = p.translator.translate(text, u.language, "en"), "en"
        evs = p.retriever.retrieve(text, 5, crop=u.entities.get("crop"), language=lang, method=method, rerank=rerank)
        lat.append((time.perf_counter() - t0) * 1000)
        per.append({"id": q["id"], "split": q["split"], "lang": q["lang"], "hit": is_hit(evs, q), "rr": _rr(evs, q)})

    def agg(rows: list[dict]) -> dict[str, Any]:
        n = len(rows)
        return {"n": n, "recall@5": sum(r["hit"] for r in rows) / n if n else None, "mrr": sum(r["rr"] for r in rows) / n if n else None}

    out: dict[str, Any] = {"latency_ms_p50": percentile(lat, 0.5), "latency_ms_p95": percentile(lat, 0.95)}
    for split in ("tuning", "test", "all"):
        rows = [r for r in per if split in ("all", r["split"])]
        out[split] = {**agg(rows), "by_lang": {lg: agg([r for r in rows if r["lang"] == lg]) for lg in ("en", "hi", "mr")}}
    out["misses_test"] = [r["id"] for r in per if r["split"] == "test" and not r["hit"]]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--embedders", default="hash,bge-m3,e5")
    ap.add_argument("--reranker", default="bge-reranker")
    ap.add_argument("--translator", default="nllb")
    a = ap.parse_args()
    qs = [q for q in load_questions() if q["category"] in KB_CATEGORIES]
    results: dict[str, Any] = {"n_questions": len(qs), "kb_note": "real approved KB (data/kb)", "configs": {}, "not_run": []}
    for emb in a.embedders.split(","):
        try:
            p = make_pipeline(embedder=emb, reranker=a.reranker, translator=a.translator, allowed_approval=("approved",))
        except Exception as e:  # noqa: BLE001
            results["not_run"].append({"embedder": emb, "reason": f"{type(e).__name__}: {str(e)[:150]}"})
            print("SKIP", emb, e, file=sys.stderr)
            continue
        results["kb_chunks"] = len(p.vstore.chunks())
        for method in ("hybrid", "dense", "bm25"):
            if emb != "hash" or method != "dense":
                pass
            for rerank in (True, False):
                key = f"{emb}|direct|{method}|rerank={rerank}"
                results["configs"][key] = run_config(p, qs, method=method, rerank=rerank, translate_first=False)
                print(key, results["configs"][key]["test"]["recall@5"], flush=True)
        key = f"{emb}|translate_first|hybrid|rerank=True"
        results["configs"][key] = run_config(p, qs, method="hybrid", rerank=True, translate_first=True)
        print(key, results["configs"][key]["test"]["recall@5"], flush=True)
        del p
        free_gpu()
    cmd = f"python -m agri_assistant.evaluation.bench_retrieval --embedders {a.embedders} --reranker {a.reranker} --translator {a.translator}"
    print("saved", save("retrieval", cmd, results))


if __name__ == "__main__":
    main()
