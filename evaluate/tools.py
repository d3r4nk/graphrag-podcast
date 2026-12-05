import argparse
import json
from pathlib import Path

from backend.graphdb import GraphDB
from config import EVALUATE_DIR, PROCESSED_DIR

PENDING = EVALUATE_DIR / "work" / "pending.jsonl"
VERDICTS = EVALUATE_DIR / "work" / "verdicts.jsonl"

_CRITERIA = ("comprehensiveness", "diversity", "empowerment", "directness", "grounding")


def _pending_rows() -> list[dict]:
    if not PENDING.exists():
        raise FileNotFoundError("Chưa có evaluate/work/pending.jsonl")
    return [json.loads(line) for line in PENDING.read_text(encoding="utf-8").splitlines()]


def _verdict_rows() -> list[dict]:
    if not VERDICTS.exists():
        return []
    return [json.loads(line) for line in VERDICTS.read_text(encoding="utf-8").splitlines()]


def _record_is_valid(payload: dict) -> bool:
    if not isinstance(payload.get("aspects"), list) or not payload["aspects"]:
        return False
    claims = payload.get("claims")
    if not isinstance(claims, dict):
        return False
    for side in ("A", "B"):
        items = claims.get(side)
        if not isinstance(items, list) or not 3 <= len(items) <= 5:
            return False
        for item in items:
            if (
                not isinstance(item, dict)
                or not isinstance(item.get("claim"), str)
                or item.get("status") not in ("supported", "unsupported", "unclear")
                or not isinstance(item.get("source"), str)
            ):
                return False
    criteria = payload.get("criteria")
    if not isinstance(criteria, dict):
        return False
    for name in _CRITERIA:
        verdict = criteria.get(name)
        if (
            not isinstance(verdict, dict)
            or verdict.get("winner") not in ("A", "B", "tie")
            or not isinstance(verdict.get("reason"), str)
            or not verdict["reason"].strip()
        ):
            return False
    return True


def command_status() -> None:
    pending = _pending_rows()
    judged = {row["pair_id"] for row in _verdict_rows()}
    print(json.dumps({
        "total": len(pending),
        "judged": len(judged),
        "remaining": sum(row["pair_id"] not in judged for row in pending),
    }, ensure_ascii=False, indent=2))


def command_next(count: int) -> None:
    pending = _pending_rows()
    judged = {row["pair_id"] for row in _verdict_rows()}
    rows = [
        {key: row[key] for key in ("pair_id", "question", "answer_a", "answer_b")}
        for row in pending if row["pair_id"] not in judged
    ][:min(max(count, 1), 5)]
    print(json.dumps(rows, ensure_ascii=False, indent=2))


def command_search(query: str, doc: str | None) -> None:
    chunks_path = PROCESSED_DIR / "chunks_paper600.jsonl"
    terms = [term.casefold() for term in query.split() if term]
    matches = []
    for line in chunks_path.read_text(encoding="utf-8").splitlines():
        chunk = json.loads(line)
        if doc and chunk["doc_id"] != doc:
            continue
        text = chunk["text"]
        if all(term in text.casefold() for term in terms):
            matches.append({
                "doc_id": chunk["doc_id"], "chunk_id": chunk["chunk_id"],
                "char_start": chunk["char_start"], "char_end": chunk["char_end"],
                "excerpt": text[:1800],
            })
    print(json.dumps(matches[:10], ensure_ascii=False, indent=2))


def command_context(pair_id: str, side: str) -> None:
    if side not in ("A", "B"):
        raise ValueError("side chỉ nhận A hoặc B")
    row = next((item for item in _pending_rows() if item["pair_id"] == pair_id), None)
    if row is None:
        raise KeyError(pair_id)
    print(json.dumps(row["_contexts"][side], ensure_ascii=False, indent=2))


def command_readonly(query: str) -> None:
    db = GraphDB()
    try:
        print(json.dumps(db.run_readonly(query), ensure_ascii=False, indent=2))
    finally:
        db.close()


def command_verdict(pair_id: str, raw: str) -> None:
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("Phán quyết phải là JSON hợp lệ") from exc
    if not _record_is_valid(payload):
        raise ValueError("Phán quyết thiếu aspects, claims hoặc tiêu chí bắt buộc")
    if pair_id not in {row["pair_id"] for row in _pending_rows()}:
        raise KeyError(f"Không tìm thấy pair_id {pair_id}")
    existing = _verdict_rows()
    if any(row["pair_id"] == pair_id for row in existing):
        raise ValueError(f"pair_id {pair_id} đã được chấm")
    with VERDICTS.open("a", encoding="utf-8") as file:
        file.write(json.dumps({"pair_id": pair_id, **payload}, ensure_ascii=False) + "\n")
    print(json.dumps({"recorded": pair_id}))


def main() -> None:
    parser = argparse.ArgumentParser(description="Công cụ chấm đánh giá mù")
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("status")
    next_parser = subparsers.add_parser("next_pending")
    next_parser.add_argument("--n", type=int, default=5)
    search_parser = subparsers.add_parser("search_source")
    search_parser.add_argument("query")
    search_parser.add_argument("--doc")
    context_parser = subparsers.add_parser("show_context")
    context_parser.add_argument("pair_id")
    context_parser.add_argument("side", choices=("A", "B"))
    cypher_parser = subparsers.add_parser("cypher_readonly")
    cypher_parser.add_argument("query")
    verdict_parser = subparsers.add_parser("record_verdict")
    verdict_parser.add_argument("pair_id")
    verdict_parser.add_argument("--json", required=True)
    args = parser.parse_args()
    if args.command == "status":
        command_status()
    elif args.command == "next_pending":
        command_next(args.n)
    elif args.command == "search_source":
        command_search(args.query, args.doc)
    elif args.command == "show_context":
        command_context(args.pair_id, args.side)
    elif args.command == "cypher_readonly":
        command_readonly(args.query)
    elif args.command == "record_verdict":
        command_verdict(args.pair_id, args.json)


if __name__ == "__main__":
    main()
