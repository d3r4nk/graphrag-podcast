import json
from pathlib import Path

from config import EVALUATE_DIR


def compare() -> dict:
    reference = json.loads((EVALUATE_DIR / "paper_reference.json").read_text(encoding="utf-8"))
    aggregate = json.loads((EVALUATE_DIR / "results" / "aggregate.json").read_text(encoding="utf-8"))
    graph_path = EVALUATE_DIR / "results" / "graph_stats.json"
    graph = json.loads(graph_path.read_text(encoding="utf-8")) if graph_path.exists() else {}
    result = {
        "paper_reference_verified": reference.get("verified", False),
        "warning": "Số liệu bài báo chưa được xác minh với PDF.",
        "group": aggregate.get("comparisons", {}),
        "graph_stats": graph,
        "paper_reference": reference,
    }
    output = EVALUATE_DIR / "results" / "paper_comparison.json"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(compare(), ensure_ascii=False, indent=2))
