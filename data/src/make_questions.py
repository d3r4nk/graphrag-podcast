import csv
import hashlib
import json
import random
import re
from pathlib import Path

import numpy as np
import ollama
import httpx

from config import EMBED_MODEL, GEN_MODEL, OLLAMA_HOST, PROCESSED_DIR, SEED

SUGGESTED = Path("data/chunk_eval/questions_suggested.csv")
FORBIDDEN = re.compile(
    r"\b(this passage|the passage|the text|this episode|the episode|the speaker|the guest|"
    r"this transcript|the transcript)\b",
    re.IGNORECASE,
)
WORD = re.compile(r"\b[\w'-]+\b")


def sample_passages(documents: list[dict], per_doc: int = 18) -> list[dict]:
    rng = random.Random(SEED)
    samples = []
    for doc in documents:
        words = list(WORD.finditer(doc["text"]))
        starts = list(range(0, max(0, len(words) - 200), 30))
        rng.shuffle(starts)
        used = 0
        for word_start in starts:
            length = rng.randint(120, 200)
            word_end = min(len(words), word_start + length)
            if word_end - word_start < 120:
                continue
            start_char, end_char = words[word_start].start(), words[word_end - 1].end()
            excerpt = doc["text"][start_char:end_char]
            digest = hashlib.sha256(f"{doc['doc_id']}:{start_char}:{end_char}".encode()).hexdigest()
            samples.append({
                "doc_id": doc["doc_id"], "char_start": start_char,
                "char_end": end_char, "text": excerpt, "sample_id": digest,
            })
            used += 1
            if used >= per_doc:
                break
    return samples


def _client() -> ollama.Client:
    return ollama.Client(host=OLLAMA_HOST, timeout=180)


def generate_questions(documents: list[dict], target: int = 60) -> list[dict]:
    cache_path = Path(".cache/question_generation.jsonl")
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    cache: dict[str, str] = {}
    if cache_path.exists():
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            try:
                item = json.loads(line)
                cache[item["sample_id"]] = item["question"]
            except (json.JSONDecodeError, KeyError):
                continue
    client = _client()
    candidates = []
    cache_records = []
    for sample in sample_passages(documents, per_doc=24):
        question = cache.get(sample["sample_id"], "")
        if not question:
            prompt = (
                "Write exactly one self-contained English question that can be answered from "
                "the excerpt. Mention specific people, topics, events, or numbers from it. "
                "Do not refer to an episode, passage, text, transcript, speaker, or guest. "
                "Return only the question, with no answer.\n\nEXCERPT:\n" + sample["text"]
            )
            for attempt in range(3):
                try:
                    response = client.chat(
                        model=GEN_MODEL,
                        messages=[{"role": "user", "content": prompt}],
                        options={"temperature": 0.2, "num_ctx": 8192},
                    )
                except (ollama.ResponseError, httpx.HTTPError, ConnectionError, TimeoutError, OSError):
                    if attempt == 2:
                        raise
                    continue
                question = response.message.content.strip().strip('"')
                if len(WORD.findall(question)) >= 8 and not FORBIDDEN.search(question):
                    break
                prompt = (
                    "Rewrite as exactly one self-contained English question with at least eight "
                    "words. Name specific context from the excerpt. Do not use any reference to "
                    "an episode, passage, text, transcript, speaker, or guest. Return only the question.\n\n"
                    "EXCERPT:\n" + sample["text"] + "\n\nINVALID QUESTION:\n" + question
                )
                question = ""
            if not question:
                continue
            cache_records.append({"sample_id": sample["sample_id"], "question": question})
        if len(WORD.findall(question)) < 8 or FORBIDDEN.search(question):
            continue
        candidates.append({**sample, "question": question, "reviewed": False})
        if len(candidates) >= target * 2:
            break
    if cache_records:
        with cache_path.open("a", encoding="utf-8") as file:
            for item in cache_records:
                file.write(json.dumps(item, ensure_ascii=False) + "\n")
    if len(candidates) < target:
        raise RuntimeError(f"Sinh được {len(candidates)} câu hợp lệ, cần tối thiểu {target}")
    raw_questions = [item["question"] for item in candidates]
    vectors = client.embed(model=EMBED_MODEL, input=raw_questions).embeddings
    kept = []
    kept_vectors = []
    for index, item in enumerate(candidates):
        vector = np.asarray(vectors[index], dtype=float)
        duplicate = any(
            float(np.dot(vector, previous) / (
                np.linalg.norm(vector) * np.linalg.norm(previous) + 1e-12
            )) > 0.92
            for previous in kept_vectors
        )
        if duplicate:
            continue
        kept.append(item)
        kept_vectors.append(vector)
        if len(kept) == target:
            break
    return kept


def main() -> None:
    source = PROCESSED_DIR / "documents.jsonl"
    documents = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines()]
    questions = generate_questions(documents)
    SUGGESTED.parent.mkdir(parents=True, exist_ok=True)
    fields = ["question", "doc_id", "char_start", "char_end", "reviewed"]
    with SUGGESTED.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for item in questions:
            writer.writerow({key: item[key] for key in fields})
    print(f"Đã sinh {len(questions)} câu hỏi; reviewed=false cho toàn bộ.")


if __name__ == "__main__":
    main()
