import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import wilcoxon

from config import EVALUATE_DIR

CRITERIA = ("comprehensiveness", "diversity", "empowerment", "directness", "grounding")
WORK_DIR = EVALUATE_DIR / "work"
RESULTS_DIR = EVALUATE_DIR / "results"


def _holm(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda index: values[index])
    adjusted = [1.0] * len(values)
    running = 0.0
    for rank, index in enumerate(order):
        candidate = min(1.0, (len(values) - rank) * values[index])
        running = max(running, candidate)
        adjusted[index] = running
    return adjusted


def aggregate() -> dict:
    key = json.loads((WORK_DIR / "key.json").read_text(encoding="utf-8"))
    verdicts = [
        json.loads(line)
        for line in (WORK_DIR / "verdicts.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    verdict_by_id = {row["pair_id"]: row for row in verdicts}
    pending = [
        json.loads(line)
        for line in (WORK_DIR / "pending.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    if len(verdict_by_id) != len(pending):
        raise ValueError(f"Chấm chưa xong: {len(verdict_by_id)}/{len(pending)}")
    scores = defaultdict(list)
    comparisons: dict[str, dict] = {}
    for pair_id, verdict in verdict_by_id.items():
        mapping = key[pair_id]
        if mapping["is_swap"]:
            continue
        left, right = mapping["comparison_left"], mapping["comparison_right"]
        comparison = f"{left}_vs_{right}"
        record = comparisons.setdefault(comparison, {
            "left": left, "right": right, "n": 0, "criteria": {}
        })
        record["n"] += 1
        for criterion in CRITERIA:
            winner = verdict["criteria"][criterion]["winner"]
            winning_condition = (
                mapping["left_condition"] if winner == "A"
                else mapping["right_condition"] if winner == "B"
                else "tie"
            )
            left_score = (
                100 if winning_condition == left
                else 0 if winning_condition == right
                else 50
            )
            right_score = (
                100 if winning_condition == right
                else 0 if winning_condition == left
                else 50
            )
            scores[(comparison, criterion)].append((left_score, right_score))
    for comparison, record in comparisons.items():
        record["criteria"] = {}
        for criterion in CRITERIA:
            rows = scores[(comparison, criterion)]
            left_wins = sum(left > right for left, right in rows)
            right_wins = sum(right > left for left, right in rows)
            ties = len(rows) - left_wins - right_wins
            differences = np.asarray([left - right for left, right in rows], dtype=float)
            try:
                p_value = float(wilcoxon(differences).pvalue)
            except ValueError:
                p_value = 1.0
            record["criteria"][criterion] = {
                "left_wins": left_wins,
                "right_wins": right_wins,
                "ties": ties,
                "left_win_rate": (left_wins + 0.5 * ties) / len(rows) if rows else 0,
                "right_win_rate": (right_wins + 0.5 * ties) / len(rows) if rows else 0,
                "p_value": p_value,
            }
    for criterion in CRITERIA:
        entries = [
            (comparison, record["criteria"][criterion]["p_value"])
            for comparison, record in comparisons.items()
        ]
        adjusted = _holm([value for _, value in entries])
        for (comparison, _), p_adjusted in zip(entries, adjusted):
            comparisons[comparison]["criteria"][criterion]["p_holm"] = p_adjusted
    swapped = {}
    for pair_id, mapping in key.items():
        if not mapping["is_swap"]:
            continue
        base = mapping["base_pair_id"]
        if base not in verdict_by_id or pair_id not in verdict_by_id:
            continue
        consistency = {}
        for criterion in CRITERIA:
            base_winner = verdict_by_id[base]["criteria"][criterion]["winner"]
            swapped_winner = verdict_by_id[pair_id]["criteria"][criterion]["winner"]
            base_map = key[base]
            base_condition = (
                base_map["left_condition"] if base_winner == "A"
                else base_map["right_condition"] if base_winner == "B" else "tie"
            )
            swap_condition = (
                mapping["left_condition"] if swapped_winner == "A"
                else mapping["right_condition"] if swapped_winner == "B" else "tie"
            )
            consistency[criterion] = base_condition == swap_condition
        swapped[pair_id] = consistency
    consistency_rates = {
        criterion: (
            sum(values[criterion] for values in swapped.values()) / len(swapped)
            if swapped else None
        )
        for criterion in CRITERIA
    }
    result = {
        "verdict_count": len(verdicts),
        "comparison_count": len(comparisons),
        "comparisons": comparisons,
        "swapped_pair_count": len(swapped),
        "swap_consistency": consistency_rates,
        "judge": "Copilot agent in the same session as the system builder",
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "aggregate.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return result


def main() -> None:
    print(json.dumps(aggregate(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
