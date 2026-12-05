from data.src.eval_chunk_size import hit_and_mrr, select_size
import numpy as np


def _row(size, hit, mrr, hit_low, hit_high, mrr_low, mrr_high):
    return {
        "chunk_size": size, "k": 4, "hit": hit, "mrr": mrr,
        "hit_ci_low": hit_low, "hit_ci_high": hit_high,
        "mrr_ci_low": mrr_low, "mrr_ci_high": mrr_high,
    }


def test_hit_and_mrr_accept_partial_answer_span_overlap():
    question = {"doc_id": "ep_1", "char_start": 20, "char_end": 40}
    chunks = [
        {"doc_id": "ep_1", "char_start": 39, "char_end": 60},
        {"doc_id": "ep_2", "char_start": 15, "char_end": 45},
    ]
    vectors = np.asarray([[1.0, 0.0], [0.0, 1.0]])
    assert hit_and_mrr(question, chunks, vectors, np.asarray([1.0, 0.0]), 2) == (1.0, 1.0)


def test_selection_prefers_smallest_size_with_both_best_metrics():
    rows = [
        _row(100, 0.9, 0.8, 0.8, 1, 0.7, 0.9),
        _row(200, 1, 1, 0.9, 1, 0.9, 1),
        _row(300, 1, 1, 0.9, 1, 0.9, 1),
    ]
    selection = select_size(rows, 4, 0.0)
    assert selection["selected_size"] == 200
    assert not selection["used_fallback_rule"]


def test_selection_uses_ci_fallback_when_best_metrics_do_not_coincide():
    rows = [
        _row(100, 1, 0.96, 0.9, 1, 0.9, 0.98),
        _row(200, 0.9, 1, 0.8, 1, 0.95, 1),
        _row(300, 0.8, 0.5, 0.7, 0.9, 0.4, 0.6),
    ]
    selection = select_size(rows, 4, 0.0)
    assert selection["selected_size"] == 100
    assert selection["used_fallback_rule"]
