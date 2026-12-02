"""Eval-set integrity + metric helpers (the full benchmark run is `python -m agri_assistant.evaluation.run_eval`)."""
from agri_assistant.evaluation import run_eval as ev
from agri_assistant.evaluation.metrics import chrf, mrr, recall_at_k, wer


def test_eval_set_size_and_coverage():
    qs = ev.load_questions()
    ans = [q for q in qs if q["expected_action"] == "ANSWER"]
    assert len(ans) >= 60 and len(qs) - len(ans) >= 40
    assert {"hi", "mr", "en"} <= {q["lang"] for q in qs}
    assert {"tuning", "test"} == {q["split"] for q in qs}
    cats = {q["category"] for q in qs}
    assert {"unanswerable", "adversarial", "ambiguous", "dosage_not_covered", "off_topic", "dosage_covered"} <= cats


def test_translations_of_a_topic_share_a_split():
    qs = ev.load_questions()
    by_topic: dict[int, set] = {}
    for q in qs:
        by_topic.setdefault(q["group"], set()).add(q["split"])
    assert all(len(v) == 1 for v in by_topic.values())


def test_metric_helpers():
    assert wer(["a b c"], ["a b d"]) > 0
    assert chrf(["hello world"], ["hello world"]) > 99
    assert recall_at_k([["a", "b"], ["c"]], ["b", "z"], 5) == 0.5
    assert mrr([["a", "b"]], ["b"]) == 0.5
