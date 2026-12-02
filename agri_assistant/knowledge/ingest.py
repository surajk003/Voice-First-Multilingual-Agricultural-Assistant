"""Knowledge ingestion: parse -> clean -> structure-aware chunk -> metadata -> dedupe -> version.

Only chunks whose approval_status is in the allowed set are retrievable (enforced in retrieval).
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from agri_assistant.types import Chunk

REQUIRED_META = (
    "source", "publisher", "crop", "state", "language", "season",
    "publication_date", "version", "licence", "approval_status",
)
VALID_APPROVAL = ("pending", "approved", "rejected", "sample", "superseded")


def parse_front_matter(text: str) -> tuple[dict[str, str], str]:
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text.replace("\r\n", "\n"), re.S)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta, m.group(2)


def clean_text(text: str) -> str:
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_pdf_text(path: Path) -> str:  # pragma: no cover - needs PyMuPDF + real PDFs
    """PDF parsing via PyMuPDF with OCR fallback for scanned pages. Needs `pip install .[models]`."""
    try:
        import fitz
    except ImportError as e:
        raise RuntimeError("PyMuPDF not installed: pip install .[models]") from e
    parts = []
    with fitz.open(path) as doc:
        for page in doc:
            t = page.get_text()
            if len(t.strip()) < 20:  # likely scanned -> OCR fallback
                t = _ocr_page(page)
            parts.append(t)
    return "\n".join(parts)


def _ocr_page(page: Any) -> str:  # pragma: no cover
    try:
        import io

        import pytesseract
        from PIL import Image

        pix = page.get_pixmap(dpi=200)
        return str(pytesseract.image_to_string(Image.open(io.BytesIO(pix.tobytes("png"))), lang="hin+mar+eng"))
    except ImportError:
        return ""


def chunk_by_structure(body: str, max_chars: int = 600) -> list[tuple[str, str]]:
    """Split on markdown headings; split overlong sections on sentence boundaries. Returns (heading, text)."""
    sections: list[tuple[str, list[str]]] = [("", [])]
    for line in body.splitlines():
        if line.startswith("#"):
            sections.append((line.lstrip("# ").strip(), []))
        else:
            sections[-1][1].append(line)
    out: list[tuple[str, str]] = []
    for heading, lines in sections:
        text = clean_text("\n".join(lines))
        if not text:
            continue
        if len(text) <= max_chars:
            out.append((heading, text))
            continue
        cur = ""
        for s in re.split(r"(?<=[.!?।])\s+", text):
            if cur and len(cur) + len(s) > max_chars:
                out.append((heading, cur.strip()))
                cur = ""
            cur += s + " "
        if cur.strip():
            out.append((heading, cur.strip()))
    return out


def _shingles(text: str, n: int = 5) -> set[str]:
    t = re.sub(r"\s+", " ", text.lower())
    return {t[i : i + n] for i in range(max(1, len(t) - n + 1))}


def near_duplicate(a: str, b: str, threshold: float = 0.9) -> bool:
    sa, sb = _shingles(a), _shingles(b)
    return len(sa & sb) / max(1, len(sa | sb)) >= threshold


class _DupIndex:
    """Min-hash style candidate index so near-duplicate checks stay fast on thousands of chunks."""

    K = 8

    def __init__(self) -> None:
        self.sh: list[set[str]] = []
        self.chunks: list[Chunk] = []
        self.buckets: dict[tuple[str, str], list[int]] = {}

    def _keys(self, lang: str, sh: set[str]) -> list[tuple[str, str]]:
        return [(lang, h) for h in sorted(sh)[: self.K]]

    def find(self, c: Chunk, threshold: float = 0.9) -> Chunk | None:
        sh = _shingles(c.text)
        lang = c.metadata["language"]
        seen: set[int] = set()
        for k in self._keys(lang, sh):
            for i in self.buckets.get(k, []):
                if i in seen:
                    continue
                seen.add(i)
                if len(sh & self.sh[i]) / max(1, len(sh | self.sh[i])) >= threshold:
                    return self.chunks[i]
        return None

    def add(self, c: Chunk) -> None:
        sh = _shingles(c.text)
        self.sh.append(sh)
        self.chunks.append(c)
        for k in self._keys(c.metadata["language"], sh):
            self.buckets.setdefault(k, []).append(len(self.chunks) - 1)


@dataclass
class IngestReport:
    chunks: list[Chunk] = field(default_factory=list)
    skipped_duplicates: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def ingest_file(path: Path, overrides: dict[str, str] | None = None) -> tuple[list[Chunk], list[str]]:
    raw = path.read_text(encoding="utf-8") if path.suffix in (".md", ".txt") else extract_pdf_text(path)
    meta, body = parse_front_matter(raw)
    meta = {**meta, **(overrides or {})}
    problems = [f"{path.name}: missing metadata '{k}'" for k in REQUIRED_META if k not in meta]
    if "approval_status" in meta and meta["approval_status"] not in VALID_APPROVAL:
        problems.append(f"{path.name}: invalid approval_status {meta['approval_status']!r}")
    if problems:
        return [], problems
    doc_id = hashlib.sha1(f"{meta['source']}|{meta['language']}".encode()).hexdigest()[:10]
    chunks = [
        Chunk(id=f"{doc_id}-{i}", text=text,
              metadata={**meta, "heading": heading, "doc_id": doc_id, "file": path.name})
        for i, (heading, text) in enumerate(chunk_by_structure(clean_text(body)))
    ]
    return chunks, []


def ingest_dir(directory: Path | str, existing: list[Chunk] | None = None) -> IngestReport:
    """Ingest .md/.txt/.pdf files. Exact (hash) and near duplicates are skipped; a higher version supersedes."""
    rep = IngestReport()
    seen_hash = {c.metadata.get("hash", "") for c in (existing or [])}
    index = _DupIndex()
    for c in existing or []:
        index.add(c)
    for path in sorted(Path(directory).iterdir()):
        if path.suffix not in (".md", ".txt", ".pdf") or path.name.lower() == "readme.md":
            continue
        chunks, problems = ingest_file(path)
        rep.errors += problems
        for c in chunks:
            h = hashlib.sha256(c.text.encode()).hexdigest()
            c.metadata["hash"] = h
            if h in seen_hash:
                rep.skipped_duplicates.append(c.id)
                continue
            dup = index.find(c)
            if dup is not None:
                if int(c.metadata["version"]) > int(dup.metadata["version"]):
                    dup.metadata["approval_status"] = "superseded"  # old version no longer retrievable
                else:
                    rep.skipped_duplicates.append(c.id)
                    continue
            seen_hash.add(h)
            index.add(c)
            rep.chunks.append(c)
    return rep
