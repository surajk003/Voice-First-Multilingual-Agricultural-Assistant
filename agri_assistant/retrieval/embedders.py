"""Embedding providers. `hash` is a dependency-free char-n-gram baseline (offline/CI);
`bge-m3` and `e5` use sentence-transformers (install `.[models]`)."""
from __future__ import annotations

import math
import zlib
from typing import Any

from agri_assistant.retrieval.text import char_ngrams, content_tokens


class HashEmbedder:
    """Hashing char-trigram embedder. NOT semantic: it captures surface similarity only."""

    name = "hash-char3"
    dim = 2048

    def embed(self, texts: list[str], is_query: bool = False) -> list[list[float]]:
        out = []
        for text in texts:
            v = [0.0] * self.dim
            for tok in content_tokens(text):
                for g in char_ngrams(tok):
                    v[zlib.crc32(g.encode()) % self.dim] += 1.0
            norm = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([x / norm for x in v])
        return out


class SentenceTransformerEmbedder:  # pragma: no cover - requires model download
    def __init__(self, model_id: str, name: str, query_prefix: str = "", passage_prefix: str = ""):
        import torch
        from sentence_transformers import SentenceTransformer

        dev = "cuda" if torch.cuda.is_available() else "cpu"
        self._m: Any = SentenceTransformer(model_id, device=dev)
        self._m.max_seq_length = 512
        if dev == "cuda":
            self._m.half()
        self.name = name
        self.dim = int(self._m.get_sentence_embedding_dimension() or 0)
        self._qp, self._pp = query_prefix, passage_prefix

    def embed(self, texts: list[str], is_query: bool = False) -> list[list[float]]:
        pre = self._qp if is_query else self._pp
        arr = self._m.encode([pre + t for t in texts], normalize_embeddings=True, batch_size=16, show_progress_bar=False)
        return [list(map(float, row)) for row in arr]


def make_embedder(kind: str) -> Any:
    if kind == "hash":
        return HashEmbedder()
    if kind == "bge-m3":
        return SentenceTransformerEmbedder("BAAI/bge-m3", "bge-m3")
    if kind == "e5":
        return SentenceTransformerEmbedder("intfloat/multilingual-e5-base", "multilingual-e5-base", "query: ", "passage: ")
    raise ValueError(f"unknown embedder {kind!r}")
