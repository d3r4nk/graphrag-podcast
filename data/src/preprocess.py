import json
import re
import unicodedata

from config import PROCESSED_DIR
from data.src.tokens import count_tokens


def clean_text(text: str) -> tuple[str, int]:
    normalized = unicodedata.normalize("NFC", text)
    normalized = "".join(
        char for char in normalized
        if char in "\n\t" or unicodedata.category(char)[0] != "C"
    )
    normalized = normalized.replace("\u2018", "'").replace("\u2019", "'")
    normalized = normalized.replace("\u201c", '"').replace("\u201d", '"')
    lines = normalized.splitlines()
    kept = [re.sub(r"[ \t]+", " ", line).strip() for line in lines]
    dropped = sum(not line for line in kept)
    normalized = "\n".join(line for line in kept if line)
    normalized = re.sub(r"\n{2,}", "\n", normalized).strip()
    return normalized, dropped


def main() -> None:
    source = PROCESSED_DIR / "documents.jsonl"
    if not source.exists():
        raise FileNotFoundError(f"Chưa có {source}; hãy chạy load_data trước")
    documents = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines()]
    before = sum(len(doc["text"]) for doc in documents)
    dropped = 0
    for doc in documents:
        doc["text"], line_count = clean_text(doc["text"])
        doc["n_chars"] = len(doc["text"])
        doc["n_tokens"] = count_tokens(doc["text"])
        dropped += line_count
    output = PROCESSED_DIR / "documents.jsonl"
    with output.open("w", encoding="utf-8") as file:
        for doc in documents:
            file.write(json.dumps(doc, ensure_ascii=False) + "\n")
    log = {
        "documents": len(documents),
        "characters_before": before,
        "characters_after": sum(doc["n_chars"] for doc in documents),
        "empty_lines_removed": dropped,
        "rules": ["Unicode NFC", "remove control characters", "normalize quotes and spaces"],
    }
    (PROCESSED_DIR / "preprocess_log.json").write_text(
        json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(log, ensure_ascii=False))


if __name__ == "__main__":
    main()
