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
    for path in ("/", "/data", "/chunk-size", "/ask", "/healthz", "/graph", "/evaluation"):
        assert client.get(path).status_code == 200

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
