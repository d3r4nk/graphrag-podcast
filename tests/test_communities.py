import networkx as nx

from backend.indexing.communities import hierarchical_communities, paper_level


def test_paper_level_maps_library_fine_to_paper_coarse():
    assert [paper_level(level, 4) for level in range(4)] == [3, 2, 1, 0]


def test_hierarchy_links_each_child_and_isolates_are_grouped():
    graph = nx.Graph()
    graph.add_edges_from((f"a{i}", f"a{j}") for i in range(8) for j in range(i + 1, 8))
    graph.add_edges_from((f"b{i}", f"b{j}") for i in range(8) for j in range(i + 1, 8))
    graph.add_edge("a0", "b0", weight=0.1)
    graph.add_nodes_from(["isolated_1", "isolated_2"])
    communities, counts = hierarchical_communities(
        graph, ["isolated_1", "isolated_2"], max_levels=4
    )
    by_id = {item["community_id"]: item for item in communities}
    root_count = sum(item["parent_id"] is None for item in communities)
    child_count = sum(item["parent_id"] is not None for item in communities)
    assert child_count == len(communities) - root_count
    for item in communities:
        if item["parent_id"]:
            assert item["parent_id"] in by_id
            assert by_id[item["parent_id"]]["paper_level"] == item["paper_level"] - 1
    isolated = [item for item in communities if item["isolated"]]
    assert len({item["community_id"] for item in isolated if item["paper_level"] == 0}) == 1
    level_counts = {item["level"]: item["count"] for item in counts}
    assert level_counts["C0"] < level_counts["C1"]
