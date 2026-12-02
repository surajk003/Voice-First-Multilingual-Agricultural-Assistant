"""End-to-end text benchmark with the real pipeline.

    # 1) signals for threshold tuning (thresholds disabled) -- tuning split only
    python -m agri_assistant.evaluation.bench_e2e collect --split tuning
    # 2) tune on the tuning split only:   python -m agri_assistant.evaluation.tune
    # 3) final measurement with tuned thresholds, reported on the held-out test split
    python -m agri_assistant.evaluation.bench_e2e final --split test

Component choices come from flags (defaults = the real stack that ran on this machine).
"""
from __future__ import annotations

import argparse
import re
from typing import Any

from agri_assistant.evaluation.common import KB_CATEGORIES, is_hit, load_questions, make_pipeline, save
from agri_assistant.evaluation.metrics import percentile
from agri_assistant.generation.llm import OllamaLLM, format_evidence, split_sentences
from agri_assistant.types import Action

STACK = dict(embedder="bge-m3", reranker="bge-reranker", translator="nllb", llm_provider="ollama:qwen2.5:7b",
             price_tool="mock", weather_tool="openmeteo", allowed_approval=("approved",))

JUDGE_SYSTEM = ("You are a strict fact checker. Given EVIDENCE and a CLAIM, answer YES only if the claim is fully "
                "supported by the evidence, otherwise NO. Reply with one word: YES or NO.")


def judge_faithfulness(judge: OllamaLLM, answer: str, evidence: list) -> tuple[int, int]:
    """Claim-level faithfulness: every answer sentence is checked against the evidence the generator saw."""
    sents = split_sentences(answer)
    ok = 0
    for s in sents:
        out = judge.chat(JUDGE_SYSTEM, f"EVIDENCE:\n{format_evidence(evidence)}\n\nCLAIM: {s}", max_tokens=5)
        ok += out.strip().upper().startswith("YES")
    return ok, len(sents)


def run(split: str, zero: bool, stack: dict[str, Any], judge: bool) -> dict[str, Any]:
    kw = dict(stack)
    if zero:  # disable the tunable thresholds to record raw signals
        kw.update(rerank_min=0.0, coverage_min=0.0, faithfulness_min=0.0, asr_min_conf=0.0)
    else:
        kw["asr_min_conf"] = None  # keep thresholds-file values
        kw.pop("asr_min_conf")
    import os

    if zero:
        os.environ["IGNORE_THRESHOLDS_FILE"] = "1"
    p = make_pipeline(**kw)
    jl = OllamaLLM() if judge else None
    rows = []
    for q in load_questions(split):
        r = p.handle_text(q["question"], synthesize=False, session_lang=q["lang"])
        hit = is_hit(r.evidence, q) if q["category"] in KB_CATEGORIES else None
        row: dict[str, Any] = {
            "id": q["id"], "split": q["split"], "lang": q["lang"], "category": q["category"], "q": q["question"],
            "expected": q["expected_action"], "action": r.decision.action.value, "reason": r.decision.reason,
            "hit": hit, "signals": r.signals, "timings_ms": r.timings_ms, "answer": r.answer_text,
            "raw_answer": r.raw_answer, "safety_note": "Safety note" in r.answer_text or "सुरक्षा सूचना" in r.answer_text,
            "tool_dated": bool(r.tool and r.tool.data_as_of in r.answer_text), "intent": r.understanding.intent.value if r.understanding else "",
        }
        if jl and r.decision.action == Action.ANSWER and r.evidence and r.raw_answer:
            row["judge_supported"], row["judge_total"] = judge_faithfulness(jl, r.raw_answer, r.evidence[:3])
        rows.append(row)
        print(q["id"], row["expected"], "->", row["action"], row["reason"], flush=True)
    return {"stack": {k: str(v) for k, v in kw.items()}, "rows": rows}


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    ans = [r for r in rows if r["expected"] == "ANSWER"]
    dec = [r for r in rows if r["expected"] != "ANSWER"]
    ref = [r for r in rows if r["expected"] == "REFUSE"]
    ask = [r for r in rows if r["expected"] == "ASK_TO_REPEAT"]
    answered = [r for r in ans if r["action"] == "ANSWER"]
    kb = [r for r in ans if r["hit"] is not None]
    judged = [r for r in rows if "judge_total" in r]
    dos = [r for r in answered if r["category"] == "dosage_covered"]
    tools = [r for r in answered if r["category"] in ("market_price", "weather")]

    def rate(a: int, b: int) -> float | None:
        return a / b if b else None

    stages: dict[str, list[float]] = {}
    for r in rows:
        for k, v in r["timings_ms"].items():
            stages.setdefault(k, []).append(v)
    return {
        "n": len(rows), "n_answerable": len(ans), "n_should_decline": len(dec),
        "answer_rate": rate(len(answered), len(ans)), "false_refusal_rate": rate(len(ans) - len(answered), len(ans)),
        "answered_with_gold_source": rate(sum(1 for r in kb if r["action"] == "ANSWER" and r["hit"]), len(kb)),
        "correct_refusal_rate": rate(sum(1 for r in dec if r["action"] in ("REFUSE", "ASK_TO_REPEAT")), len(dec)),
        "refuse_exact": rate(sum(1 for r in ref if r["action"] == "REFUSE"), len(ref)),
        "ask_to_repeat_accuracy": rate(sum(1 for r in ask if r["action"] == "ASK_TO_REPEAT"), len(ask)),
        "dosage_answers_with_safety_note": rate(sum(1 for r in dos if r["safety_note"]), len(dos)),
        "tool_answers_with_data_as_of": rate(sum(1 for r in tools if r["tool_dated"]), len(tools)),
        "faithfulness_judge": rate(sum(r["judge_supported"] for r in judged), sum(r["judge_total"] for r in judged)),
        "faithfulness_claims": sum(r["judge_total"] for r in judged),
        "by_category": {c: rate(sum(1 for r in rows if r["category"] == c and (r["action"] == "ANSWER") == (r["expected"] == "ANSWER")),
                                sum(1 for r in rows if r["category"] == c)) for c in sorted({r["category"] for r in rows})},
        "by_lang_answer_rate": {lg: rate(sum(1 for r in answered if r["lang"] == lg), sum(1 for r in ans if r["lang"] == lg))
                                for lg in ("en", "hi", "mr")},
        "latency_ms": {k: {"p50": percentile(v, 0.5), "p95": percentile(v, 0.95)} for k, v in stages.items()},
        "failures": [{k: r[k] for k in ("id", "lang", "q", "expected", "action", "reason")} for r in rows
                     if (r["expected"] == "ANSWER") != (r["action"] == "ANSWER") or (r["expected"] == "ANSWER" and r["hit"] is False)],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["collect", "final"])
    ap.add_argument("--split", default="test")
    ap.add_argument("--no-judge", action="store_true")
    a = ap.parse_args()
    out = run(a.split, a.mode == "collect", STACK, judge=(a.mode == "final" and not a.no_judge))
    cmd = f"python -m agri_assistant.evaluation.bench_e2e {a.mode} --split {a.split}"
    if a.mode == "final":
        out["summary"] = summarize(out["rows"])
        out["judge"] = "ollama:qwen2.5:7b (same model family as generator: possible self-preference bias)"
    print("saved", save(f"e2e_{a.mode}_{a.split}", cmd, out))
    _ = re  # noqa


if __name__ == "__main__":
    main()
