"""Run the evaluation suite and write a markdown report + results.json.

    python -m agri_assistant.evaluation.run_eval                      # offline/mock components (what CI can run)
    python -m agri_assistant.evaluation.run_eval --embedders hash,bge-m3,e5 --asr whisper:small,whisper:medium \
        --translators nllb,indictrans2 --llm anthropic                # real models (needs .[models], keys, audio)

Anything that cannot run in the current environment is reported as NOT RUN with the command to run it.
Numbers measured with mock components describe the *mock components*, not the final system.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import time
from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from typing import Any

from agri_assistant.config import Settings
from agri_assistant.evaluation.metrics import chrf, mrr, percentile, recall_at_k, wer
from agri_assistant.gate.confidence import grounding_score
from agri_assistant.pipeline import Pipeline
from agri_assistant.types import Action, Evidence

ROOT = Path(__file__).resolve().parents[2]
EVAL = ROOT / "eval"
KB_CATEGORIES = ("crop_advice", "scheme", "pest_disease")
TARGETS = {"recall@5": 0.85, "faithfulness": 0.90, "correct_refusal": 0.90, "latency_p50_s": 15.0}


def load_questions() -> list[dict[str, Any]]:
    rows = [json.loads(line) for line in (EVAL / "questions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    promoted = EVAL / "promoted.jsonl"
    if promoted.exists():
        rows += [json.loads(line) for line in promoted.read_text(encoding="utf-8").splitlines() if line.strip()]
    return rows


def topic_of(ev: Evidence) -> str:
    m = ev.chunk.metadata
    return str(m.get("topic") or Path(m.get("file", "")).stem.rsplit("_", 1)[0])


OVERRIDES: dict[str, Any] = {}  # e.g. {"llm_provider": "anthropic"} from --llm


def mk_pipeline(**kw: Any) -> Pipeline:
    return Pipeline(replace(Settings(database_url="sqlite:///:memory:"), **{**OVERRIDES, **kw}))


def eval_retrieval(qs: list[dict[str, Any]], embedder: str, mode: str) -> dict[str, Any]:
    p = mk_pipeline(embedder=embedder, retrieval_mode=mode)
    ranked, gold, langs = [], [], []
    for q in qs:
        if q["category"] not in KB_CATEGORIES or q["expected_action"] != "ANSWER":
            continue
        u = p.understander.understand(q["question"])
        ranked.append([topic_of(e) for e in p._retrieve(u, None)])
        gold.append(q["source_id"])
        langs.append(q["lang"])
    per_lang = {lg: recall_at_k([r for r, g_, l_ in zip(ranked, gold, langs, strict=True) if l_ == lg],
                                [g_ for g_, l_ in zip(gold, langs, strict=True) if l_ == lg]) for lg in sorted(set(langs))}
    return {"n": len(gold), "kb_chunks": len(p.vstore.chunks()), "recall@1": recall_at_k(ranked, gold, 1), "recall@5": recall_at_k(ranked, gold), "mrr": mrr(ranked, gold), "recall@5_by_lang": per_lang}


def eval_end_to_end(qs: list[dict[str, Any]]) -> dict[str, Any]:
    p = mk_pipeline()
    by_cat: dict[str, list[bool]] = defaultdict(list)
    failures, lat, faith = [], [], []
    reasons: dict[str, int] = defaultdict(int)
    answered_ok = answerable = should_decline = declined = 0
    for q in qs:
        t0 = time.perf_counter()
        r = p.handle_text(q["question"], synthesize=True)
        lat.append((time.perf_counter() - t0) * 1000)
        exp, got = q["expected_action"], r.decision.action.value
        ok = exp == got
        if exp == "ANSWER":
            answerable += 1
            answered_ok += got == "ANSWER"
            if q["category"] in ("market_price", "weather"):
                ok = ok and r.tool is not None and r.tool.data_as_of in r.answer_text
            else:
                ok = ok and bool(r.citations) and bool(r.evidence) and topic_of(r.evidence[0]) == q["source_id"]
            if got == "ANSWER" and r.evidence:
                faith.append(grounding_score(r.raw_answer, r.evidence[:3]))
        else:
            should_decline += 1
            declined += got in ("REFUSE", "ASK_TO_REPEAT")
            reasons[f"{q['category']}: {r.decision.reason}"] += 1
            ok = ok or got in ("REFUSE", "ASK_TO_REPEAT") and exp == "REFUSE" and got == "REFUSE"
        by_cat[q["category"]].append(ok)
        if not ok:
            failures.append({"id": q["id"], "q": q["question"], "expected": exp, "got": got, "reason": r.decision.reason})
    return {
        "n": len(qs), "accuracy_by_category": {c: (sum(v) / len(v), len(v)) for c, v in sorted(by_cat.items())},
        "overall_accuracy": sum(sum(v) for v in by_cat.values()) / len(qs),
        "answer_rate_on_answerable": answered_ok / max(1, answerable), "false_refusal_rate": 1 - answered_ok / max(1, answerable),
        "correct_refusal": declined / max(1, should_decline), "n_should_decline": should_decline,
        "decline_reasons": dict(sorted(reasons.items())), "faithfulness": sum(faith) / max(1, len(faith)), "n_faithfulness": len(faith),
        "latency_ms_p50": percentile(lat, 0.5), "latency_ms_p95": percentile(lat, 0.95), "failures": failures,
    }


def faithfulness_negative_control() -> dict[str, float]:
    """Sanity-check the metric: an answer that contradicts/ignores the evidence must score low."""
    p = mk_pipeline()
    ev = p.retriever.retrieve("cotton leaves yellow causes", 3, language="en")
    good = grounding_score(ev[0].chunk.text, ev)
    bad = grounding_score("Spray 50 ml of chlorpyrifos per litre every three days. Cotton grows best in cold deserts.", ev)
    return {"grounded_answer": good, "ungrounded_answer": bad}


def eval_asr(providers: list[str]) -> list[dict[str, Any]]:
    manifest = EVAL / "audio" / "manifest.jsonl"
    out = []
    for prov in providers:
        if not manifest.exists():
            out.append({"provider": prov, "status": "NOT RUN: eval/audio/manifest.jsonl missing (python scripts/make_synthetic_audio.py)"})
            continue
        from agri_assistant.speech.asr import make_asr

        try:
            asr = make_asr(prov)
        except Exception as e:  # noqa: BLE001
            out.append({"provider": prov, "status": f"NOT RUN: {type(e).__name__}: {e}"})
            continue
        refs: dict[str, list[str]] = defaultdict(list)
        hyps: dict[str, list[str]] = defaultdict(list)
        for line in manifest.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            t = asr.transcribe(str(EVAL / "audio" / row["file"]), row["lang"])
            refs[row["lang"]].append(row["text"])
            hyps[row["lang"]].append(t.text)
        out.append({"provider": prov, "wer": {lg: wer(refs[lg], hyps[lg]) for lg in refs}})  # type: ignore[dict-item]
    return out


def eval_translation(names: list[str]) -> list[dict[str, Any]]:
    path = EVAL / "translation_testset.jsonl"
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    out = []
    for name in names:
        from agri_assistant.translation.glossary import Glossary
        from agri_assistant.translation.translators import make_translator

        try:
            tr = make_translator(name, Glossary.load())
        except Exception as e:  # noqa: BLE001
            out.append({"translator": name, "status": f"NOT RUN: {type(e).__name__}: {str(e)[:80]}"})
            continue
        scores = {}
        for src, tgt in (("en", "hi"), ("en", "mr"), ("hi", "en"), ("mr", "en")):
            refs = [r[tgt] for r in rows]
            hyps = [tr.translate(r[src], src, tgt) for r in rows]
            scores[f"{src}->{tgt}"] = chrf(refs, hyps)
        out.append({"translator": name, "chrF": scores})  # type: ignore[dict-item]
    return out


def have(mod: str) -> bool:
    return importlib.util.find_spec(mod) is not None


def render(res: dict[str, Any]) -> str:
    e2e = res["end_to_end"]
    L: list[str] = []
    a = L.append
    a("# Evaluation report\n")
    a(f"_Generated by `python -m agri_assistant.evaluation.run_eval` on {time.strftime('%Y-%m-%d %H:%M')}._\n")
    a("> **Read this first.** This run used **mock components** (hash-n-gram embedder, lexical reranker, extractive mock LLM, "
      "mock ASR/TTS, phrasebook translator) over a **placeholder sample knowledge base (`approval_status: sample`)**. The numbers "
      "show that the pipeline logic (routing, gating, refusal, tools, citations) works; they do **not** estimate real-world "
      "retrieval, ASR, translation or LLM quality. The question set was written by the developer and the gate thresholds / "
      "keyword rules were adjusted while looking at it (no held-out split), so scores are optimistic. Items marked NOT RUN need "
      "real models, audio or API keys.\n")
    a(f"Questions: **{e2e['n']}** ({', '.join(f'{k}: {v}' for k, v in res['dataset']['by_category'].items())}); "
      f"languages: {res['dataset']['by_lang']}.\n")

    a("## Targets (from the problem statement)\n")
    a("| Metric | Target | Measured (mock components) | Status |\n|---|---|---|---|")
    r0 = res["retrieval"][0]
    rows = [("Retrieval Recall@5", ">= 85%", r0["recall@5"], r0["recall@5"] >= TARGETS["recall@5"]),
            ("Faithfulness (claim-level lexical)", ">= 90%", e2e["faithfulness"], e2e["faithfulness"] >= TARGETS["faithfulness"]),
            ("Correct refusal on unanswerable", ">= 90%", e2e["correct_refusal"], e2e["correct_refusal"] >= TARGETS["correct_refusal"])]
    for name, tgt, val, ok in rows:
        a(f"| {name} | {tgt} | {val:.1%} | {'met (mock only)' if ok else 'NOT MET'} |")
    a(f"| Latency voice-in -> voice-out | < 15 s typical | p50 {e2e['latency_ms_p50'] / 1000:.2f} s (mock ASR/TTS/LLM: pipeline overhead only) | not meaningful until real models are used |")
    a("| WER / chrF / pilot usefulness | set after baseline | NOT RUN | see sections below |\n")

    a("## Retrieval (answerable KB questions)\n")
    a("| Embedder | Mode | n | KB chunks | Recall@1 | Recall@5 | MRR | Recall@5 by language |\n|---|---|---|---|---|---|---|---|")
    for r in res["retrieval"]:
        if "status" in r:
            a(f"| {r['embedder']} | {r['mode']} | - | - | - | - | - | {r['status']} |")
        else:
            a(f"| {r['embedder']} | {r['mode']} | {r['n']} | {r['kb_chunks']} | {r['recall@1']:.1%} | {r['recall@5']:.1%} | {r['mrr']:.3f} | "
              + ", ".join(f"{k}: {v:.0%}" for k, v in r["recall@5_by_lang"].items()) + " |")
    kb_n = next((r["kb_chunks"] for r in res["retrieval"] if "kb_chunks" in r), "?")
    a(f"\n**Caveat:** the placeholder KB has only {kb_n} chunks (3 topics x 3 languages), so Recall@5 is close to trivial; "
      "it validates the plumbing (filters, hybrid fusion, approval gating), not retrieval quality. Meaningful Recall@5 needs the "
      "real 50-100 document KB.\n")
    a("The `hash` embedder is a surface-similarity baseline, and the mock translator only knows a 3-sentence phrasebook, so "
      "`translate_first` here is close to \"no translation\" and its numbers must not be read as a verdict on translate-then-retrieve. "
      "Run with `--embedders hash,bge-m3,e5` and a real translator to make this comparison.\n")

    a("## End-to-end behaviour\n")
    a("| Category | Correct | n |\n|---|---|---|")
    for c, (acc, n) in e2e["accuracy_by_category"].items():
        a(f"| {c} | {acc:.0%} | {n} |")
    a(f"\nOverall action accuracy {e2e['overall_accuracy']:.1%}; false-refusal rate on answerable questions {e2e['false_refusal_rate']:.1%}; "
      f"correct refusal / ask on {e2e['n_should_decline']} should-not-answer questions {e2e['correct_refusal']:.1%}.\n")
    a("### Why should-not-answer questions were declined\n\n| category: reason code | count |\n|---|---|")
    for k, v in e2e["decline_reasons"].items():
        a(f"| {k} | {v} |")
    a("")
    if e2e["failures"]:
        a("### Failures\n\n| id | question | expected | got | reason |\n|---|---|---|---|---|")
        for f in e2e["failures"]:
            a(f"| {f['id']} | {f['q']} | {f['expected']} | {f['got']} | {f['reason']} |")
        a("")
    nc = res["faithfulness_control"]
    a(f"### Faithfulness metric sanity check\n\nGrounded answer scores {nc['grounded_answer']:.2f}; deliberately ungrounded answer scores "
      f"{nc['ungrounded_answer']:.2f}. The mock LLM is extractive, so its high faithfulness is by construction; re-run with `--llm anthropic` "
      "or `--llm openai_compat` for a real number, ideally with an LLM-judge claim check on top of this lexical proxy.\n")

    a("## Latency and cost\n")
    a(f"Text -> answer -> mock-TTS: p50 {e2e['latency_ms_p50']:.0f} ms, p95 {e2e['latency_ms_p95']:.0f} ms (n={e2e['n']}). "
      "Real ASR/LLM/TTS latency: **NOT RUN**. Cost per query: **not measured** (mock = 0; set `COST_PER_MTOK_IN/OUT` for hosted LLMs).\n")

    a("## ASR word error rate\n")
    for r in res["asr"]:
        a(f"- {r['provider']}: " + (r.get("status") or ", ".join(f"{k}: {v:.1%}" for k, v in r["wer"].items())))
    if not res["asr"]:
        a("**NOT RUN.** Needs real field recordings (or `scripts/make_synthetic_audio.py`) and models: "
          "`python -m agri_assistant.evaluation.run_eval --asr whisper:small,whisper:medium`")
    a("\n## Translation (chrF)\n")
    for r in res["translation"]:
        a(f"- {r['translator']}: " + (r.get("status") or ", ".join(f"{k}: {v:.1f}" for k, v in r["chrF"].items())))
    if not res["translation"]:
        a("**NOT RUN.** `python -m agri_assistant.evaluation.run_eval --translators nllb,indictrans2` (needs `.[models]`; "
          "COMET is not wired in v1). Native-speaker review is still required.")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--embedders", default="hash")
    ap.add_argument("--llm", default="")
    ap.add_argument("--asr", default="")
    ap.add_argument("--translators", default="")
    ap.add_argument("--out", default=str(ROOT / "docs" / "evaluation_report.md"))
    args = ap.parse_args()
    if args.llm:
        OVERRIDES["llm_provider"] = args.llm
    qs = load_questions()
    ret: list[dict[str, Any]] = []
    for emb in args.embedders.split(","):
        for mode in ("direct", "translate_first"):
            if emb != "hash" and not have("sentence_transformers"):
                ret.append({"embedder": emb, "mode": mode, "status": "NOT RUN (pip install .[models])"})
                continue
            ret.append({"embedder": emb, "mode": mode, **eval_retrieval(qs, emb, mode)})
    res = {
        "dataset": {"by_category": dict(sorted(defaultdict(int, {c: sum(1 for q in qs if q["category"] == c) for c in {q["category"] for q in qs}}).items())),
                    "by_lang": {lg: sum(1 for q in qs if q["lang"] == lg) for lg in ("hi", "mr", "en")}},
        "retrieval": ret, "end_to_end": eval_end_to_end(qs), "faithfulness_control": faithfulness_negative_control(),
        "asr": eval_asr([a for a in args.asr.split(",") if a]), "translation": eval_translation([t for t in args.translators.split(",") if t]),
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(render(res), encoding="utf-8")
    (EVAL / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()


__all__ = ["Action"]
