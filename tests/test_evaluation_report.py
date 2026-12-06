from evaluate import report


def test_report_marks_missing_measurements_and_no_judges(tmp_path, monkeypatch):
    evaluate_dir = tmp_path / "evaluate"
    (evaluate_dir / "results").mkdir(parents=True)
    monkeypatch.setattr(report, "EVALUATE_DIR", evaluate_dir)

    text = report.build_report()
    assert "Chưa chạy" in text
    assert "không thực hiện đánh giá chất lượng bằng giám khảo" in text
    assert "chỉ số thay thế" in text
