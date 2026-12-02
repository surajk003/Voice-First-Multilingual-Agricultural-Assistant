from pathlib import Path

from agri_assistant.knowledge.ingest import chunk_by_structure, ingest_dir, ingest_file, near_duplicate

DOC = """---
source: S
publisher: P
crop: cotton
state: Maharashtra
language: en
season: kharif
publication_date: 2026-01-01
version: {v}
licence: L
approval_status: {a}
---
# T
## A
First sentence here. Second sentence here.
## B
Another section.
"""


def write(tmp: Path, name: str, v=1, a="approved", body=None):
    (tmp / name).write_text((body or DOC).format(v=v, a=a), encoding="utf-8")


def test_structure_aware_chunking():
    ch = chunk_by_structure("# T\n## A\nOne. Two.\n## B\nThree.")
    assert [h for h, _ in ch] == ["A", "B"]


def test_long_section_split_on_sentences():
    ch = chunk_by_structure("## A\n" + " ".join(f"Sentence number {i}." for i in range(60)), max_chars=200)
    assert len(ch) > 3 and all(len(t) <= 260 for _, t in ch)


def test_metadata_required(tmp_path):
    (tmp_path / "bad.md").write_text("---\nsource: x\n---\nbody", encoding="utf-8")
    chunks, problems = ingest_file(tmp_path / "bad.md")
    assert not chunks and any("missing metadata" in p for p in problems)


def test_invalid_approval_status(tmp_path):
    write(tmp_path, "x.md", a="bogus")
    assert ingest_file(tmp_path / "x.md")[1]


def test_exact_duplicate_skipped(tmp_path):
    write(tmp_path, "a.md")
    write(tmp_path, "b.md")
    rep = ingest_dir(tmp_path)
    assert len(rep.skipped_duplicates) >= 2


def test_new_version_supersedes_old(tmp_path):
    write(tmp_path, "a.md", v=1)
    first = ingest_dir(tmp_path).chunks
    (tmp_path / "a.md").unlink()
    write(tmp_path, "b.md", v=2, body=DOC.replace("Second sentence here.", "Second sentence here!"))
    second = ingest_dir(tmp_path, existing=first)
    assert any(c.metadata["approval_status"] == "superseded" for c in first)
    assert second.chunks


def test_near_duplicate():
    assert near_duplicate("cotton leaf yellowing causes water stress", "cotton leaf yellowing causes water stress.")
    assert not near_duplicate("cotton leaf yellowing", "wheat price in pune")


def test_sample_docs_load_and_are_marked_sample():
    rep = ingest_dir(Path(__file__).resolve().parents[1] / "data" / "sample")
    assert not rep.errors and rep.chunks
    assert {c.metadata["approval_status"] for c in rep.chunks} == {"sample"}
