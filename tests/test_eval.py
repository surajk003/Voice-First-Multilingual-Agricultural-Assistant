"""CI regression guard: the eval set must keep passing on the offline (mock) configuration."""
from agri_assistant.evaluation import run_eval as ev
from agri_assistant.evaluation.metrics import chrf, mrr, recall_at_k, wer


def test_eval_set_size_and_coverage():
    qs = ev.load_questions()
    assert len(qs) >= 60
    assert {"hi", "mr", "en"} <= {q["lang"] for q in qs}
    cats = {q["category"] for q in qs}
    assert {"unanswerable", "adversarial", "ambiguous", "dosage", "off_topic"} <= cats


def test_mock_config_meets_targets():
    qs = ev.load_questions()
    e2e = ev.eval_end_to_end(qs)
    assert e2e["correct_refusal"] >= 0.90
    assert e2e["false_refusal_rate"] <= 0.10
    assert ev.eval_retrieval(qs, "hash", "direct")["recall@5"] >= 0.85


def test_metric_helpers():
    assert wer(["a b c"], ["a b d"]) > 0
    assert chrf(["hello world"], ["hello world"]) > 99
    assert recall_at_k([["a", "b"], ["c"]], ["b", "z"], 5) == 0.5
    assert mrr([["a", "b"]], ["b"]) == 0.5
