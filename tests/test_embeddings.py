from types import SimpleNamespace

from backend.indexing import embed


def test_embedding_cache_reports_only_new_model_calls(tmp_path, monkeypatch):
    class FakeClient:
        calls = 0

        def __init__(self, **kwargs):
            pass

        def embed(self, model, input):
            self.calls += 1
            return SimpleNamespace(embeddings=[[0.0] * 1024 for _ in input])

    monkeypatch.setattr(embed, "CACHE", tmp_path / "embeddings.json")
    monkeypatch.setattr(embed.ollama, "Client", FakeClient)
    chunks = [{"text": "first"}, {"text": "second"}]

    vectors, calls = embed.embed_chunks(chunks)
    cached_vectors, cached_calls = embed.embed_chunks(chunks)

    assert len(vectors) == 2
    assert calls == 1
    assert cached_vectors == vectors
    assert cached_calls == 0
