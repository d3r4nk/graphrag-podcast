from backend.indexing.graph_build import build_entity_graph, normalize_name


def test_entity_merge_and_relation_weights():
    extractions = [
        {
            "entities": [
                {"name": "The OpenAI", "type": "organization", "description": "AI lab"},
                {"name": "GPT-4", "type": "technology", "description": "language model"},
            ],
            "relationships": [{
                "source": "The OpenAI", "target": "GPT-4",
                "description": "developed", "strength": 7,
            }],
        },
        {
            "entities": [
                {"name": "OpenAI", "type": "organization", "description": "research company"},
                {"name": "GPT-4", "type": "technology", "description": "model"},
            ],
            "relationships": [{
                "source": "OpenAI", "target": "GPT-4",
                "description": "created", "strength": 5,
            }],
        },
    ]
    graph, entities, edges = build_entity_graph(extractions)
    assert normalize_name("The OpenAI") == "openai"
    assert len(entities) == 2
    assert entities["openai"]["mentions"] == 2
    assert graph.number_of_edges() == 1
    assert edges[0]["weight"] == 12
    assert "research company" in entities["openai"]["description"]
