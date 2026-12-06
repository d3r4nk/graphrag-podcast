import json

import pytest

from evaluate.compare_cheap import (
    count_distinct_entity_mentions,
    diversity_by_answer,
    holm_adjust,
    load_answers,
    mean_pairwise_cosine_distance,
    mentions_per_100_words,
    paired_wilcoxon,
    select_qualitative_examples,
)


def test_load_answers_excludes_nonempty_error_rows(tmp_path):
    (tmp_path / "ss.jsonl").write_text(
        "\n".join([
            json.dumps({"question_id": "q1", "text": "valid", "error": ""}),
            json.dumps({"question_id": "q2", "text": "", "error": "failed"}),
        ]),
        encoding="utf-8",
    )

    answers, excluded, missing = load_answers(tmp_path, ("ss", "c0"))

    assert list(answers["ss"]) == ["q1"]
    assert excluded == {"ss": 1, "c0": 0}
    assert missing == ["c0"]


def test_entity_mentions_match_case_insensitive_whole_names():
    text = "Ann met Joanne in New York, then returned to NEW YORK."

    assert count_distinct_entity_mentions(
        text, ["Ann", "ann", "Jo", "New York", "York"]
    ) == 3


def test_entity_mentions_per_100_words_uses_unique_entity_count():
    text = "Ada " + ("word " * 98) + "Lovelace"

    assert mentions_per_100_words(1, len(text.split())) == pytest.approx(1.0)
    assert mentions_per_100_words(0, 0) is None


def test_sentence_diversity_matches_hand_calculated_cosine_distances():
    vectors = [[1, 0], [0, 1], [-1, 0]]
    records = [{"question_id": "q1", "text": "A. B. C."}]
    seen_sentences = []

    def fake_embed(sentences):
        seen_sentences.extend(sentences)
        return vectors

    diversity = diversity_by_answer(records, fake_embed)

    assert seen_sentences == ["A.", "B.", "C."]
    assert diversity["q1"] == pytest.approx(4 / 3)
    assert mean_pairwise_cosine_distance([[1, 0]]) is None


def test_wilcoxon_and_holm_adjustment_on_small_known_samples():
    all_positive = paired_wilcoxon([2, 4, 6], [1, 2, 3])
    balanced = paired_wilcoxon([0, 0, 6], [1, 2, 3])

    assert all_positive["n"] == 3
    assert all_positive["p_value"] == pytest.approx(0.25)
    assert all_positive["rank_biserial"] == pytest.approx(1.0)
    assert balanced["p_value"] == pytest.approx(1.0)
    assert balanced["rank_biserial"] == pytest.approx(0.0)
    assert holm_adjust([all_positive["p_value"], balanced["p_value"]]) == pytest.approx(
        [0.5, 1.0]
    )


def test_qualitative_selection_follows_fixed_entity_and_median_rules():
    question_lengths = [1, 2, 20, 10, 4]
    differences = [5, 0, -2, 1, 2]
    answers = {condition: {} for condition in ("ss", "c0", "c2")}
    for index, (length, difference) in enumerate(zip(question_lengths, differences), 1):
        question_id = f"q{index}"
        question = " ".join(["word"] * length)
        answers["ss"][question_id] = {"question": question, "distinct_entities": 2}
        answers["c0"][question_id] = {
            "question": question,
            "distinct_entities": 2 + difference,
        }
        answers["c2"][question_id] = {"question": question, "text": f"answer {index}"}

    selected = select_qualitative_examples(answers)

    assert [item["question_id"] for item in selected] == ["q1", "q2", "q5"]
    assert selected[0]["selection_rule"].startswith("Chênh lệch số thực thể lớn nhất")
    assert selected[1]["selection_rule"].startswith("Chênh lệch số thực thể nhỏ nhất")
    assert selected[2]["selection_rule"] == "Số từ câu hỏi gần trung vị nhất"
