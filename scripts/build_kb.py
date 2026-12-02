"""Convert the downloaded PDFs in data/raw/ into data/kb/*.md (front-matter metadata + '## Page N' headings),
using the metadata and approval status in data/sources.json. The normal ingestion pipeline then chunks them.

    python scripts/build_kb.py
"""
import json
import re
import sys
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parents[1]
KB = ROOT / "data" / "kb"


def clean_page(t: str) -> str:
    t = t.replace("­", "").replace("\x0c", " ")
    t = re.sub(r"-\n(?=[a-z])", "", t)  # de-hyphenate line wraps
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n\s*•?\s*\n", "\n", t)
    t = re.sub(r"(?<![.!?।:])\n(?!\n)", " ", t)  # join wrapped lines inside a paragraph
    return t.strip()


def main() -> None:
    KB.mkdir(parents=True, exist_ok=True)
    for old in KB.glob("*.md"):
        old.unlink()
    srcs = json.loads((ROOT / "data" / "sources.json").read_text(encoding="utf-8"))
    report = []
    for s in srcs:
        f = ROOT / "data" / "raw" / s["file"]
        if not f.exists():
            report.append((s["file"], "missing"))
            continue
        doc = pymupdf.open(f)
        parts = []
        for i, page in enumerate(doc, 1):
            txt = clean_page(page.get_text())
            if len(txt) > 80:
                parts.append(f"## Page {i}\n{txt}")
        if not parts:
            report.append((s["file"], "no text (scanned? needs OCR)"))
            continue
        meta = {
            "source": s["source"], "publisher": s["publisher"], "crop": s["crop"], "state": s["state"],
            "language": s["language"], "season": s["season"], "publication_date": s.get("publication_date", "unknown"),
            "version": "1", "licence": s.get("licence", "TO VERIFY (see docs/data_source_register.md)"),
            "approval_status": s["approval_status"], "topic": s["topic"], "url": s["url"],
        }
        head = "\n".join(f"{k}: {v}" for k, v in meta.items())
        (KB / f"{s['topic']}_{s['language']}.md").write_text(f"---\n{head}\n---\n# {s['source']}\n" + "\n".join(parts), encoding="utf-8")
        report.append((s["file"], f"ok {len(parts)} pages"))
    for r in report:
        print(*r)
    sys.stdout.flush()


if __name__ == "__main__":
    main()
