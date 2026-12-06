from evaluate import generate_questions
from evaluate.generate_questions import valid_question


def test_sensemaking_filter_requires_cross_collection_context():
    valid = (
        "How do recurring ideas across different guests connect their perspectives "
        "on technology and society?"
    )
    assert valid_question(valid, [])
    assert not valid_question(
        "What happened in this episode and how did the guest respond to it?",
        [],
    )
    assert not valid_question(
        "Across multiple interviews, what recurring themes show what the guest values "
        "when discussing technology and society?",
        [],
    )
    assert not valid_question(valid, [valid])
    too_long = (
        "How do recurring ideas across different guests connect their perspectives "
        "on technology and society? "
    ) * 5
    assert not valid_question(too_long, [])


def test_load_topics_uses_extracted_graph_entities(monkeypatch):
    class FakeGraphDB:
        def execute(self, query):
            assert "ORDER BY e.mentions DESC" in query
            return [{"topic": "Ada Lovelace"}, {"topic": "Pascal"}]

        def close(self):
            pass

    monkeypatch.setattr(generate_questions, "GraphDB", FakeGraphDB)
    assert generate_questions.load_topics() == ["Ada Lovelace", "Pascal"]
