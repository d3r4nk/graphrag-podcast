import json

from backend.indexing.pipeline import _persist_graph


class RecordingDB:
    def __init__(self):
        self.writes = []

    def apply_schema(self):
        pass

    def execute_write(self, query, params=None):
        self.writes.append((query, params))


def test_community_findings_are_serialized_for_neo4j_properties():
    db = RecordingDB()
    graph_data = {
        "entities": [{
            "entity_id": "cpu",
            "name": "CPU",
            "type": "technology",
            "description": "Processor",
            "mentions": 1,
        }],
        "relations": [],
        "extractions": [],
        "communities": [{
            "community_id": "community_0",
            "level": 0,
            "paper_level": 0,
            "title": "Processor",
            "summary": "A processor.",
            "rating": 5,
            "low_quality": False,
            "n_entities": 1,
            "findings": [{"summary": "CPU", "explanation": "A processor."}],
            "isolated": False,
            "members": ["cpu"],
            "parent_id": None,
        }],
    }

    _persist_graph(
        db,
        [{"doc_id": "doc_1", "title": "Episode"}],
        [{
            "chunk_id": "chunk_1",
            "doc_id": "doc_1",
            "index": 0,
            "text": "CPU",
            "n_tokens": 1,
            "char_start": 0,
            "char_end": 3,
        }],
        [[0.0] * 1024],
        graph_data,
    )

    _, params = next(
        (query, params) for query, params in db.writes if "MERGE (c:Community" in query
    )
    row = params["rows"][0]
    community_delete_index = next(
        index for index, (query, _) in enumerate(db.writes)
        if query == "MATCH (c:Community) DETACH DELETE c"
    )
    community_write_index = next(
        index for index, (query, _) in enumerate(db.writes)
        if "MERGE (c:Community" in query
    )
    assert "findings" not in row
    assert json.loads(row["findings_json"]) == graph_data["communities"][0]["findings"]
    assert community_delete_index < community_write_index
