import json
import math
import random
from pathlib import Path

from config import EVALUATE_DIR, SEED

QUESTION_PATH = EVALUATE_DIR / "questions" / "sensemaking_30.jsonl"
ANSWER_DIR = EVALUATE_DIR / "answers"
WORK_DIR = EVALUATE_DIR / "work"


def _blind_context(answer: dict) -> list[dict]:
    context = answer.get("context") or []
    return [
        {"text": item.get("text", "")}
        for item in context if isinstance(item, dict) and item.get("text")
    ]


def _read_answers() -> dict[str, dict[str, dict]]:
    result = {}
    for path in sorted(ANSWER_DIR.glob("*.jsonl")):
        condition = path.stem
        result[condition] = {
            item["question_id"]: item
            for item in (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines())
        }
    return result


def build() -> tuple[list[dict], dict]:
    questions = [json.loads(line) for line in QUESTION_PATH.read_text(encoding="utf-8").splitlines()]
    answers = _read_answers()
    levels = sorted(
        (condition for condition in answers if condition.startswith("c")),
        key=lambda condition: int(condition[1:]),
    )
    comparisons = [("ss", condition) for condition in levels]
    comparisons.extend(
        (levels[left], levels[right])
        for left in range(len(levels))
        for right in range(left + 1, len(levels))
    )
    rng = random.Random(SEED)
    pending = []
    key = {}
    for left_condition, right_condition in comparisons:
        if left_condition not in answers or right_condition not in answers:
            continue
        for question in questions:
            question_id = question["question_id"]
            if question_id not in answers[left_condition] or question_id not in answers[right_condition]:
                raise ValueError(f"Thiếu câu trả lời cho {left_condition}/{right_condition}/{question_id}")
            left = answers[left_condition][question_id]
            right = answers[right_condition][question_id]
            swap = rng.random() < 0.5
            answer_a, answer_b = (right, left) if swap else (left, right)
            pair_id = f"pair_{len(pending)+1:04d}"
            pending.append({
                "pair_id": pair_id,
                "question": question["question"],
                "answer_a": answer_a["text"],
                "answer_b": answer_b["text"],
                "_contexts": {
                    "A": _blind_context(answer_a),
                    "B": _blind_context(answer_b),
                },
            })
            key[pair_id] = {
                "left_condition": right_condition if swap else left_condition,
                "right_condition": left_condition if swap else right_condition,
                "comparison_left": left_condition,
                "comparison_right": right_condition,
                "is_swap": False,
                "base_pair_id": pair_id,
            }
    base_count = len(pending)
    swap_count = round(base_count * 0.2)
    selected = set(rng.sample(range(base_count), swap_count)) if base_count else set()
    swapped = []
    for index, row in enumerate(pending):
        if index not in selected:
            continue
        pair_id = row["pair_id"] + "_swap"
        swapped.append({
            "pair_id": pair_id,
            "question": row["question"],
            "answer_a": row["answer_b"],
            "answer_b": row["answer_a"],
            "_contexts": {"A": row["_contexts"]["B"], "B": row["_contexts"]["A"]},
        })
        mapping = key[row["pair_id"]]
        key[pair_id] = {
            "left_condition": mapping["right_condition"],
            "right_condition": mapping["left_condition"],
            "comparison_left": mapping["comparison_left"],
            "comparison_right": mapping["comparison_right"],
            "is_swap": True,
            "base_pair_id": row["pair_id"],
        }
    pending.extend(swapped)
    rng.shuffle(pending)
    return pending, key


def main() -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    pending, key = build()
    (WORK_DIR / "pending.jsonl").write_text(
        "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in pending),
        encoding="utf-8",
    )
    (WORK_DIR / "key.json").write_text(
        json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({
        "pending_pairs": len(pending),
        "swapped_pairs": sum(item["is_swap"] for item in key.values()),
        "judging_batches_of_5": math.ceil(len(pending) / 5),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
