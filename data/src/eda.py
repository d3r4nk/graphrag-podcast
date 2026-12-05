import json
import re
from collections import Counter

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from config import EDA_DIR, PROCESSED_DIR
from data.src.tokens import count_tokens

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "but", "by", "can", "could",
    "did", "do", "does", "for", "from", "had", "has", "have", "he", "her", "him",
    "his", "i", "if", "in", "into", "is", "it", "its", "just", "like", "me", "more",
    "my", "of", "on", "or", "our", "she", "so", "that", "the", "their", "them",
    "there", "they", "this", "to", "um", "uh", "was", "we", "were", "what", "when",
    "where", "which", "who", "will", "with", "would", "yeah", "you", "your", "know",
    "right", "okay",
}


def main() -> None:
    source = PROCESSED_DIR / "documents.jsonl"
    if not source.exists():
        raise FileNotFoundError(f"Chưa có {source}; hãy chạy load_data trước")
    docs = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines()]
    EDA_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    terms = Counter()
    for doc in docs:
        text = doc["text"]
        words = re.findall(r"[A-Za-z][A-Za-z'-]*", text.lower())
        terms.update(word for word in words if word not in STOPWORDS and len(word) > 2)
        rows.append({
            "doc_id": doc["doc_id"], "title": doc["title"],
            "n_chars": len(text), "n_words": len(words),
            "n_tokens": count_tokens(text),
            "speaker_turns": len(re.findall(r"(?m)^[A-Z][A-Za-z .'-]{1,40}:", text)),
        })
    frame = pd.DataFrame(rows)
    frame.to_csv(EDA_DIR / "episodes.csv", index=False)
    summary = {
        "episodes": len(rows),
        "total_chars": int(frame["n_chars"].sum()),
        "total_words": int(frame["n_words"].sum()),
        "total_tokens": int(frame["n_tokens"].sum()),
        "selected_doc_ids": [doc["doc_id"] for doc in docs],
        "top_keywords": terms.most_common(30),
    }
    (EDA_DIR / "eda_stats.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    for column, filename, title in (
        ("n_words", "episode_lengths.png", "Words per episode"),
        ("n_tokens", "episode_tokens.png", "Tokens per episode"),
        ("speaker_turns", "speaker_turns.png", "Detected speaker turns"),
    ):
        ax = frame.plot.bar(x="doc_id", y=column, legend=False, title=title, figsize=(10, 4))
        ax.set_ylabel(column)
        plt.tight_layout()
        plt.savefig(EDA_DIR / filename)
        plt.close()
    print(
        f"Số tập: {summary['episodes']}, tổng từ: {summary['total_words']}, "
        f"tổng token: {summary['total_tokens']}"
    )


if __name__ == "__main__":
    main()
