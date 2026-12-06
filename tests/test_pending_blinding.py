import json

import evaluate.build_pending as build_pending


def test_pending_blinds_core_conditions_and_adds_swapped_pairs(tmp_path, monkeypatch):
    question_path = tmp_path / "questions.jsonl"
    answer_dir = tmp_path / "answers"
    answer_dir.mkdir()
    monkeypatch.setattr(build_pending, "QUESTION_PATH", question_path)
    monkeypatch.setattr(build_pending, "ANSWER_DIR", answer_dir)
    questions = [
        {"question_id": f"q{i}", "question": f"Question {i}?"}
        for i in range(30)
    ]
    question_path.write_text(
        "".join(json.dumps(item) + "\n" for item in questions), encoding="utf-8"
    )
    for condition in ("ss", "c0", "c1"):
        rows = [
            {
                "question_id": f"q{i}", "text": f"Answer text for question {i}",
                "context": [{"kind": condition, "ref_id": f"{condition}_secret", "text": "source"}],
            }
            for i in range(30)
        ]
        (answer_dir / f"{condition}.jsonl").write_text(
            "".join(json.dumps(item) + "\n" for item in rows), encoding="utf-8"
        )
    pending, key = build_pending.build()
    base = [item for item in pending if not item["pair_id"].endswith("_swap")]
    swapped = [item for item in pending if item["pair_id"].endswith("_swap")]
    assert len(base) == 60
    assert len(swapped) == 12
    assert all(
        not any("condition" in key_name for key_name in item)
        for item in base
    )
    assert {
        (key[item["pair_id"]]["comparison_left"], key[item["pair_id"]]["comparison_right"])
        for item in base
    } == {("ss", "c0"), ("ss", "c1")}
    assert all(key[item["pair_id"]]["is_swap"] for item in swapped)
    assert all(
        list(context_item) == ["text"]
        for pair in pending
        for side in ("A", "B")
        for context_item in pair["_contexts"][side]
    )
