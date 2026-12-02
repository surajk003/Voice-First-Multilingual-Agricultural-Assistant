"""Vector stores with metadata filtering and embedding-version tracking.

`InMemoryStore` is the default (laptop/CI). `QdrantStore` is the production adapter (needs a running Qdrant
and `qdrant-client`; not exercised in CI).
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from agri_assistant.types import Chunk

Filter = Callable[[Chunk], bool]


class InMemoryStore:
    def __init__(self, embedder_name: str):
        self.embedder_name = embedder_name  # embedding version: refuse to mix vectors from different models
        self._chunks: list[Chunk] = []
        self._vecs: list[list[float]] = []
        self._mat: Any = None

    def add(self, chunks: list[Chunk], vectors: list[list[float]], embedder_name: str) -> None:
        if embedder_name != self.embedder_name:
            raise ValueError(f"embedding version mismatch: store={self.embedder_name} new={embedder_name}")
        self._chunks += chunks
        self._vecs += vectors

    def chunks(self) -> list[Chunk]:
        return list(self._chunks)

    def search(self, qvec: list[float], k: int, flt: Filter | None = None) -> list[tuple[Chunk, float]]:
        try:
            import numpy as np
        except ImportError:
            np = None  # type: ignore[assignment]
        idx = [i for i, c in enumerate(self._chunks) if not flt or flt(c)]
        if not idx:
            return []
        if np is not None:
            if self._mat is None or self._mat.shape[0] != len(self._vecs):
                self._mat = np.asarray(self._vecs, dtype="float32")
            sims = self._mat[idx] @ np.asarray(qvec, dtype="float32")
            top = np.argsort(-sims)[:k]
            return [(self._chunks[idx[int(j)]], float(sims[int(j)])) for j in top]
        scored = [(self._chunks[i], sum(a * b for a, b in zip(qvec, self._vecs[i], strict=True))) for i in idx]
        scored.sort(key=lambda x: -x[1])
        return scored[:k]


class QdrantStore:  # pragma: no cover - requires Qdrant server
    def __init__(self, url: str, embedder_name: str, dim: int, collection: str = "agri_kb"):
        from qdrant_client import QdrantClient
        from qdrant_client.models import Distance, VectorParams

        self.embedder_name = embedder_name
        self.collection = f"{collection}__{embedder_name}"  # one collection per embedding version
        self.client: Any = QdrantClient(url=url)
        if self.client.collection_exists(self.collection):  # rebuilt from approved files on every (re)load
            self.client.delete_collection(self.collection)
        self.client.create_collection(self.collection, vectors_config=VectorParams(size=dim, distance=Distance.COSINE))
        self._by_id: dict[int, Chunk] = {}

    def add(self, chunks: list[Chunk], vectors: list[list[float]], embedder_name: str) -> None:
        from qdrant_client.models import PointStruct

        if embedder_name != self.embedder_name:
            raise ValueError("embedding version mismatch")
        pts = []
        for c, v in zip(chunks, vectors, strict=True):
            pid = len(self._by_id)
            self._by_id[pid] = c
            pts.append(PointStruct(id=pid, vector=v, payload={"chunk_id": c.id, "text": c.text, **c.metadata}))
        self.client.upsert(self.collection, pts)

    def chunks(self) -> list[Chunk]:
        return list(self._by_id.values())

    def search(self, qvec: list[float], k: int, flt: Filter | None = None) -> list[tuple[Chunk, float]]:
        hits = self.client.search(self.collection, query_vector=qvec, limit=k * 4)
        out = [(self._by_id[h.id], float(h.score)) for h in hits if h.id in self._by_id]
        return [(c, s) for c, s in out if not flt or flt(c)][:k]
