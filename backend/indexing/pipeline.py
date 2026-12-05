import argparse
import json
import math
import statistics
import time
from pathlib import Path

from backend.graphdb import GraphDB
from backend.indexing.embed import embed_chunks
from backend.indexing.extract import extract_all, load_cache
from backend.indexing.graph_build import build_entity_graph, community_data
from backend.indexing.reports import generate_reports
from config import PROCESSED_DIR, ROOT_DIR
from data.src.tokens import count_tokens


def read_chunks() -> list[dict]:
    path = PROCESSED_DIR / "chunks_paper600.jsonl"
    if not path.exists():
        raise FileNotFoundError(f"Thiếu nguồn paper600: {path}")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _persist_graph(db: GraphDB, docs: list[dict], chunks: list[dict], vectors: list[list[float]],
                   graph_data: dict) -> None:
    db.apply_schema()
    db.execute_write(
        "UNWIND $rows AS row MERGE (d:Document {doc_id: row.doc_id}) "
        "SET d.title = row.title",
        {"rows": [{"doc_id": doc["doc_id"], "title": doc["title"]} for doc in docs]},
    )
    chunk_rows = []
    for chunk, vector in zip(chunks, vectors):
        chunk_rows.append({**chunk, "embedding": vector})
    for offset in range(0, len(chunk_rows), 32):
        db.execute_write(
            "UNWIND $rows AS row MERGE (c:Chunk {chunk_id: row.chunk_id}) "
            "SET c.doc_id=row.doc_id, c.index=row.index, c.text=row.text, "
            "c.n_tokens=row.n_tokens, c.char_start=row.char_start, "
            "c.char_end=row.char_end, c.embedding=row.embedding "
            "WITH c, row MATCH (d:Document {doc_id: row.doc_id}) "
            "MERGE (c)-[:PART_OF]->(d)",
            {"rows": chunk_rows[offset : offset + 32]},
        )
    db.execute_write(
        "UNWIND $rows AS row MERGE (e:Entity {entity_id: row.entity_id}) "
        "SET e.name=row.name, e.type=row.type, e.description=row.description, e.mentions=row.mentions",
        {"rows": graph_data["entities"]},
    )
    relations = [
        {**edge, "weight": float(edge["weight"])}
        for edge in graph_data["relations"]
    ]
    if relations:
        db.execute_write(
            "UNWIND $rows AS row MATCH (s:Entity {entity_id: row.source}) "
            "MATCH (t:Entity {entity_id: row.target}) "
            "MERGE (s)-[r:RELATED {description: row.description}]->(t) "
            "SET r.weight=row.weight",
            {"rows": relations},
        )
    mention_rows = []
    for extraction in graph_data["extractions"]:
        for entity in extraction.get("entities", []):
            from backend.indexing.graph_build import normalize_name

            entity_id = normalize_name(entity["name"])
            mention_rows.append({"chunk_id": extraction["chunk_id"], "entity_id": entity_id})
    if mention_rows:
        db.execute_write(
            "UNWIND $rows AS row MATCH (c:Chunk {chunk_id: row.chunk_id}) "
            "MATCH (e:Entity {entity_id: row.entity_id}) MERGE (c)-[:MENTIONS]->(e)",
            {"rows": mention_rows},
        )
    db.execute_write("MATCH (c:Community) DETACH DELETE c")
    community_rows = [
        {
            **{key: value for key, value in item.items() if key != "findings"},
            "findings_json": json.dumps(item.get("findings", []), ensure_ascii=False),
        }
        for item in graph_data["communities"]
    ]
    db.execute_write(
        "UNWIND $rows AS row MERGE (c:Community {community_id: row.community_id}) "
        "SET c.level=row.level, c.paper_level=row.paper_level, c.title=row.title, "
        "c.summary=row.summary, c.rating=row.rating, c.low_quality=row.low_quality, "
        "c.n_entities=row.n_entities, c.findings_json=row.findings_json, c.isolated=row.isolated",
        {"rows": community_rows},
    )
    membership_rows = []
    hierarchy_rows = []
    for community in graph_data["communities"]:
        membership_rows.extend(
            {"entity_id": entity, "community_id": community["community_id"]}
            for entity in community["members"]
        )
        if community["parent_id"]:
            hierarchy_rows.append({
                "child_id": community["community_id"],
                "parent_id": community["parent_id"],
            })
    if membership_rows:
        db.execute_write(
            "UNWIND $rows AS row MATCH (e:Entity {entity_id: row.entity_id}) "
            "MATCH (c:Community {community_id: row.community_id}) "
            "MERGE (e)-[:IN_COMMUNITY]->(c)",
            {"rows": membership_rows},
        )
    if hierarchy_rows:
        db.execute_write(
            "UNWIND $rows AS row MATCH (child:Community {community_id: row.child_id}) "
            "MATCH (parent:Community {community_id: row.parent_id}) "
            "MERGE (child)-[:CHILD_OF]->(parent)",
            {"rows": hierarchy_rows},
        )


def _read_graph_data(extractions: list[dict]) -> dict:
    graph, entities, relations = build_entity_graph(extractions)
    communities, stats = community_data(graph, entities)
    return {
        "graph": graph,
        "entities": list(entities.values()),
        "relations": relations,
        "communities": communities,
        "stats": stats,
        "extractions": extractions,
    }


def _report_level_stats(communities: list[dict], total_source_tokens: int) -> dict:
    level_stats = {}
    for community in communities:
        level = community["level"]
        record = level_stats.setdefault(level, {"communities": 0, "report_tokens": 0})
        record["communities"] += 1
        report_text = " ".join(
            [
                str(community.get("title", "")),
                str(community.get("summary", "")),
                json.dumps(community.get("findings", []), ensure_ascii=False),
            ]
        )
        record["report_tokens"] += count_tokens(report_text)
    for record in level_stats.values():
        record["ratio_to_source_tokens"] = (
            record["report_tokens"] / total_source_tokens if total_source_tokens else 0
        )
    return level_stats


def run_pilot(chunks: list[dict], docs: list[dict]) -> dict:
    start = time.monotonic()
    pilot = chunks[:3]
    extractions = extract_all(pilot)
    graph_data = _read_graph_data(extractions)
    communities, report_stats = generate_reports(graph_data)
    graph_data["communities"] = communities
    pilot_embed_start = time.monotonic()
    _, pilot_embedding_calls = embed_chunks(pilot)
    embed_seconds = time.monotonic() - pilot_embed_start
    total_seconds = time.monotonic() - start
    report_count_per_chunk = report_stats["report_count"] / max(1, len(pilot))
    expected_reports = max(1, math.ceil(report_count_per_chunk * len(chunks)))
    extraction_best = 2 * len(chunks)
    extraction_worst = 6 * len(chunks)
    expected_best = extraction_best + expected_reports
    expected_worst = extraction_worst + 3 * expected_reports
    observed_extract_calls = sum(item["llm_calls"] for item in extractions)
    expected_extract_calls = math.ceil(observed_extract_calls / len(pilot) * len(chunks))
    expected_total_calls = expected_extract_calls + expected_reports
    measured_calls = sum(item["llm_calls"] for item in extractions) + report_stats["llm_calls"]
    measured_seconds = sum(item["seconds"] for item in extractions) + report_stats["seconds"]
    mean_call_seconds = measured_seconds / max(1, measured_calls)
    embedding_estimate = embed_seconds / len(pilot) * len(chunks)
    estimate = {
        "n_chunks": len(chunks),
        "extract_calls_best": extraction_best,
        "extract_calls_worst": extraction_worst,
        "report_calls_expected": expected_reports,
        "report_calls_worst": 3 * expected_reports,
        "llm_calls_best_total": expected_best,
        "llm_calls_worst_total": expected_worst,
        "extract_calls_observed_per_chunk": observed_extract_calls / len(pilot),
        "llm_calls_expected_total": expected_total_calls,
        "pilot_calls_measured": measured_calls,
        "pilot_seconds": total_seconds,
        "mean_generation_seconds_per_call": mean_call_seconds,
        "estimated_seconds_best": expected_best * mean_call_seconds + embedding_estimate,
        "estimated_seconds_expected": expected_total_calls * mean_call_seconds + embedding_estimate,
        "estimated_seconds_worst": expected_worst * mean_call_seconds + embedding_estimate,
        "embedding_seconds_estimate": embedding_estimate,
        "embedding_calls_measured": pilot_embedding_calls,
        "embedding_calls_expected": math.ceil(len(chunks) / 16),
        "pilot_entities": graph_data["stats"]["entity_count"],
        "pilot_communities_reported": report_stats["report_count"],
        "formula": (
            "lượt trích xuất dự kiến dùng số lượt thực đo mỗi chunk; thời gian LLM = "
            "số lượt dự kiến x thời gian trung bình đo trong pilot; "
            "thời gian embedding = thời gian embedding 3 chunk / 3 x tổng chunk"
        ),
    }
    return estimate


def run_full(chunks: list[dict], docs: list[dict]) -> dict:
    started = time.monotonic()
    extractions = extract_all(chunks)
    graph_data = _read_graph_data(extractions)
    communities, report_stats = generate_reports(graph_data)
    graph_data["communities"] = communities
    vectors, embedding_calls = embed_chunks(chunks)
    graph_data["extractions"] = extractions
    db = GraphDB()
    try:
        db.verify_connectivity()
        _persist_graph(db, docs, chunks, vectors, graph_data)
        deadline = time.monotonic() + 180
        while True:
            index_result = db.execute(
                "SHOW INDEXES YIELD name, state WHERE name = 'chunk_embedding_index' "
                "RETURN state"
            )
            if index_result and index_result[0]["state"] == "ONLINE":
                break
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Vector index chưa ONLINE sau 180 giây: {index_result}")
            time.sleep(3)
        db_stats = db.execute(
            "MATCH (n) OPTIONAL MATCH (n)-[r]->() "
            "RETURN count(DISTINCT n) AS nodes, count(r) AS relationships"
        )[0]
    finally:
        db.close()
    total_source_tokens = sum(chunk["n_tokens"] for chunk in chunks)
    level_stats = _report_level_stats(communities, total_source_tokens)
    stats = {
        **graph_data["stats"],
        "neo4j_nodes": db_stats["nodes"],
        "neo4j_relationships": db_stats["relationships"],
        "source_chunks": len(chunks),
        "source_tokens": total_source_tokens,
        "levels": level_stats,
        "entities_before_merge": sum(len(item.get("entities", [])) for item in extractions),
        "valid_relationships": graph_data["stats"]["relationship_count"],
        "dropped_relationships": sum(
            item.get("dropped_relationships", 0) for item in extractions
        ),
        "extract_llm_calls": sum(item["llm_calls"] for item in extractions),
        "report_llm_calls": report_stats["llm_calls"],
        "llm_calls": sum(item["llm_calls"] for item in extractions) + report_stats["llm_calls"],
        "embedding_model_calls": embedding_calls,
        "total_model_calls": (
            sum(item["llm_calls"] for item in extractions)
            + report_stats["llm_calls"]
            + embedding_calls
        ),
        "low_quality_extractions": sum(bool(item.get("low_quality")) for item in extractions),
        "low_quality_reports": report_stats["low_quality_count"],
        "elapsed_seconds": time.monotonic() - started,
    }
    results_dir = ROOT_DIR / "evaluate" / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    (results_dir / "graph_stats.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Pilot và lập chỉ mục GraphRAG")
    parser.add_argument("--full", action="store_true", help="Chạy lập chỉ mục sau khi pilot dưới 3 giờ")
    args = parser.parse_args()
    chunks = read_chunks()
    docs_path = PROCESSED_DIR / "documents.jsonl"
    docs = [json.loads(line) for line in docs_path.read_text(encoding="utf-8").splitlines()]
    estimate = run_pilot(chunks, docs)
    estimate["approved_under_3h"] = estimate["estimated_seconds_expected"] <= 3 * 3600
    print("Cổng chi phí:")
    print(json.dumps(estimate, ensure_ascii=False, indent=2))
    if args.full and estimate["approved_under_3h"]:
        print(json.dumps(run_full(chunks, docs), ensure_ascii=False, indent=2))
    elif args.full:
        raise RuntimeError(
            "Ước tính thời gian thực tế vượt 3 giờ. Giảm số tập, dựng lại chunk rồi chạy lại pipeline."
        )


if __name__ == "__main__":
    main()
