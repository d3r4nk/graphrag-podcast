from backend.indexing.pipeline import _report_level_stats


def test_report_level_statistics_keep_existing_paper_level_labels():
    stats = _report_level_stats(
        [
            {
                "level": "C0",
                "title": "Coarse",
                "summary": "Summary",
                "findings": [{"summary": "Finding", "explanation": "Evidence"}],
            },
            {
                "level": "C1",
                "title": "Fine",
                "summary": "Summary",
                "findings": [],
            },
        ],
        total_source_tokens=100,
    )

    assert set(stats) == {"C0", "C1"}
    assert stats["C0"]["communities"] == 1
    assert stats["C0"]["report_tokens"] > 0
    assert stats["C0"]["ratio_to_source_tokens"] == stats["C0"]["report_tokens"] / 100
