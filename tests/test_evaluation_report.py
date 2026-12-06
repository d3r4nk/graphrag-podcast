import json

from evaluate import report


def _comparison_data():
    summary = {"n": 2, "mean": 3.0, "std": 1.0}
    table_c = {
        metric: summary
        for metric in (
            "distinct_entities",
            "entities_per_100_words",
            "sentence_count",
            "sentence_diversity",
        )
    }
    return {
        "question_count": 30,
        "questions_reviewed": False,
        "excluded_error_counts": {"ss": 0},
        "missing_conditions": ["c3"],
        "table_a": {
            "source_chunks": 4,
            "source_tokens": 40,
            "token_count_method": "data.src.tokens.count_tokens, tiktoken cl100k_base",
            "paper_source_tokens": 100,
            "graph": {
                "nodes": 10,
                "related_relationships": 5,
                "entities": 3,
                "related_per_node": 0.5,
                "levels": {
                    "C0": {
                        "communities": 2,
                        "report_tokens": 20,
                        "ratio_to_source_tokens": 0.5,
                    }
                },
            },
            "paper_reference": {
                "verified": False,
                "levels": {"C0": {"communities": 1, "tokens": 10, "ratio": 0.1}},
            },
        },
        "table_b": {
            "ss": {
                "ctx_tokens": summary,
                "llm_calls": summary,
                "seconds": summary,
                "word_count": summary,
            }
        },
        "table_c": {"ss": table_c},
        "wilcoxon_tests": [],
        "figures": {
            "context_tokens": "figures/context_tokens.png",
            "entity_mentions": "figures/entity_mentions.png",
        },
    }


def test_report_marks_missing_measurements_and_no_judges(tmp_path, monkeypatch):
    evaluate_dir = tmp_path / "evaluate"
    (evaluate_dir / "results").mkdir(parents=True)
    monkeypatch.setattr(report, "EVALUATE_DIR", evaluate_dir)

    text = report.build_report()

    assert "Chưa chạy" in text
    assert "không thực hiện đánh giá chất lượng bằng giám khảo" in text
    assert "chỉ số thay thế" in text


def test_report_renders_setup_tables_and_limitations(tmp_path, monkeypatch):
    evaluate_dir = tmp_path / "evaluate"
    results = evaluate_dir / "results"
    questions = evaluate_dir / "questions"
    results.mkdir(parents=True)
    questions.mkdir()
    monkeypatch.setattr(report, "EVALUATE_DIR", evaluate_dir)
    (results / "compare_cheap.json").write_text(
        json.dumps(_comparison_data()), encoding="utf-8"
    )
    (questions / "sensemaking_30.jsonl").write_text(
        json.dumps({"question_id": "q1", "reviewed": False}) + "\n",
        encoding="utf-8",
    )

    text = report.build_report()

    assert "## Khác biệt thiết lập so với bài báo" in text
    assert "## Bảng A. Quy mô đồ thị và token báo cáo" in text
    assert "## Bảng B. Chi phí và độ dài câu trả lời" in text
    assert "## Bảng C. Chỉ số thay thế" in text
    assert "verified=false" in text
    assert "chưa được người duyệt" in text
    assert "chỉ số thay thế không đo chất lượng câu trả lời" in text
    assert "figures/context_tokens.png" in text
    assert "qualitative_examples.md" in text
