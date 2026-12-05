import hashlib
import json
import time
from pathlib import Path

from backend.service import get_service
from config import EVALUATE_DIR
from dataclasses import asdict

QUESTIONS = EVALUATE_DIR / "questions" / "sensemaking_30.jsonl"
ANSWERS = EVALUATE_DIR / "answers"
CACHE = Path(".cache/generated_answers.json")


def main() -> None:
    if not QUESTIONS.exists():
        raise FileNotFoundError(f"Chưa có bộ câu hỏi: {QUESTIONS}")
    questions = [json.loads(line) for line in QUESTIONS.read_text(encoding="utf-8").splitlines()]
    service = get_service()
    conditions = [name for name in service.available_conditions() if name not in ("normal", "ts")]
    conditions = ["ss"] + sorted(
        (name for name in conditions if name != "ss"),
        key=lambda name: int(name[1:]) if name.startswith("c") else 99,
    )
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    ANSWERS.mkdir(parents=True, exist_ok=True)
    records: dict[str, list[dict]] = {condition: [] for condition in conditions}
    for question in questions:
        for condition in conditions:
            identity = hashlib.sha256(
                f"{condition}:{question['question_id']}:{question['question']}".encode("utf-8")
            ).hexdigest()
            if identity in cache:
                record = cache[identity]
            else:
                started = time.monotonic()
                answer = service.answer(condition, question["question"])
                record = {
                    **asdict(answer),
                    "question_id": question["question_id"],
                    "seconds": answer.seconds or time.monotonic() - started,
                }
                cache[identity] = record
                CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            records[condition].append(record)
            print(
                f"Answer {condition} {question['question_id']} "
                f"calls={record['llm_calls']} seconds={record['seconds']:.2f}"
            )
    for condition, answers in records.items():
        path = ANSWERS / f"{condition}.jsonl"
        path.write_text(
            "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in answers),
            encoding="utf-8",
        )
    print(json.dumps({
        "question_count": len(questions), "conditions": conditions,
        "answers_per_condition": len(questions),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
