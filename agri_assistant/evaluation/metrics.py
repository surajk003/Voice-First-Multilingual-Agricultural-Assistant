"""Metric helpers: WER (jiwer), chrF (sacreBLEU), Recall@k, MRR, percentiles."""
from __future__ import annotations


def wer(refs: list[str], hyps: list[str]) -> float:
    import jiwer

    return float(jiwer.wer(refs, hyps))


def chrf(refs: list[str], hyps: list[str]) -> float:
    from sacrebleu.metrics import CHRF

    return float(CHRF().corpus_score(hyps, [refs]).score)


def recall_at_k(ranked_topics: list[list[str]], gold: list[str], k: int = 5) -> float:
    if not gold:
        return 0.0
    return sum(1 for r, g in zip(ranked_topics, gold, strict=True) if g in r[:k]) / len(gold)


def mrr(ranked_topics: list[list[str]], gold: list[str]) -> float:
    if not gold:
        return 0.0
    total = 0.0
    for r, g in zip(ranked_topics, gold, strict=True):
        if g in r:
            total += 1.0 / (r.index(g) + 1)
    return total / len(gold)


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    v = sorted(values)
    return v[min(len(v) - 1, int(p * len(v)))]
