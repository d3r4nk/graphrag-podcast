import hashlib

import igraph as ig
import leidenalg
import networkx as nx

from config import MAX_LEVELS, SEED


def paper_level(lib_level: int, n_levels: int) -> int:
    if n_levels < 1 or not 0 <= lib_level < n_levels:
        raise ValueError("Cấp thư viện không hợp lệ")
    return n_levels - 1 - lib_level


def _partition(graph: nx.Graph, members: list[str]) -> list[list[str]]:
    if len(members) <= 1:
        return [members]
    subgraph = graph.subgraph(members)
    names = list(subgraph.nodes)
    if not names:
        return []
    indices = {name: index for index, name in enumerate(names)}
    edges = [(indices[left], indices[right]) for left, right in subgraph.edges]
    if not edges:
        return [names]
    ig_graph = ig.Graph(n=len(names), edges=edges, directed=False)
    weights = [
        float(subgraph[left][right].get("weight", 1.0))
        for left, right in subgraph.edges
    ]
    for resolution in (0.25, 0.5, 1.0, 2.0, 4.0, 8.0):
        partition = leidenalg.find_partition(
            ig_graph,
            leidenalg.RBConfigurationVertexPartition,
            weights=weights,
            resolution_parameter=resolution,
            seed=SEED,
        )
        groups = [[names[index] for index in community] for community in partition]
        if len(groups) > 1:
            return [sorted(group) for group in groups]
    return [names]


def _id(level: int, members: list[str]) -> str:
    digest = hashlib.sha1("|".join(sorted(members)).encode("utf-8")).hexdigest()[:12]
    return f"C{level}_{digest}"


def hierarchical_communities(
    graph: nx.Graph, isolated_entities: list[str], max_levels: int = MAX_LEVELS
) -> tuple[list[dict], list[dict]]:
    connected = sorted(node for node in graph.nodes if graph.degree(node) > 0)
    if not connected and not isolated_entities:
        return [], []
    roots = _partition(graph, connected) if connected else []
    if isolated_entities:
        roots.append(sorted(isolated_entities))
    if not roots:
        roots = [sorted(graph.nodes)]
    levels: list[list[dict]] = []
    parents: dict[str, str | None] = {}
    current = []
    for members in roots:
        community_id = _id(0, members)
        current.append({"community_id": community_id, "members": members, "isolated": all(
            member in isolated_entities for member in members
        )})
        parents[community_id] = None
    levels.append(current)
    for depth in range(1, max_levels):
        children = []
        for parent in levels[-1]:
            members = parent["members"]
            if parent["isolated"]:
                groups = [members]
            else:
                groups = _partition(graph, members)
            for group in groups:
                child_id = _id(depth, group)
                children.append({
                    "community_id": child_id, "members": group,
                    "isolated": parent["isolated"],
                })
                parents[child_id] = parent["community_id"]
        if not children:
            break
        levels.append(children)
        if sum(len(level) for level in levels) > max(10_000, len(graph) * max_levels):
            raise RuntimeError("Phân cấp cộng đồng vượt giới hạn an toàn")
    n_levels = len(levels)
    communities = []
    for depth, level_items in enumerate(levels):
        lib_level = n_levels - 1 - depth
        level_num = paper_level(lib_level, n_levels)
        for item in level_items:
            communities.append({
                **item,
                "level": f"C{level_num}",
                "paper_level": level_num,
                "parent_id": parents[item["community_id"]],
                "n_entities": len(item["members"]),
            })
    return communities, [
        {"level": f"C{depth}", "count": len(level_items)}
        for depth, level_items in enumerate(levels)
    ]
