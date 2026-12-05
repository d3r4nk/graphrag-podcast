import json

import data.src.build_chunks as build_chunks


def test_chunk_build_statistics_match_each_output(tmp_path, monkeypatch):
    monkeypatch.setattr(build_chunks, "PROCESSED_DIR", tmp_path)
    docs = [{"doc_id": "ep_001", "text": "A useful sentence. " * 300, "n_tokens": 1500}]
    small, small_stats = build_chunks.write_chunks(docs, 100, 10, "small.jsonl")
    large, large_stats = build_chunks.write_chunks(docs, 300, 30, "large.jsonl")
    assert small_stats["n_chunks"] != large_stats["n_chunks"]
    assert small_stats["file"] == "small.jsonl"
    assert large_stats["file"] == "large.jsonl"
    assert sum(1 for _ in (tmp_path / "small.jsonl").open(encoding="utf-8")) == len(small)
    assert sum(1 for _ in (tmp_path / "large.jsonl").open(encoding="utf-8")) == len(large)
