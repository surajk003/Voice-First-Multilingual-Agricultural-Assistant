"""Hybrid retrieval: dense + BM25 -> Reciprocal Rank Fusion -> cross-encoder rerank."""
from __future__ import annotations

import math
from collections import Counter
from typing import Any

from agri_assistant.retrieval.text import char_ngrams, content_tokens
from agri_assistant.translation.glossary import Glossary
from agri_assistant.types import Chunk, Embedder, Evidence, Reranker


class BM25:
    """Okapi BM25 over a fixed chunk list (own implementation; no external dependency)."""

    def __init__(self, chunks: list[Chunk], k1: float = 1.5, b: float = 0.75):
        self.chunks = chunks
        self.docs = [content_tokens(c.text + " " + c.metadata.get("heading", "")) for c in chunks]
        self.avg = sum(len(d) for d in self.docs) / max(1, len(self.docs))
        self.df: Counter[str] = Counter()
        for d in self.docs:
            self.df.update(set(d))
        self.k1, self.b = k1, b

    def search(self, query: str, k: int) -> list[tuple[Chunk, float]]:
        q = content_tokens(query)
        n = len(self.docs)
        scored = []
        for c, d in zip(self.chunks, self.docs, strict=True):
            tf = Counter(d)
            s = 0.0
            for t in q:
                if t in tf:
                    idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                    s += idf * tf[t] * (self.k1 + 1) / (tf[t] + self.k1 * (1 - self.b + self.b * len(d) / (self.avg or 1)))
            if s > 0:
                scored.append((c, s))
        scored.sort(key=lambda x: -x[1])
        return scored[:k]


def rrf(rankings: list[list[str]], k: int = 60) -> dict[str, float]:
    """Reciprocal Rank Fusion over ranked id lists."""
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, cid in enumerate(ranking, start=1):
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)
    return scores


class LexicalReranker:
    """Mock cross-encoder: char-trigram containment of query content tokens in the passage (0..1).
    Replace with bge-reranker-v2-m3 for real use."""

    name = "lexical-containment"

    def score(self, query: str, passages: list[str]) -> list[float]:
        qg = {g for t in content_tokens(query) for g in char_ngrams(t)}
        out = []
        for p in passages:
            pg = {g for t in content_tokens(p) for g in char_ngrams(t)}
            out.append(len(qg & pg) / len(qg) if qg else 0.0)
        return out


class CrossEncoderReranker:  # pragma: no cover - requires model download
    name = "bge-reranker-v2-m3"

    def __init__(self) -> None:
        import torch
        from sentence_transformers import CrossEncoder

        dev = "cuda" if torch.cuda.is_available() else "cpu"
        self._m: Any = CrossEncoder("BAAI/bge-reranker-v2-m3", device=dev, max_length=512)
        if dev == "cuda":
            self._m.model.half()

    def score(self, query: str, passages: list[str]) -> list[float]:
        raw = self._m.predict([(query, p) for p in passages], batch_size=16, show_progress_bar=False)
        return [1 / (1 + math.exp(-float(x))) for x in raw]


def make_reranker(kind: str) -> Reranker:
    return LexicalReranker() if kind == "lexical" else CrossEncoderReranker()


def expand_query(query: str, glossary: Glossary) -> str:
    """Append the other-language surface forms of any glossary terms found (cross-lingual expansion)."""
    extra: list[str] = []
    for term, matched_lang, _ in glossary.find(query):
        extra += [f for lang, f in term.forms.items() if lang != matched_lang]
    return query + " " + " ".join(dict.fromkeys(extra)) if extra else query


class HybridRetriever:
    def __init__(self, store: Any, embedder: Embedder, reranker: Reranker, glossary: Glossary,
                 allowed_approval: tuple[str, ...] = ("approved",), llm: Any = None):
        self.store, self.embedder, self.reranker, self.glossary = store, embedder, reranker, glossary
        self.allowed = set(allowed_approval)
        self.llm = llm
        self._bm25_cache: dict[tuple[Any, ...], BM25] = {}

    def _filter(self, state: str | None, crop: str | None, language: str | None) -> Any:
        def ok(c: Chunk) -> bool:
            m = c.metadata
            if m.get("approval_status") not in self.allowed:  # only approved content is retrievable
                return False
            if language and m.get("language") != language:
                return False
            if state and m.get("state", "all").lower() not in (state.lower(), "all"):
                return False
            if crop and m.get("crop", "none").lower() not in (crop.lower(), "none", "all"):
                return False
            return True

        return ok

    def retrieve(self, query: str, k: int = 5, *, state: str | None = None, crop: str | None = None,
                 language: str | None = None, expand: bool = True, hyde: bool = False,
                 method: str = "hybrid", rerank: bool = True) -> list[Evidence]:
        q = expand_query(query, self.glossary) if expand else query
        dense_q = q
        if hyde and self.llm is not None:  # pragma: no cover - needs real LLM
            dense_q = q + " " + self.llm.generate("Write a short hypothetical answer.", q, [], "en")
        flt = self._filter(state, crop, language)
        pool = [c for c in self.store.chunks() if flt(c)]
        if not pool:
            return []
        qvec = self.embedder.embed([dense_q], is_query=True)[0]
        dense = self.store.search(qvec, 20, flt) if method in ("hybrid", "dense") else []
        sparse: list[tuple[Chunk, float]] = []
        if method in ("hybrid", "bm25"):
            key = (state, crop, language, len(pool), hash(tuple(c.id for c in pool)))
            bm = self._bm25_cache.setdefault(key, BM25(pool))
            sparse = bm.search(q, 20)
        fused = rrf([[c.id for c, _ in dense], [c.id for c, _ in sparse]])
        if not fused:
            return []
        by_id = {c.id: c for c, _ in dense + sparse}
        cands = sorted(fused, key=lambda i: -fused[i])[: max(k * 2, 10)]
        # Rerank against the ORIGINAL query (expansion only helps recall).
        if not rerank:  # ablation: fused order; still score for the gate (pipeline always reranks)
            scores = self.reranker.score(query, [by_id[i].text for i in cands[:k]])
            return [Evidence(by_id[i], fused[i], s) for i, s in zip(cands[:k], scores, strict=True)]
        scores = self.reranker.score(query, [by_id[i].text for i in cands])
        ev = [Evidence(by_id[i], fused[i], s) for i, s in zip(cands, scores, strict=True)]
        ev.sort(key=lambda e: -e.rerank_score)
        return ev[:k]
