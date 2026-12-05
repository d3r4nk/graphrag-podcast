import json
import re
from collections import defaultdict
from pathlib import Path

import networkx as nx

from backend.indexing.communities import hierarchical_communities
from config import PROCESSED_DIR

_ARTICLES = re.compile(r"^(the|a|an)\s+", re.IGNORECASE)
_PUNCTUATION = re.compile(r"[^\w\s'-]", re.UNICODE)


def normalize_name(name: str) -> str:
    value = name.casefold().strip()
    value = _ARTICLES.sub("", value)
    value = _PUNCTUATION.sub("", value)
    return re.sub(r"\s+", " ", value).strip()


def build_entity_graph(extractions: list[dict]) -> tuple[nx.Graph, dict[str, dict], list[dict]]:
    entities: dict[str, dict] = {}
    relations: dict[tuple[str, str], dict] = {}
    for extraction in extractions:
        local = {}
        for entity in extraction.get("entities", []):
            canonical = normalize_name(entity["name"])
            if not canonical:
                continue
            local[entity["name"].casefold()] = canonical
            existing = entities.setdefault(canonical, {
                "entity_id": canonical,
                "name": entity["name"].strip(),
                "type": entity["type"].strip().lower(),
                "descriptions": set(),
                "mentions": 0,
            })
            existing["mentions"] += 1
            if entity.get("description"):
                existing["descriptions"].add(entity["description"].strip())
        for relation in extraction.get("relationships", []):
            source = local.get(relation["source"].casefold(), normalize_name(relation["source"]))
            target = local.get(relation["target"].casefold(), normalize_name(relation["target"]))
            if source not in entities or target not in entities or source == target:
                continue
            key = tuple(sorted((source, target)))
            item = relations.setdefault(key, {
                "source": key[0], "target": key[1],
                "descriptions": set(), "weight": 0.0,
            })
            item["descriptions"].add(relation["description"].strip())
            item["weight"] += float(relation.get("strength", 1))
    for entity in entities.values():
        entity["description"] = " ".join(sorted(entity.pop("descriptions")))
    edge_rows = []
    graph = nx.Graph()
    graph.add_nodes_from(entities)
    for item in relations.values():
        item["description"] = " ".join(sorted(item.pop("descriptions")))
        edge_rows.append(item)
        graph.add_edge(item["source"], item["target"], weight=item["weight"])
    return graph, entities, edge_rows


def community_data(graph: nx.Graph, entities: dict[str, dict]) -> tuple[list[dict], dict]:
    isolated = sorted(node for node, degree in graph.degree if degree == 0)
    communities, level_counts = hierarchical_communities(graph, isolated)
    components = list(nx.connected_components(graph)) if graph.number_of_nodes() else []
    stats = {
        "entity_count": graph.number_of_nodes(),
        "relationship_count": graph.number_of_edges(),
        "isolated_entity_count": len(isolated),
        "connected_component_count": len(components),
        "largest_component_size": max((len(component) for component in components), default=0),
        "level_counts": level_counts,
    }
    return communities, stats


def main() -> None:
    path = PROCESSED_DIR / "graph_cache" / "extractions.jsonl"
    if not path.exists():
        raise FileNotFoundError("Chưa có cache trích xuất thực thể")
    extractions = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    graph, entities, relations = build_entity_graph(extractions)
    communities, stats = community_data(graph, entities)
    output = PROCESSED_DIR / "graph_cache"
    output.mkdir(parents=True, exist_ok=True)
    (output / "graph.json").write_text(json.dumps({
        "entities": list(entities.values()),
        "relations": relations,
        "communities": communities,
        "stats": stats,
    }, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(stats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
