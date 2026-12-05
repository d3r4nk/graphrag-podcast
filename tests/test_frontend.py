from backend.fake_service import FakeService
from frontend.app import create_app


def test_frontend_pages_use_fake_service():
    client = create_app(FakeService()).test_client()
    for path in ("/", "/data", "/chunk-size", "/ask", "/healthz"):
        assert client.get(path).status_code == 200

    response = client.post(
        "/ask", data={"question": "What did the speakers discuss?", "conditions": ["ss"]}
    )
    assert response.status_code == 200
    assert b"Example response" in response.data
