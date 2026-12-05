from types import SimpleNamespace

from backend.service_impl import GraphRAGService


class FakeClient:
    def __init__(self):
        self.calls = 0

    def chat(self, **kwargs):
        self.calls += 1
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
