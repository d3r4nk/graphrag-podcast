import json

from evaluate import report


def test_report_renders_graph_levels_and_unverified_reference(tmp_path, monkeypatch):
    evaluate_dir = tmp_path / "evaluate"
    evaluate_dir.mkdir()
    results = evaluate_dir / "results"
    results.mkdir()
    monkeypatch.setattr(report, "EVALUATE_DIR", evaluate_dir)
    graph = {
        "levels": {
            "C0": {
                "communities": 2,
                "report_tokens": 40,
                "ratio_to_source_tokens": 0.1,
            }
        },
        "neo4j_nodes": 10,
        "neo4j_relationships": 8,
    }
    aggregate = {"comparisons": {}, "swapped_pair_count": 0, "swap_consistency": {}}
    reference = {"verified": False, "win_rate_ranges": {"podcast": {}}}
    (results / "graph_stats.json").write_text(json.dumps(graph), encoding="utf-8")
    (results / "aggregate.json").write_text(json.dumps(aggregate), encoding="utf-8")
    (evaluate_dir / "paper_reference.json").write_text(
        json.dumps(reference), encoding="utf-8"
    )

    text = report.build_report()
    assert "| C0 | 2 | 40 | 0.1 |" in text
    assert "verified=false" in text
