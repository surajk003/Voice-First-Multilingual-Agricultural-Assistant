"""Translation benchmark: chrF per model x direction, with and without the glossary wrapper.

    python -m agri_assistant.evaluation.bench_translation

IndicTrans2 weights are gated on Hugging Face (401 without an accepted licence + token): recorded as NOT RUN.
The 40 reference pairs were written for this project (eval/build_eval_set.py), not by professional translators: native-speaker
review is pending, so absolute chrF is indicative only.
"""
from __future__ import annotations

import json
from typing import Any

from agri_assistant.evaluation.common import EVAL, free_gpu, save
from agri_assistant.evaluation.metrics import chrf
from agri_assistant.translation.glossary import Glossary
from agri_assistant.translation.translators import GlossaryTranslator, NLLBTranslator


def main() -> None:
    pairs = [json.loads(x) for x in (EVAL / "translation_testset.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    nllb = NLLBTranslator()
    gl = Glossary.load()
    models: dict[str, Any] = {"nllb-200-distilled-600M": nllb, "nllb-200-distilled-600M+glossary": GlossaryTranslator(nllb, gl)}
    out: dict[str, Any] = {"n_pairs": len(pairs), "chrf": {}, "samples": {},
                           "not_run": [{"model": "indictrans2 (en-indic / indic-en)", "reason": "gated HF repo: GatedRepoError 401 without accepted licence and HF token; IndicTransToolkit also required"}]}
    for name, m in models.items():
        for src, tgt in (("hi", "en"), ("mr", "en"), ("en", "hi"), ("en", "mr")):
            hyp = [m.translate(p[src], src, tgt) for p in pairs]
            out["chrf"][f"{name}|{src}->{tgt}"] = chrf([p[tgt] for p in pairs], hyp)
            out["samples"][f"{name}|{src}->{tgt}"] = [{"src": p[src], "ref": p[tgt], "hyp": h} for p, h in list(zip(pairs, hyp, strict=True))[:3]]
            print(name, src, tgt, round(out["chrf"][f"{name}|{src}->{tgt}"], 1), flush=True)
    free_gpu()
    print("saved", save("translation", "python -m agri_assistant.evaluation.bench_translation", out))


if __name__ == "__main__":
    main()
