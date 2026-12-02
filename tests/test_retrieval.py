import pytest

from agri_assistant.retrieval.embedders import HashEmbedder
from agri_assistant.retrieval.hybrid import BM25, HybridRetriever, LexicalReranker, expand_query, rrf
from agri_assistant.retrieval.store import InMemoryStore
from agri_assistant.translation.glossary import Glossary
from agri_assistant.types import Chunk


def mk(cid, text, status="approved", state="Maharashtra", crop="cotton", lang="en"):
    return Chunk(cid, text, {"approval_status": status, "state": state, "crop": crop, "language": lang, "heading": ""})


def retriever(chunks, allowed=("approved",)):
    e = HashEmbedder()
    st = InMemoryStore(e.name)
    st.add(chunks, e.embed([c.text for c in chunks]), e.name)
    return HybridRetriever(st, e, LexicalReranker(), Glossary.load(), allowed)


def test_rrf_prefers_items_ranked_by_both():
    s = rrf([["a", "b", "c"], ["b", "a", "d"]])
    assert s["a"] == s["b"] > s["c"]


def test_bm25_ranks_matching_doc_first():
    bm = BM25([mk("1", "cotton leaf yellowing"), mk("2", "wheat sowing time")])
    assert bm.search("cotton yellowing", 2)[0][0].id == "1"


def test_only_approved_is_retrievable():
    r = retriever([mk("1", "cotton yellowing", status="pending"), mk("2", "cotton yellowing", status="sample")])
    assert r.retrieve("cotton yellowing") == []


def test_sample_visible_only_when_allowed():
    r = retriever([mk("1", "cotton yellowing", status="sample")], allowed=("approved", "sample"))
    assert r.retrieve("cotton yellowing")


def test_state_and_crop_filters():
    r = retriever([mk("1", "cotton yellowing causes", state="Punjab"), mk("2", "cotton yellowing causes", state="Maharashtra"),
                   mk("3", "wheat yellowing causes", crop="wheat")])
    ids = [e.chunk.id for e in r.retrieve("yellowing causes", state="Maharashtra", crop="cotton")]
    assert ids == ["2"]


def test_superseded_not_retrievable():
    assert retriever([mk("1", "cotton yellowing", status="superseded")]).retrieve("cotton yellowing") == []


def test_embedding_version_mismatch_rejected():
    st = InMemoryStore("model-a")
    with pytest.raises(ValueError):
        st.add([mk("1", "x")], [[0.0]], "model-b")


def test_query_expansion_adds_cross_language_terms():
    q = expand_query("कापूस पाने पिवळी", Glossary.load())
    assert "cotton" in q and "कपास" in q
