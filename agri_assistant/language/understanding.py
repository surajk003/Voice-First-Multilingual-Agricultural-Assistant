"""Language ID, intent classification, entity extraction, dosage detection and optional query rewrite.

Intent is rules first (token-prefix keywords in en/hi/mr), with an embedding-prototype fallback when no rule
fires. Code-mixed input (Hindi/Marathi + English crop names) works because rules and the glossary cover all
three languages at once.
"""
from __future__ import annotations

import re
from typing import Any

from agri_assistant.retrieval.text import tokens
from agri_assistant.translation.glossary import Glossary
from agri_assistant.types import Embedder, Intent, Understanding

PLACE_STATE = {"pune": "Maharashtra", "nagpur": "Maharashtra", "nashik": "Maharashtra", "lasalgaon": "Maharashtra"}

_HI_MARKERS = {"है", "हैं", "क्या", "मेरे", "मेरी", "मेरा", "में", "को", "कैसे", "क्यों", "रहे", "रही", "का", "की", "के", "आज"}
_MR_MARKERS = {"आहे", "आहेत", "काय", "माझ्या", "माझी", "माझा", "मध्ये", "ला", "कसे", "का", "आज", "ची", "चा", "चे", "किती", "होत", "पडत", "आहे."}

# (intent, prefix keywords, exact-token keywords) in priority order
_RULES: list[tuple[Intent, tuple[str, ...], tuple[str, ...]]] = [
    (Intent.MARKET_PRICE, ("price", "mandi", "bhav", "भाव", "दाम", "कीमत", "मंडी", "किंमत", "बाजार", "रेट", "market"), ("rate", "दर")),
    (Intent.WEATHER, ("weather", "rain", "forecast", "temperature", "मौसम", "बारिश", "बरसात", "पाऊस", "हवामान", "तापमान"), ()),
    (Intent.SCHEME, ("scheme", "yojana", "subsid", "pm-kisan", "pmkisan", "pmfby", "योजना", "पीएम", "विमा", "बीमा", "सब्सिडी", "अनुदान", "किस्त", "हप्त", "family", "farmer's", "पात्रता", "installment", "eligib"), ()),
    (Intent.PEST_DISEASE, ("pest", "disease", "insect", "bollworm", "aphid", "spray", "pesticide", "कीट", "कीड", "रोग", "बीमारी", "सुंडी", "अळी", "बोंडअळ", "किड", "खोडकिड", "बेधक", "छेदक", "रतुआ", "तांबेरा", "लक्षण", "borer", "armyworm", "rust", "blast", "blight", "virus", "nematode", "thrips", "whitefl", "enemies", "symptom", "npv", "helicoverpa", "हेलिको", "सैनिक", "लष्करी", "पोखर", "वायरस", "विषाणू", "इल्ली", "दवा", "फवारणी", "औषध", "medicine"), ()),
    (Intent.CROP_ADVICE, ("sowing", "fertili", "irrigat", "yellow", "leaf", "leaves", "बुवाई", "बोआई", "बुआई", "खाद", "खत", "सिंचाई", "पाणी", "पानी", "पीला", "पीले", "पीली", "पिवळ", "पत्ती", "पत्ते", "पाने", "पान", "पेरणी", "फसल", "पीक", "growth", "crop", "plant"), ()),
]

_DOSAGE_PREFIX = ("dose", "dosage", "how much", "per acre", "per litre", "per liter", "मात्रा", "कितना", "कितनी", "प्रति एकड़", "प्रति लिटर", "किती", "प्रमाण", "मिली", "एकरी", "ग्राम", "ml ", " ml", "हेक्टर", "hectare", "एकरी", "प्रति एकड़", "लीटर", "लिटर")

_INTENT_EXAMPLES = {
    Intent.CROP_ADVICE: ["crop sowing fertilizer irrigation advice", "फसल बुवाई खाद सिंचाई सलाह", "पीक पेरणी खत पाणी सल्ला"],
    Intent.PEST_DISEASE: ["pest disease insect attack on crop", "कीट रोग फसल पर हमला", "कीड रोग पिकावर"],
    Intent.SCHEME: ["government scheme subsidy eligibility", "सरकारी योजना सब्सिडी पात्रता", "सरकारी योजना अनुदान पात्रता"],
}


def detect_language(text: str, asr_lang: str | None = None) -> str:
    dev = sum(1 for ch in text if "ऀ" <= ch <= "ॿ")
    latin = sum(1 for ch in text if ch.isascii() and ch.isalpha())
    if dev == 0 and latin > 0:
        return "en"
    if dev == 0:
        return asr_lang or "hi"
    toks = set(tokens(text))
    hi, mr = len(toks & _HI_MARKERS), len(toks & _MR_MARKERS)
    # Marathi-specific markers (not shared with Hindi)
    mr_only = len(toks & (_MR_MARKERS - _HI_MARKERS))
    hi_only = len(toks & (_HI_MARKERS - _MR_MARKERS))
    if mr_only > hi_only:
        return "mr"
    if hi_only > mr_only:
        return "hi"
    if asr_lang in ("hi", "mr"):
        return asr_lang
    return "hi" if hi >= mr else "mr"


def is_dosage_question(text: str) -> bool:
    low = text.lower()
    return any(k in low for k in _DOSAGE_PREFIX) and bool(
        re.search(r"spray|pestic|insectic|fungic|chemical|medicine|npv|neem|azadirachtin|कीटनाशक|कीटकनाशक|दवा|औषध|फवारणी|दवाई|छिड़कें", low)
    )


class IntentClassifier:
    def __init__(self, embedder: Embedder | None = None, min_sim: float = 0.45):
        self.embedder, self.min_sim = embedder, min_sim
        self._protos: list[tuple[Intent, list[float]]] = []
        if embedder:
            for intent, exs in _INTENT_EXAMPLES.items():
                for v in embedder.embed(exs):
                    self._protos.append((intent, v))

    def classify(self, text: str) -> Intent:
        toks = tokens(text)
        low = text.lower()
        for intent, prefixes, exact in _RULES:
            if any(t.startswith(p) for t in toks for p in prefixes) or any(t in exact for t in toks) or any(
                " " in p and p in low for p in prefixes
            ):
                return intent
        if self.embedder and self._protos:
            qv = self.embedder.embed([text], is_query=True)[0]
            best = max(self._protos, key=lambda p: sum(a * b for a, b in zip(qv, p[1], strict=True)))
            sim = sum(a * b for a, b in zip(qv, best[1], strict=True))
            if sim >= self.min_sim:
                return best[0]
        return Intent.OTHER


def extract_entities(text: str, glossary: Glossary) -> dict[str, str]:
    ents: dict[str, str] = {}
    for term, _lang, _surf in glossary.find(text):
        en = term.forms["en"]
        if term.type == "crop":
            ents.setdefault("crop", en)
        elif term.type == "state":
            ents.setdefault("state", en)
        elif term.type == "place":
            ents.setdefault("location", en)
        elif term.type == "scheme":
            ents.setdefault("scheme", en)
        elif term.type == "pest":
            ents.setdefault("pest", en)
    if "location" in ents and "state" not in ents and ents["location"].lower() in PLACE_STATE:
        ents["state"] = PLACE_STATE[ents["location"].lower()]
    if "crop" in ents:
        ents["commodity"] = ents["crop"]
    if "location" in ents:
        ents["mandi"] = ents["location"]
    return ents


def rewrite_query(text: str, llm: Any = None) -> str:
    """Normalise whitespace; if an LLM is supplied, ask it for a clean standalone query (optional)."""
    clean = re.sub(r"\s+", " ", text).strip()
    if llm is None:
        return clean
    out = llm.generate("Rewrite the farmer's question as one clean, standalone question. Keep the language.", clean, [], "en")  # pragma: no cover
    return str(out).strip() or clean  # pragma: no cover


class QueryUnderstander:
    def __init__(self, glossary: Glossary, embedder: Embedder | None = None, llm: Any = None):
        self.glossary, self.classifier, self.llm = glossary, IntentClassifier(embedder), llm

    def understand(self, text: str, asr_lang: str | None = None) -> Understanding:
        norm = rewrite_query(text, self.llm)
        lang = detect_language(norm, asr_lang)
        return Understanding(
            intent=self.classifier.classify(norm),
            entities=extract_entities(norm, self.glossary),
            normalized_query=norm,
            language=lang,
            is_dosage=is_dosage_question(norm),
        )
