import frontend.app as frontend_app
import evaluate.report as evaluation_report
from backend.fake_service import FakeService
from frontend.app import create_app


def test_frontend_pages_use_fake_service(monkeypatch):
    class FakeGraphDB:
        def execute(self, query, params=None):
            if "labels(n)[0]" in query:
                return [{"label": "Chunk", "count": 1}]
            if "count(r)" in query:
                return [{"count": 1}]
            if "paper_level AS level" in query:
                return [{"level": 0, "count": 1}]
            if "community_id AS community_id" in query:
                return []
            return []

        def close(self):
            pass

    import backend.graphdb

    monkeypatch.setattr(backend.graphdb, "GraphDB", FakeGraphDB)
    client = create_app(FakeService()).test_client()
    for path in ("/", "/data", "/ask", "/healthz", "/graph", "/evaluation"):
        assert client.get(path).status_code == 200
    assert client.get("/chunk-size").status_code == 404

    response = client.post(
        "/ask", data={"question": "What did the speakers discuss?", "conditions": ["ss"]}
    )
    assert response.status_code == 200
    assert b"Example response" in response.data

    invalid_response = client.post(
        "/ask", data={"question": "test", "conditions": ["unknown"]}
    )
    assert invalid_response.status_code == 200
    assert "Điều kiện chưa khả dụng".encode() in invalid_response.data


def test_evaluation_page_renders_tables_and_serves_only_known_figures(tmp_path, monkeypatch):
    evaluate_dir = tmp_path / "evaluate"
    results = evaluate_dir / "results"
    figures = results / "figures"
    figures.mkdir(parents=True)
    (results / "compare_cheap.json").write_text("{}", encoding="utf-8")
    (figures / "context_tokens.png").write_bytes(b"png-data")
    monkeypatch.setattr(frontend_app, "EVALUATE_DIR", evaluate_dir)
    monkeypatch.setattr(evaluation_report, "build_report", lambda: (
        "# Đánh giá\n\n| Bảng A |\n|---|\n| 1 |\n\n"
        "![Token](figures/context_tokens.png)"
    ))
    client = create_app(FakeService()).test_client()

    response = client.get("/evaluation")

    assert response.status_code == 200
    assert b"<table>" in response.data
    assert b'/evaluation/figures/context_tokens.png' in response.data
    assert client.get("/evaluation/figures/context_tokens.png").data == b"png-data"
    assert client.get("/evaluation/figures/unknown.png").status_code == 404
