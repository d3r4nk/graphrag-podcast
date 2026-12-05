import json

import evaluate.aggregate as aggregate


def test_aggregate_scores_ties_and_swapped_consistency(tmp_path, monkeypatch):
    work = tmp_path / "work"
    results = tmp_path / "results"
    work.mkdir()
    monkeypatch.setattr(aggregate, "WORK_DIR", work)
    monkeypatch.setattr(aggregate, "RESULTS_DIR", results)
    key = {
        "p1": {"left_condition": "c0", "right_condition": "ss", "comparison_left": "c0", "comparison_right": "ss", "is_swap": False, "base_pair_id": "p1"},
        "p2": {"left_condition": "ss", "right_condition": "c0", "comparison_left": "c0", "comparison_right": "ss", "is_swap": False, "base_pair_id": "p2"},
        "p1_swap": {"left_condition": "ss", "right_condition": "c0", "comparison_left": "c0", "comparison_right": "ss", "is_swap": True, "base_pair_id": "p1"},
    }
    (work / "key.json").write_text(json.dumps(key), encoding="utf-8")
    pending = [{"pair_id": pair_id} for pair_id in key]
    (work / "pending.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in pending), encoding="utf-8"
    )

    def verdict(pair_id, winner):
        return {
            "pair_id": pair_id,
            "criteria": {
                name: {"winner": winner, "reason": "Evidence comparison"}
                for name in aggregate.CRITERIA
            },
        }

    judgments = [verdict("p1", "A"), verdict("p2", "tie"), verdict("p1_swap", "B")]
    (work / "verdicts.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in judgments), encoding="utf-8"
    )
    result = aggregate.aggregate()
    metric = result["comparisons"]["c0_vs_ss"]["criteria"]["comprehensiveness"]
    assert metric["left_wins"] == 1
    assert metric["ties"] == 1
    assert metric["left_win_rate"] == 0.75
    assert result["swap_consistency"]["comprehensiveness"] == 1.0
