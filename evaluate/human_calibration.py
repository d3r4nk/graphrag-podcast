import argparse
import csv
import json
import random
from pathlib import Path

from config import EVALUATE_DIR, SEED


def main() -> None:
    parser = argparse.ArgumentParser(description="Rút mẫu cặp để người dùng chấm tay")
    parser.add_argument("--n", type=int, default=15)
    args = parser.parse_args()
    pending_path = EVALUATE_DIR / "work" / "pending.jsonl"
    rows = [json.loads(line) for line in pending_path.read_text(encoding="utf-8").splitlines()]
    if len(rows) < args.n:
        raise ValueError(f"Chỉ có {len(rows)} cặp, không thể rút mẫu {args.n}")
    sample = random.Random(SEED).sample(rows, args.n)
    output = EVALUATE_DIR / "results" / "human_calibration.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    columns = [
        "pair_id", "question", "answer_a", "answer_b",
        "comprehensiveness", "diversity", "empowerment", "directness", "grounding",
    ]
    with output.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        for item in sample:
            writer.writerow({
                key: item.get(key, "")
                for key in ("pair_id", "question", "answer_a", "answer_b")
            })
    print(json.dumps({
        "sample_count": len(sample),
        "output": str(output),
        "human_scores_filled": False,
        "kappa_computed": False,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
