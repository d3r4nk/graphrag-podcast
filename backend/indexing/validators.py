import json
import re
from typing import Any


def decode_json_object(raw: str) -> tuple[dict, bool]:
    try:
        value = json.loads(raw)
        if isinstance(value, dict):
            return value, True
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if match:
        try:
            value = json.loads(match.group(0))
            if isinstance(value, dict):
                return value, False
        except json.JSONDecodeError:
            pass
    return {}, False


def validate_extraction(raw: str) -> tuple[dict, bool]:
    payload, decoded = decode_json_object(raw)
    entities = payload.get("entities", [])
    relationships = payload.get("relationships", payload.get("relations", []))
    entity_count = len(entities) if isinstance(entities, list) else -1
    relationship_count = len(relationships) if isinstance(relationships, list) else -1
    valid_entities = []
    if isinstance(entities, list):
        for item in entities:
            if not isinstance(item, dict):
                continue
            name, kind = item.get("name"), item.get("type")
            description = item.get("description", "")
            if isinstance(name, str) and name.strip() and isinstance(kind, str):
                valid_entities.append({
                    "name": name.strip(),
                    "type": kind.strip(),
                    "description": str(description).strip(),
                })
    valid_relationships = []
    if isinstance(relationships, list):
        for item in relationships:
            if not isinstance(item, dict):
                continue
            if all(isinstance(item.get(key), str) and item[key].strip()
                   for key in ("source", "target", "description")):
                try:
                    strength = max(1.0, min(10.0, float(item.get("strength", 1))))
                except (TypeError, ValueError):
                    continue
                valid_relationships.append({
                    "source": item["source"].strip(),
                    "target": item["target"].strip(),
                    "description": item["description"].strip(),
                    "strength": strength,
                })
    valid_shape = (
        decoded
        and isinstance(payload.get("entities"), list)
        and ("relationships" in payload or "relations" in payload)
        and isinstance(payload.get("relationships", payload.get("relations", [])), list)
        and len(valid_entities) == entity_count
        and len(valid_relationships) == relationship_count
    )
    return {"entities": valid_entities, "relationships": valid_relationships}, valid_shape


def validate_report(raw: str) -> tuple[dict, bool]:
    payload, decoded = decode_json_object(raw)
    findings = payload.get("findings", [])
    if not isinstance(findings, list):
        findings = []
    valid_findings = [
        {"summary": str(item["summary"]).strip(), "explanation": str(item["explanation"]).strip()}
        for item in findings
        if isinstance(item, dict)
        and isinstance(item.get("summary"), str)
        and isinstance(item.get("explanation"), str)
        and item["summary"].strip()
        and item["explanation"].strip()
    ][:5]
    try:
        rating = max(0.0, min(10.0, float(payload.get("rating", 0))))
    except (ValueError, TypeError):
        rating = 0.0
    valid = (
        decoded
        and isinstance(payload.get("title"), str)
        and isinstance(payload.get("summary"), str)
        and 1 <= len(valid_findings) <= 5
    )
    return {
        "title": str(payload.get("title", "")).strip(),
        "summary": str(payload.get("summary", "")).strip(),
        "rating": rating,
        "findings": valid_findings,
    }, valid
