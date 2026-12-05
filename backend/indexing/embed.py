import hashlib
import json
from pathlib import Path

import ollama

from config import EMBED_MODEL, OLLAMA_HOST, PROCESSED_DIR

CACHE = Path(".cache/graph_embeddings.json")


def embed_chunks(chunks: list[dict]) -> tuple[list[list[float]], int]:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    client = ollama.Client(host=OLLAMA_HOST, timeout=300)
    keys = [
        hashlib.sha256(item["text"].encode("utf-8")).hexdigest()
        for item in chunks
    ]
    missing = [index for index, key in enumerate(keys) if key not in cache]
    call_count = 0
    for start in range(0, len(missing), 16):
        indexes = missing[start : start + 16]
        result = client.embed(
            model=EMBED_MODEL,
            input=[chunks[index]["text"] for index in indexes],
        )
        call_count += 1
        for index, vector in zip(indexes, result.embeddings):
            cache[keys[index]] = vector
        CACHE.write_text(json.dumps(cache), encoding="utf-8")
        print(f"Chunk embeddings {min(start + 16, len(missing))}/{len(missing)}")
    vectors = [cache[key] for key in keys]
    dimensions = {len(vector) for vector in vectors}
    if dimensions and dimensions != {1024}:
        raise ValueError(f"bge-m3 cần vector 1024 chiều, thực nhận {sorted(dimensions)}")
    return vectors, call_count
