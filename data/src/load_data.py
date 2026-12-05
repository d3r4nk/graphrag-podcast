import argparse
import json
import re
from pathlib import Path

from config import DATA_RAW_DIR, PROCESSED_DIR, SEED
from data.src.tokens import count_tokens


def load_episode(path: Path, index: int) -> dict:
    with path.open(encoding="utf-8-sig") as file:
        raw = json.load(file)
    if not isinstance(raw, dict) or not isinstance(raw.get("text"), str):
        raise ValueError(f"{path.name}: JSON cần có trường text dạng chuỗi")
    title = str(raw.get("episode") or path.stem)
    episode_match = re.search(r"(?i)ep(?:isode)?[-_ ]?0*(\d+)", path.stem)
    doc_id = f"ep_{int(episode_match.group(1)):03d}" if episode_match else f"ep_{index:03d}"
    text = raw["text"]
    return {
        "doc_id": doc_id,
        "title": title,
        "text": text,
        "n_chars": len(text),
        "n_tokens": count_tokens(text),
        "source_file": path.name,
    }


def load_documents(raw_dir: Path = DATA_RAW_DIR, episodes: int = 5, seed: int | None = None) -> list[dict]:
    paths = sorted(path for path in raw_dir.glob("*.json") if path.is_file())
    if not paths:
        raise FileNotFoundError(f"Không tìm thấy tệp JSON trong {raw_dir}")
    if episodes < 1:
        raise ValueError("--episodes phải lớn hơn 0")
    if seed is not None:
        import random

        paths = sorted(random.Random(seed).sample(paths, min(episodes, len(paths))))
    else:
        paths = paths[:episodes]
    return [load_episode(path, i + 1) for i, path in enumerate(paths)]


def main() -> None:
    parser = argparse.ArgumentParser(description="Đọc dữ liệu podcast JSON")
    parser.add_argument("--episodes", type=int, default=5)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--raw-dir", type=Path, default=DATA_RAW_DIR)
    args = parser.parse_args()
    documents = load_documents(args.raw_dir, args.episodes, args.seed)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    output = PROCESSED_DIR / "documents.jsonl"
    with output.open("w", encoding="utf-8") as file:
        for doc in documents:
            file.write(json.dumps(doc, ensure_ascii=False) + "\n")
    print(f"Đã ghi {len(documents)} tập vào {output}")


if __name__ == "__main__":
    main()
