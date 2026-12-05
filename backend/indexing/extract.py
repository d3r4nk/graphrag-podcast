import hashlib
import json
import time
from pathlib import Path

import ollama
import httpx

from config import GEN_MODEL, NUM_CTX, OLLAMA_HOST, PROCESSED_DIR
from backend.indexing.validators import validate_extraction

CACHE_PATH = PROCESSED_DIR / "graph_cache" / "extractions.jsonl"


def _chunk_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_cache() -> dict[str, dict]:
    if not CACHE_PATH.exists():
        return {}
    cache = {}
    for line in CACHE_PATH.read_text(encoding="utf-8").splitlines():
        try:
            item = json.loads(line)
            cache[item["chunk_id"]] = item
        except (json.JSONDecodeError, KeyError):
            continue
    return cache


def _request(client: ollama.Client, prompt: str) -> tuple[dict, bool, int, float]:
    low_quality = False
    total_calls = 0
    elapsed = 0.0
    last_payload = {"entities": [], "relationships": []}
    for attempt in range(3):
        repair = ""
        if attempt:
            repair = (
                "\nYour previous response was invalid. Return exactly one JSON object with "
                "keys entities and relationships. Each entity needs name, type, description. "
                "Each relationship needs source, target, description, strength."
            )
        start = time.monotonic()
        try:
            response = client.chat(
                model=GEN_MODEL,
                messages=[{"role": "user", "content": prompt + repair}],
                format="json",
                options={"temperature": 0.1, "num_ctx": NUM_CTX},
            )
            elapsed += time.monotonic() - start
            total_calls += 1
            last_payload, valid = validate_extraction(response.message.content)
            if valid:
                return last_payload, False, total_calls, elapsed
        except (ollama.ResponseError, httpx.HTTPError, ConnectionError, TimeoutError, OSError):
            elapsed += time.monotonic() - start
            total_calls += 1
            low_quality = True
    return last_payload, True, total_calls, elapsed


def extract_chunk(client: ollama.Client, chunk: dict) -> dict:
    base = (
        "Extract named entities and relationships from this English podcast transcript chunk. "
        "Entity types may include person, organization, technology, concept, event, or location. "
        "Keep names grounded in the text. Return JSON: "
        '{"entities":[{"name":"Ada Lovelace","type":"person","description":"..."}],'
        '"relationships":[{"source":"Ada Lovelace","target":"analytical engine",'
        '"description":"designed","strength":7}]}. Use empty arrays when none are found.\n\n'
        "CHUNK:\n" + chunk["text"]
    )
    extracted, low1, calls1, seconds1 = _request(client, base)
    known_names = {entity["name"].casefold() for entity in extracted["entities"]}
    glean = (
        "Review this English transcript chunk for important named entities or relationships "
        "missed in the first extraction. Return only additional items in the same JSON schema. "
        "Do not repeat known entity names.\nKnown names: "
        + json.dumps(sorted(known_names), ensure_ascii=False)
        + "\n\nCHUNK:\n" + chunk["text"]
    )
    additional, low2, calls2, seconds2 = _request(client, glean)
    entities = extracted["entities"] + [
        entity for entity in additional["entities"]
        if entity["name"].casefold() not in known_names
    ]
    valid_names = {entity["name"].casefold() for entity in entities}
    relation_candidates = extracted["relationships"] + additional["relationships"]
    relationships = []
    for relation in relation_candidates:
        if relation["source"].casefold() in valid_names and relation["target"].casefold() in valid_names:
            relationships.append(relation)
    return {
        "chunk_id": chunk["chunk_id"],
        "content_hash": _chunk_hash(chunk["text"]),
        "entities": entities,
        "relationships": relationships,
        "dropped_relationships": len(relation_candidates) - len(relationships),
        "low_quality": low1 or low2,
        "llm_calls": calls1 + calls2,
        "seconds": seconds1 + seconds2,
    }


def extract_all(chunks: list[dict], limit: int | None = None) -> list[dict]:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    cache = load_cache()
    client = ollama.Client(host=OLLAMA_HOST, timeout=240)
    selected = chunks[:limit] if limit is not None else chunks
    results = []
    for index, chunk in enumerate(selected, start=1):
        existing = cache.get(chunk["chunk_id"])
        if existing and existing.get("content_hash") == _chunk_hash(chunk["text"]):
            result = existing
        else:
            result = extract_chunk(client, chunk)
            cache[chunk["chunk_id"]] = result
            CACHE_PATH.write_text(
                "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in cache.values()),
                encoding="utf-8",
            )
        results.append(result)
        print(
            f"Extraction {index}/{len(selected)}: {chunk['chunk_id']}, "
            f"entities={len(result['entities'])}, dropped_relations="
            f"{result.get('dropped_relationships', 0)}, calls={result['llm_calls']}"
        )
    return results


def main() -> None:
    chunks_path = PROCESSED_DIR / "chunks_paper600.jsonl"
    chunks = [json.loads(line) for line in chunks_path.read_text(encoding="utf-8").splitlines()]
    extract_all(chunks)


if __name__ == "__main__":
    main()
