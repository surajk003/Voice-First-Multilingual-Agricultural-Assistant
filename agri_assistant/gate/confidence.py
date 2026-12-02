"""Confidence gate: combines ASR confidence, reranker score, evidence coverage, grounding and intent scope
into ANSWER | ASK_TO_REPEAT | REFUSE with a machine-readable reason code. Prefers refusing over guessing."""
from __future__ import annotations

import re

from agri_assistant.config import Settings
from agri_assistant.generation.llm import split_sentences
from agri_assistant.retrieval.text import char_ngrams, content_tokens
from agri_assistant.types import Action, Decision, Evidence, Intent, ToolResult, Understanding

_QTY = re.compile(r"\d+(\.\d+)?\s*(ml|g|gm|kg|l|litre|liter|मिली|ग्राम|किलो|लिटर|लीटर)", re.I)
CHEMICAL_WORDS = ("pesticide", "insecticide", "fungicide", "spray", "कीटनाशक", "दवा", "फवारणी", "औषध", "chemical", "रसायन")


def _grams(text: str) -> set[str]:
    return {g for t in content_tokens(text) for g in char_ngrams(t)}


def coverage(query: str, evidence: list[Evidence], top: int = 3) -> float:
    """Share of the query's content character-trigrams present in the union of the top evidence."""
    q = _grams(query)
    if not q:
        return 0.0
    e: set[str] = set()
    for ev in evidence[:top]:
        e |= _grams(ev.chunk.text)
    return len(q & e) / len(q)


def grounding_score(answer: str, evidence: list[Evidence], thr: float = 0.7) -> float:
    """Claim-level lexical support: fraction of answer sentences whose content is contained in the evidence.
    Cheap proxy for faithfulness; the eval harness can add an LLM judge on top."""
    sents = split_sentences(answer)
    if not sents:
        return 0.0
    ev = set()
    for e in evidence:
        ev |= _grams(e.chunk.text)
    ok = 0
    for s in sents:
        g = _grams(s)
        ok += 1 if g and len(g & ev) / len(g) >= thr else 0
    return ok / len(sents)


def needs_safety_note(u: Understanding, answer: str) -> bool:
    return u.is_dosage or u.intent == Intent.PEST_DISEASE or any(w in answer.lower() for w in CHEMICAL_WORDS)


class ConfidenceGate:
    def __init__(self, s: Settings):
        self.s = s

    @staticmethod
    def signals(u: Understanding, evidence: list[Evidence]) -> dict[str, float]:
        """Numeric signals the thresholds act on (logged and used by the tuning script)."""
        if not evidence:
            return {}
        same = evidence[0].chunk.metadata.get("language") == u.language
        return {"top_rerank": evidence[0].rerank_score, "same_lang": float(same),
                "coverage": coverage(u.normalized_query, evidence) if same else -1.0}

    def pre(self, *, asr_conf: float, transcript: str, u: Understanding, evidence: list[Evidence],
            tool: ToolResult | None, farmer_state: str | None) -> Decision:
        s = self.s
        if not transcript.strip():
            return Decision(Action.ASK_TO_REPEAT, "EMPTY_TRANSCRIPT")
        if asr_conf < s.asr_min_conf:
            return Decision(Action.ASK_TO_REPEAT, "LOW_ASR_CONFIDENCE")
        if u.intent == Intent.OTHER:
            return Decision(Action.REFUSE, "OUT_OF_SCOPE")
        if u.intent in (Intent.MARKET_PRICE, Intent.WEATHER):
            need = "commodity" if u.intent == Intent.MARKET_PRICE else "location"
            if need not in u.entities and u.intent == Intent.WEATHER:
                return Decision(Action.ASK_TO_REPEAT, "NEED_LOCATION")
            if need not in u.entities:
                return Decision(Action.ASK_TO_REPEAT, "NEED_COMMODITY")
            return Decision(Action.ANSWER, "OK_TOOL") if tool else Decision(Action.REFUSE, "TOOL_NO_DATA")
        if not evidence:
            return Decision(Action.REFUSE, "NO_EVIDENCE")
        if evidence[0].rerank_score < s.rerank_min:
            return Decision(Action.REFUSE, "LOW_RETRIEVAL_SCORE")
        # Lexical coverage is only meaningful when query and evidence share a language (cross-lingual retrieval
        # relies on the multilingual reranker score instead).
        same_lang = evidence[0].chunk.metadata.get("language") == u.language
        if same_lang and coverage(u.normalized_query, evidence) < s.coverage_min:
            return Decision(Action.REFUSE, "LOW_COVERAGE")
        if u.is_dosage:
            # Strict: dosage only from content explicitly approved (not 'sample', not 'pending').
            good = [e for e in evidence[:3] if e.chunk.metadata.get("approval_status") == "approved" and _QTY.search(e.chunk.text)]
            if not good:
                return Decision(Action.REFUSE, "DOSAGE_NO_APPROVED_SOURCE")
        if not farmer_state and "state" not in u.entities:
            states = {e.chunk.metadata.get("state", "all") for e in evidence[:3]} - {"all"}
            if len(states) > 1:
                return Decision(Action.ASK_TO_REPEAT, "NEED_LOCATION")
        return Decision(Action.ANSWER, "OK")

    def post(self, answer: str, evidence: list[Evidence]) -> Decision:
        if not answer.strip():
            return Decision(Action.REFUSE, "EMPTY_ANSWER")
        if grounding_score(answer, evidence) < self.s.faithfulness_min:
            return Decision(Action.REFUSE, "UNGROUNDED_ANSWER")
        return Decision(Action.ANSWER, "OK")
