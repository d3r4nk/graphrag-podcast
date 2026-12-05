import argparse
import csv
import hashlib
import json
import math
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import ollama

from config import CHUNK_EVAL_DIR, EMBED_MODEL, OLLAMA_HOST, PROCESSED_DIR, SEED
from data.src.chunking import chunk_document


def read_questions(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        row["char_start"] = int(row["char_start"])
        row["char_end"] = int(row["char_end"])
        row["reviewed"] = str(row.get("reviewed", "false")).lower() == "true"
    if not rows:
        raise ValueError(f"Không có câu hỏi trong {path}")
    return rows


def embeddings(
    client: ollama.Client, model: str, texts: list[str], cache_kind: str
) -> np.ndarray:
    cache_dir = Path(".cache/embeddings")
    cache_dir.mkdir(parents=True, exist_ok=True)
    paths = [
        cache_dir / (
            hashlib.sha256(f"{cache_kind}:{text}".encode("utf-8")).hexdigest() + ".json"
        )
        for text in texts
    ]
    vectors: list[list[float] | None] = [
        json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        for path in paths
    ]
    missing = [index for index, vector in enumerate(vectors) if vector is None]
    for offset in range(0, len(missing), 32):
        indexes = missing[offset : offset + 32]
        result = client.embed(model=model, input=[texts[index] for index in indexes])
        for index, vector in zip(indexes, result.embeddings):
            vectors[index] = vector
            paths[index].write_text(json.dumps(vector), encoding="utf-8")
    return np.asarray(vectors, dtype=float)


def hit_and_mrr(
    question: dict, chunks: list[dict], vectors: np.ndarray,
    query_vector: np.ndarray, k: int,
) -> tuple[float, float]:
    scores = vectors @ query_vector / (
        np.linalg.norm(vectors, axis=1) * np.linalg.norm(query_vector) + 1e-12
    )
    top = np.argsort(scores)[::-1][:k]
    for rank, index in enumerate(top, start=1):
        chunk = chunks[index]
        overlap = (
            chunk["doc_id"] == question["doc_id"]
            and max(chunk["char_start"], question["char_start"])
            < min(chunk["char_end"], question["char_end"])
        )
        if overlap:
            return 1.0, 1.0 / rank
    return 0.0, 0.0


def confidence_interval(values: list[float], rng: np.random.Generator) -> tuple[float, float, float]:
    data = np.asarray(values, dtype=float)
    estimates = np.mean(rng.choice(data, size=(1000, len(data)), replace=True), axis=1)
    low, high = np.quantile(estimates, [0.025, 0.975])
    return float(np.mean(data)), float(low), float(high)


def evaluate(sizes: list[int], questions: list[dict], k_values: list[int]) -> list[dict]:
    docs_path = PROCESSED_DIR / "documents.jsonl"
    docs = [json.loads(line) for line in docs_path.read_text(encoding="utf-8").splitlines()]
    client = ollama.Client(host=OLLAMA_HOST, timeout=300)
    query_vectors = embeddings(
        client, EMBED_MODEL, [question["question"] for question in questions], "question"
    )
    rng = np.random.default_rng(SEED)
    results = []
    for size in sizes:
        chunks = [
            chunk.to_dict()
            for doc in docs
            for chunk in chunk_document(doc, size, round(size * 0.15))
        ]
        vectors = embeddings(
            client, EMBED_MODEL, [chunk["text"] for chunk in chunks], f"chunk-{size}"
        )
        for k in k_values:
            hits, reciprocal_ranks = [], []
            for question, query_vector in zip(questions, query_vectors):
                hit, reciprocal_rank = hit_and_mrr(question, chunks, vectors, query_vector, k)
                hits.append(hit)
                reciprocal_ranks.append(reciprocal_rank)
            hit_mean, hit_low, hit_high = confidence_interval(hits, rng)
            mrr_mean, mrr_low, mrr_high = confidence_interval(reciprocal_ranks, rng)
            results.append({
                "chunk_size": size, "k": k, "n_chunks": len(chunks),
                "hit": hit_mean, "hit_ci_low": hit_low, "hit_ci_high": hit_high,
                "mrr": mrr_mean, "mrr_ci_low": mrr_low, "mrr_ci_high": mrr_high,
            })
        print(f"Đã đánh giá size={size}, số chunk={len(chunks)}")
    return results


def select_size(results: list[dict], k: int, reviewed_rate: float) -> dict:
    rows = sorted((row for row in results if row["k"] == k), key=lambda row: row["chunk_size"])
    max_hit = max(row["hit"] for row in rows)
    max_mrr = max(row["mrr"] for row in rows)
    selected = next(
        (row for row in rows if math.isclose(row["hit"], max_hit) and math.isclose(row["mrr"], max_mrr)),
        None,
    )
    fallback = selected is None
    if selected is None:
        mrr_best = next(row for row in rows if math.isclose(row["mrr"], max_mrr))
        selected = next(
            (
                row for row in rows
                if math.isclose(row["hit"], max_hit)
                and mrr_best["mrr_ci_low"] <= row["mrr"] <= mrr_best["mrr_ci_high"]
            ),
            None,
        )
    if selected is None:
        selected = next(row for row in rows if math.isclose(row["hit"], max_hit))
        warnings.warn("Không có size Hit tối đa trong CI MRR tốt nhất; dùng Hit tối đa.", RuntimeWarning)
    equivalent = [
        row["chunk_size"] for row in rows
        if row["hit_ci_low"] <= selected["hit_ci_high"]
        and selected["hit_ci_low"] <= row["hit_ci_high"]
        and row["mrr_ci_low"] <= selected["mrr_ci_high"]
        and selected["mrr_ci_low"] <= row["mrr_ci_high"]
    ]
    return {
        "selected_size": selected["chunk_size"],
        "k": k,
        "hit_at_k": selected["hit"],
        "hit_ci_95": [selected["hit_ci_low"], selected["hit_ci_high"]],
        "mrr_at_k": selected["mrr"],
        "mrr_ci_95": [selected["mrr_ci_low"], selected["mrr_ci_high"]],
        "equivalent_sizes": equivalent,
        "used_fallback_rule": fallback,
        "reviewed_rate": reviewed_rate,
        "questions_reviewed_by_human": reviewed_rate > 0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Đánh giá kích thước chunk qua Ollama")
    parser.add_argument("--k", type=int, default=4)
    parser.add_argument("--sizes", nargs="+", type=int, default=[100, 200, 300, 400, 600, 800, 1200])
    parser.add_argument("--questions", type=Path, default=CHUNK_EVAL_DIR / "questions_suggested.csv")
    args = parser.parse_args()
    questions = read_questions(args.questions)
    results = evaluate(args.sizes, questions, [2, 4, 6])
    CHUNK_EVAL_DIR.mkdir(parents=True, exist_ok=True)
    (CHUNK_EVAL_DIR / "figures").mkdir(parents=True, exist_ok=True)
    with (CHUNK_EVAL_DIR / "results.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    reviewed_rate = sum(q["reviewed"] for q in questions) / len(questions)
    selection = select_size(results, args.k, reviewed_rate)
    selection.update({
        "questions_count": len(questions),
        "question_source": str(args.questions),
        "selection_note": (
            "Các câu hỏi tự lọc, chưa được người duyệt; reviewed=false cho toàn bộ."
        ),
    })
    (CHUNK_EVAL_DIR / "selection.json").write_text(
        json.dumps(selection, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    selected_rows = [row for row in results if row["k"] == args.k]
    for metric, low_key, high_key, filename in (
        ("hit", "hit_ci_low", "hit_ci_high", "hit_rate.png"),
        ("mrr", "mrr_ci_low", "mrr_ci_high", "mrr.png"),
    ):
        x = [row["chunk_size"] for row in selected_rows]
        means = [row[metric] for row in selected_rows]
        lower = [row[metric] - row[low_key] for row in selected_rows]
        upper = [row[high_key] - row[metric] for row in selected_rows]
        plt.errorbar(x, means, yerr=[lower, upper], marker="o", capsize=3)
        plt.xlabel("Chunk size (tokens)")
        plt.ylabel(metric)
        plt.tight_layout()
        plt.savefig(CHUNK_EVAL_DIR / "figures" / filename)
        plt.close()
    print(json.dumps(selection, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
