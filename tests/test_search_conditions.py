from types import SimpleNamespace

from backend.service_impl import GraphRAGService


class FakeClient:
    def __init__(self):
        self.calls = 0
        self.requests = []

    def chat(self, **kwargs):
        self.calls += 1
        self.requests.append(kwargs)
        text = "Evidence supports a broad answer. Useful score: 85"
        return SimpleNamespace(message=SimpleNamespace(content=text))


def test_map_reduce_respects_context_groups_and_answer_contract():
    service = GraphRAGService.__new__(GraphRAGService)
    service.client = FakeClient()
    items = [
        {"community_id": f"c{i}", "title": f"Topic {i}", "summary": "x" * 30000}
        for i in range(2)
    ]
    answer, context, calls, tokens = service._map_reduce(
        "How do recurring ideas connect?", items, "community"
    )
    assert answer.startswith("Evidence supports")
    assert len(context) == 2
    assert calls == 3
    assert tokens > 0


def test_map_reduce_preserves_exact_name_spelling_instruction_in_every_pass():
    service = GraphRAGService.__new__(GraphRAGService)
    service.client = FakeClient()
    items = [
        {
            "community_id": "c0",
            "title": "Programming languages",
            "summary": "Anders Hejlsberg created Turbo Pascal.",
        }
    ]

    service._map_reduce("What did Anders Hejlsberg create?", items, "community")

    assert service.client.calls == 2
    for request in service.client.requests:
        system_message = request["messages"][0]["content"]
        assert "Copy every proper name exactly as spelled" in system_message
