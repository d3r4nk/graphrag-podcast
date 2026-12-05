import hashlib
import json
import time
from pathlib import Path

import ollama
import httpx

from backend.indexing.validators import validate_report
from config import GEN_MODEL, NUM_CTX, OLLAMA_HOST, PROCESSED_DIR
from data.src.tokens import count_tokens

CACHE_DIR = PROCESSED_DIR / "graph_cache" / "community_reports"


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _generate(client: ollama.Client, prompt: str) -> tuple[dict, bool, int, float]:
    calls = 0
    elapsed = 0.0
    last = {"title": "", "summary": "", "rating": 0, "findings": []}
    for attempt in range(3):
        instruction = ""
        if attempt:
            instruction = (
                "\nRepair the previous output. Return a JSON object with title, summary, rating "
                "from 0 to 10, and one to five findings with summary and explanation."
            )
        started = time.monotonic()
        try:
            response = client.chat(
                model=GEN_MODEL,
                messages=[{"role": "user", "content": prompt + instruction}],
                format="json",
                options={"temperature": 0.1, "num_ctx": NUM_CTX},
            )
            elapsed += time.monotonic() - started
            calls += 1
            last, valid = validate_report(response.message.content)
            if valid:
                return last, False, calls, elapsed
        except (ollama.ResponseError, httpx.HTTPError, ConnectionError, TimeoutError, OSError):
            elapsed += time.monotonic() - started
            calls += 1
    return last, True, calls, elapsed


def generate_reports(graph_data: dict) -> tuple[list[dict], dict]:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    entities = {item["entity_id"]: item for item in graph_data["entities"]}
    reports = {}
    calls_total = 0
    seconds_total = 0.0
    low_quality_count = 0
    client = ollama.Client(host=OLLAMA_HOST, timeout=300)
    entity_weights = {}
    for relation in graph_data["relations"]:
        entity_weights[relation["source"]] = entity_weights.get(relation["source"], 0.0) + relation["weight"]
        entity_weights[relation["target"]] = entity_weights.get(relation["target"], 0.0) + relation["weight"]
    community_weights = {
        item["community_id"]: sum(entity_weights.get(member, 0.0) for member in item["members"])
        for item in graph_data["communities"]
    }
    communities = sorted(
        graph_data["communities"], key=lambda item: item["paper_level"], reverse=True
    )
    for community in communities:
        member_context = [
            {
                "name": entities[member]["name"],
                "type": entities[member]["type"],
                "description": entities[member]["description"],
            }
            for member in sorted(
                community["members"],
                key=lambda member: entity_weights.get(member, 0.0),
                reverse=True,
            ) if member in entities
        ]
        child_communities = [
            item
            for item in graph_data["communities"]
            if item.get("parent_id") == community["community_id"]
            and item["community_id"] in reports
        ]
        child_communities.sort(
            key=lambda item: community_weights[item["community_id"]], reverse=True
        )
        context = {"level": community["level"], "entities": [], "child_reports": []}
        budget = max(1000, NUM_CTX - 1800)
        if child_communities:
            for child in child_communities:
                context["child_reports"].append({
                    "title": reports[child["community_id"]]["title"],
                    "summary": reports[child["community_id"]]["summary"],
                    "findings": reports[child["community_id"]]["findings"],
                })
                if count_tokens(json.dumps(context, ensure_ascii=False)) > budget:
                    context["child_reports"].pop()
                    break
        else:
            for entity in member_context:
                context["entities"].append(entity)
                if count_tokens(json.dumps(context, ensure_ascii=False)) > budget:
                    context["entities"].pop()
                    break
        source = json.dumps(context, ensure_ascii=False)
        digest = _hash(community["community_id"] + source)
        cache_path = CACHE_DIR / f"{digest}.json"
        if cache_path.exists():
            saved = json.loads(cache_path.read_text(encoding="utf-8"))
            report = saved["report"]
            calls = saved.get("llm_calls", 0)
            seconds = saved.get("seconds", 0.0)
            low_quality = saved.get("low_quality", False)
        else:
            prompt = (
                "Write a concise English report about this community in a podcast transcript "
                "knowledge graph. Use only the supplied evidence. Return JSON with title, summary, "
                "rating from 0 to 10, and one to five findings. Each finding has summary and "
                "explanation. Do not invent facts.\n\nCOMMUNITY EVIDENCE:\n" + source
            )
            report, low_quality, calls, seconds = _generate(client, prompt)
            cache_path.write_text(json.dumps({
                "report": report, "low_quality": low_quality,
                "llm_calls": calls, "seconds": seconds,
            }, ensure_ascii=False), encoding="utf-8")
        reports[community["community_id"]] = report
        community.update(report)
        community["low_quality"] = low_quality
        calls_total += calls
        seconds_total += seconds
        low_quality_count += int(low_quality)
        print(
            f"Community reports {len(reports)}/{len(communities)} "
            f"{community['community_id']}, calls={calls}, low_quality={low_quality}"
        )
    return communities, {
        "report_count": len(communities),
        "llm_calls": calls_total,
        "seconds": seconds_total,
        "low_quality_count": low_quality_count,
    }
