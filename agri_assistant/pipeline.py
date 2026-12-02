"""End-to-end orchestration (a simple custom pipeline rather than LangGraph: the flow is linear with one
branch — KB vs live tool — so a graph runtime adds dependencies without adding capability).

text/voice in -> guardrails -> understand -> route (KB | tool) -> retrieve -> gate -> generate -> verify ->
translate -> safety note -> length fit -> TTS -> log.
"""
from __future__ import annotations

import hashlib
import logging
import os
import pickle
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from agri_assistant import i18n
from agri_assistant.channel.store import Store, sources_json
from agri_assistant.config import Settings
from agri_assistant.gate.confidence import ConfidenceGate, grounding_score, needs_safety_note
from agri_assistant.generation.llm import GROUNDED_SYSTEM, make_llm, split_sentences
from agri_assistant.knowledge.ingest import ingest_dir
from agri_assistant.language.understanding import QueryUnderstander
from agri_assistant.retrieval.embedders import make_embedder
from agri_assistant.retrieval.hybrid import HybridRetriever, make_reranker
from agri_assistant.retrieval.store import InMemoryStore
from agri_assistant.safety.guardrails import check_input
from agri_assistant.speech.asr import make_asr
from agri_assistant.speech.audio import read_wav, vad_trim
from agri_assistant.speech.tts import fit_to_duration, make_tts
from agri_assistant.tools.live import make_price_tool, make_weather_tool
from agri_assistant.translation.glossary import Glossary
from agri_assistant.translation.translators import make_translator
from agri_assistant.types import (
    Action,
    Chunk,
    Decision,
    Evidence,
    Intent,
    ToolResult,
    Transcript,
    Understanding,
)

ROOT = Path(__file__).resolve().parents[1]
log = logging.getLogger("agri.pipeline")


@dataclass
class PipelineResult:
    decision: Decision
    understanding: Understanding | None
    transcript: Transcript | None
    answer_text: str
    language: str
    citations: list[str] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)
    tool: ToolResult | None = None
    audio_path: str | None = None
    audio_seconds: float = 0.0
    timings_ms: dict[str, float] = field(default_factory=dict)
    cost_usd: float = 0.0
    interaction_id: int | None = None
    signals: dict[str, float] = field(default_factory=dict)  # gate signals: top_rerank, coverage, grounding
    raw_answer: str = ""  # LLM output before translation / source line / safety note (used for faithfulness eval)


class Pipeline:
    def __init__(self, settings: Settings, store: Store | None = None, kb_dirs: list[Path] | None = None):
        self.s = settings
        self.glossary = Glossary.load()
        self.embedder = make_embedder(settings.embedder)
        self.llm = make_llm(settings.llm_provider)
        self.asr = make_asr(settings.asr_provider)
        self.tts = make_tts(settings.tts_provider)
        self.translator = make_translator(settings.translator, self.glossary)
        self.understander = QueryUnderstander(self.glossary, self.embedder)
        self.price_tool, self.weather_tool = make_price_tool(settings.price_tool), make_weather_tool(settings.weather_tool)
        self.gate = ConfidenceGate(settings)
        self.store = store or Store(settings.database_url)
        self.audio_dir = Path(os.environ.get("AUDIO_DIR", tempfile.gettempdir())) / "agri_audio"
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        self.kb_dirs = kb_dirs or [ROOT / "data" / "kb"]
        self.reload_kb()

    # ----- knowledge -----
    def _load_chunks(self) -> list[Chunk]:
        """Ingest kb_dirs, with an on-disk cache (chunks + vectors) keyed by embedder and file signature."""
        sig = hashlib.sha1("|".join(
            f"{f}:{f.stat().st_size}:{int(f.stat().st_mtime)}" for d in self.kb_dirs if d.exists() for f in sorted(d.iterdir())
        ).encode()).hexdigest()[:16]
        cache = ROOT / "data" / "index" / f"{self.embedder.name}_{sig}.pkl"
        if cache.exists():
            chunks, vecs = pickle.loads(cache.read_bytes())
            self._cached_vecs = vecs
            return chunks  # type: ignore[no-any-return]
        chunks = []
        for d in self.kb_dirs:
            if d.exists():
                chunks += ingest_dir(d, existing=chunks).chunks
        self._cached_vecs = None
        self._cache_path = cache
        return chunks

    def reload_kb(self) -> None:
        chunks = self._load_chunks()
        if chunks and self._cached_vecs is None:
            self._cached_vecs = self.embedder.embed([f"{c.metadata.get('heading', '')} {c.text}" for c in chunks])
            self._cache_path.parent.mkdir(parents=True, exist_ok=True)
            self._cache_path.write_bytes(pickle.dumps((chunks, self._cached_vecs)))
        self.vstore: Any = InMemoryStore(self.embedder.name)
        if self.s.vector_store == "qdrant":  # pragma: no cover - needs a Qdrant server
            from agri_assistant.retrieval.store import QdrantStore

            self.vstore = QdrantStore(os.environ.get("QDRANT_URL", "http://localhost:6333"), self.embedder.name, self.embedder.dim)
        if chunks:
            self.vstore.add(chunks, self._cached_vecs, self.embedder.name)
        self.retriever = HybridRetriever(self.vstore, self.embedder, make_reranker(self.s.reranker), self.glossary,
                                         self.s.allowed_approval, self.llm)

    def _vad_gate(self, wav_path: str) -> Transcript | None:
        """Voice-activity gate: audio with (almost) no speech never reaches ASR; the farmer is asked to repeat."""
        try:
            samples, rate = read_wav(wav_path)
        except (ValueError, OSError, EOFError):
            return None  # not 16-bit mono WAV: let the ASR provider deal with it
        _, ratio = vad_trim(samples, rate)
        return Transcript("", "hi", 0.0) if ratio < 0.05 else None

    def reload_glossary(self) -> None:
        self.glossary = Glossary.load()
        self.understander = QueryUnderstander(self.glossary, self.embedder)
        self.translator = make_translator(self.s.translator, self.glossary)
        self.reload_kb()

    # ----- entry points -----
    def handle_audio(self, wav_path: str, *, session_lang: str = "hi", farmer_state: str | None = None,
                     phone_hash: str = "anon", channel: str = "whatsapp") -> PipelineResult:
        t0 = time.perf_counter()
        tr = self._vad_gate(wav_path) or self.asr.transcribe(wav_path, None)
        res = self.handle_text(tr.text, asr=tr, session_lang=session_lang, farmer_state=farmer_state,
                               phone_hash=phone_hash, channel=channel, _t0=t0)
        return res

    def handle_text(self, text: str, *, asr: Transcript | None = None, session_lang: str = "hi",
                    farmer_state: str | None = None, phone_hash: str = "anon", channel: str = "text",
                    synthesize: bool = True, _t0: float | None = None) -> PipelineResult:
        t0 = _t0 or time.perf_counter()
        timings: dict[str, float] = {}
        asr_conf = asr.confidence if asr else 1.0
        asr_lang = asr.language if asr else None

        def lap(name: str, since: float) -> float:
            now = time.perf_counter()
            timings[name] = (now - since) * 1000
            return now

        tick = time.perf_counter()
        u = self.understander.understand(text, asr_lang)
        reply_lang = u.language if u.language != "en" else (asr_lang if asr_lang in ("hi", "mr") else "en")
        if not text.strip():
            reply_lang = session_lang if session_lang in ("hi", "mr", "en") else "hi"
        state = farmer_state or u.entities.get("state")
        tick = lap("understand", tick)

        signals: dict[str, float] = {}
        decision: Decision
        evidence: list[Evidence] = []
        tool: ToolResult | None = None
        answer, raw = "", ""
        citations: list[str] = []

        blocked = check_input(text)
        if blocked:
            decision = Decision(Action.REFUSE, blocked)
        else:
            if u.intent == Intent.MARKET_PRICE and "commodity" in u.entities:
                tool = self.price_tool.get_price(u.entities["commodity"], u.entities.get("mandi"), state)
            elif u.intent == Intent.WEATHER and "location" in u.entities:
                tool = self.weather_tool.get_weather(u.entities["location"])
            elif u.intent not in (Intent.OTHER, Intent.MARKET_PRICE, Intent.WEATHER):
                evidence = self._retrieve(u, state)
            tick = lap("retrieve_or_tool", tick)
            signals = self.gate.signals(u, evidence)
            decision = self.gate.pre(asr_conf=asr_conf, transcript=text, u=u, evidence=evidence, tool=tool, farmer_state=state)

        cost = 0.0
        if decision.action == Action.ANSWER:
            if tool is not None:
                answer, citations = self._tool_answer(tool, u, reply_lang)
            else:
                answer, citations, decision, raw = self._kb_answer(u, evidence, reply_lang, decision)
                cost = self._cost(u.normalized_query, answer)
                if raw:
                    signals["grounding"] = grounding_score(raw, evidence[:3])
            tick = lap("generate", tick)
        if decision.action != Action.ANSWER:
            answer = self._refusal_text(decision, reply_lang)

        audio_path, secs = None, 0.0
        if synthesize and answer:
            audio_path = str(self.audio_dir / f"reply_{int(time.time() * 1000)}.wav")
            secs = self.tts.synthesize(answer, reply_lang, audio_path)
            tick = lap("tts", tick)
        timings["total"] = (time.perf_counter() - t0) * 1000

        iid = self.store.log_interaction(
            phone_hash=phone_hash, channel=channel, transcript=text, language=reply_lang, intent=u.intent.value,
            action=decision.action.value, reason=decision.reason, answer=answer, sources=sources_json(citations),
            asr_conf=asr_conf, latency_ms=timings["total"], cost_usd=cost,
            review_status="needs_review" if decision.action != Action.ANSWER and decision.reason != "OUT_OF_SCOPE" else "",
        )
        log.info("interaction", extra={"extra_fields": {
            "interaction_id": iid, "channel": channel, "intent": u.intent.value, "action": decision.action.value,
            "reason": decision.reason, "lang": reply_lang, "asr_conf": round(asr_conf, 3), "latency_ms": round(timings["total"]),
            "sources": citations}})  # no transcript/PII in logs
        return PipelineResult(decision, u, asr, answer, reply_lang, citations, evidence, tool, audio_path, secs, timings, cost, iid, signals, raw)

    # ----- internals -----
    def _retrieve(self, u: Understanding, state: str | None) -> list[Evidence]:
        q, lang = u.normalized_query, None
        if self.s.retrieval_mode == "translate_first" and u.language != "en":
            q, lang = self.translator.translate(q, u.language, "en"), "en"
        return self.retriever.retrieve(q, self.s.top_k, state=state, crop=u.entities.get("crop"), language=lang)

    def _kb_answer(self, u: Understanding, evidence: list[Evidence], reply_lang: str, decision: Decision) -> tuple[str, list[str], Decision, str]:
        top = evidence[:3]
        gen_lang = top[0].chunk.metadata["language"]
        raw = self.llm.generate(GROUNDED_SYSTEM, u.normalized_query, top, gen_lang)
        post = self.gate.post(raw, top)
        if post.action != Action.ANSWER:
            return "", [], post, raw
        body = raw if gen_lang == reply_lang else self.translator.translate(raw, gen_lang, reply_lang)
        src = top[0].chunk.metadata["source"]
        source_line = i18n.msg("source", reply_lang, s=src)
        sents = split_sentences(body)
        if needs_safety_note(u, raw):
            source_line = f"{source_line} {i18n.msg('safety_note', reply_lang)}"
        return fit_to_duration(sents, source_line, self.s.max_reply_seconds), [src], decision, raw

    def _tool_answer(self, tool: ToolResult, u: Understanding, lang: str) -> tuple[str, list[str]]:
        # Numbers come from structured data via a fixed template; an LLM never rewrites prices/weather.
        d = tool.data
        if tool.tool == "mandi_price":
            text = i18n.msg("price", lang, commodity=d["commodity"], market=d["market"], modal=d["modal"], min=d["min"],
                            max=d["max"], date=tool.data_as_of, src=tool.source)
        else:
            text = i18n.msg("weather", lang, loc=d["location"], tmax=d["tmax"], tmin=d["tmin"], rain=d["rain_mm"],
                            date=tool.data_as_of, src=tool.source)
        if tool.is_mock:
            text += " " + i18n.msg("mock_data", lang)
        return text, [tool.source]

    @staticmethod
    def _refusal_text(decision: Decision, lang: str) -> str:
        if decision.action == Action.ASK_TO_REPEAT:
            key = {"NEED_LOCATION": "need_location", "NEED_COMMODITY": "need_commodity"}.get(decision.reason, "ask_repeat")
            return i18n.msg(key, lang)
        if decision.reason == "OUT_OF_SCOPE":
            return i18n.msg("out_of_scope", lang)
        return i18n.msg("refuse", lang)

    def _cost(self, query: str, answer: str) -> float:
        rin, rout = float(os.environ.get("COST_PER_MTOK_IN", "0")), float(os.environ.get("COST_PER_MTOK_OUT", "0"))
        return (len(query) / 4 + 400) * rin / 1e6 + (len(answer) / 4) * rout / 1e6  # rough token estimate; rates via env


def build_pipeline(settings: Settings | None = None, **kw: Any) -> Pipeline:
    return Pipeline(settings or Settings(), **kw)
