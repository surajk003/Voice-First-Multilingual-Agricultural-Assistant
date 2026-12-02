"""Translators. All go through GlossaryTranslator so domain terms are never mistranslated.

`mock` = phrasebook lookup + glossary substitution (offline, NOT real MT). `nllb` / `indictrans2` need `.[models]`.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from agri_assistant.translation.glossary import Glossary

PHRASEBOOK = Path(__file__).resolve().parents[2] / "data" / "phrasebook.json"
NLLB_CODES = {"hi": "hin_Deva", "mr": "mar_Deva", "en": "eng_Latn"}


def _sentences(text: str) -> list[str]:
    import re

    return [x.strip() for x in re.split(r"(?<=[.!?।])\s+", text) if x.strip()] or [text]


class MockTranslator:
    """Offline stand-in: exact phrasebook lookup only. Unknown sentences pass through unchanged."""

    name = "mock-phrasebook"

    def __init__(self, phrasebook: Path = PHRASEBOOK):
        self._rows: dict[tuple[str, str], dict[str, str]] = {}
        if phrasebook.exists():
            for row in json.loads(phrasebook.read_text(encoding="utf-8")):
                for lang, txt in row.items():
                    self._rows[(lang, txt.strip())] = row

    def lookup(self, text: str, src: str, tgt: str) -> str | None:
        row = self._rows.get((src, text.strip()))
        return row.get(tgt) if row else None

    def translate(self, text: str, src: str, tgt: str) -> str:
        return text if src == tgt else (self.lookup(text, src, tgt) or text)


class NLLBTranslator:  # pragma: no cover - requires model download
    name = "nllb-200-distilled-600M"

    def __init__(self) -> None:
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        import torch

        self.dev = "cuda" if torch.cuda.is_available() else "cpu"
        self._tok: Any = AutoTokenizer.from_pretrained("facebook/nllb-200-distilled-600M")
        self._m: Any = AutoModelForSeq2SeqLM.from_pretrained("facebook/nllb-200-distilled-600M").to(self.dev).eval()
        if self.dev == "cuda":
            self._m.half()

    def translate(self, text: str, src: str, tgt: str) -> str:
        import torch

        self._tok.src_lang = NLLB_CODES[src]
        sents = _sentences(text)  # sentence-level: NLLB drops content on long inputs
        inputs = self._tok(sents, return_tensors="pt", padding=True, truncation=True, max_length=200).to(self.dev)
        with torch.no_grad():
            out = self._m.generate(**inputs, forced_bos_token_id=self._tok.convert_tokens_to_ids(NLLB_CODES[tgt]),
                                   max_new_tokens=200, num_beams=4)
        return " ".join(self._tok.batch_decode(out, skip_special_tokens=True))


class IndicTrans2Translator:  # pragma: no cover - requires model download + IndicTransToolkit
    name = "indictrans2-dist-200M"

    def __init__(self) -> None:
        from IndicTransToolkit.processor import IndicProcessor
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        self._ip = IndicProcessor(inference=True)
        self._load = lambda mid: (
            AutoTokenizer.from_pretrained(mid, trust_remote_code=True),
            AutoModelForSeq2SeqLM.from_pretrained(mid, trust_remote_code=True),
        )
        self._models: dict[str, tuple[Any, Any]] = {}

    def translate(self, text: str, src: str, tgt: str) -> str:
        mid = "ai4bharat/indictrans2-en-indic-dist-200M" if src == "en" else "ai4bharat/indictrans2-indic-en-dist-200M"
        tok, model = self._models.setdefault(mid, self._load(mid))
        batch = self._ip.preprocess_batch([text], src_lang=NLLB_CODES[src], tgt_lang=NLLB_CODES[tgt])
        enc = tok(batch, return_tensors="pt", padding=True)
        out = model.generate(**enc, num_beams=4, max_length=256)
        dec = tok.batch_decode(out, skip_special_tokens=True)
        return str(self._ip.postprocess_batch(dec, lang=NLLB_CODES[tgt])[0])


class GlossaryTranslator:
    """Wraps any translator: glossary terms are swapped for placeholders before MT and restored after."""

    def __init__(self, inner: Any, glossary: Glossary):
        self.inner, self.glossary = inner, glossary
        self.name = f"{inner.name}+glossary"

    def translate(self, text: str, src: str, tgt: str) -> str:
        if src == tgt:
            return text
        protected, mapping = self.glossary.protect(text, src, tgt)
        lookup = getattr(self.inner, "lookup", None)  # mock phrasebook sees the raw sentence
        if lookup is not None and (hit := lookup(text, src, tgt)) is not None:
            return str(hit)
        out = self.inner.translate(protected, src, tgt)  # real MT only ever sees placeholders
        return self.glossary.restore(out, mapping)


def make_translator(kind: str, glossary: Glossary) -> GlossaryTranslator:
    inner: Any
    if kind == "mock":
        inner = MockTranslator()
    elif kind == "nllb":
        inner = NLLBTranslator()
    elif kind == "indictrans2":
        inner = IndicTrans2Translator()
    else:
        raise ValueError(f"unknown translator {kind!r}")
    return GlossaryTranslator(inner, glossary)
