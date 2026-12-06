import hashlib
import json
import re
import time
from difflib import SequenceMatcher
from pathlib import Path

import ollama
import httpx

from backend.graphdb import GraphDB
from config import GEN_MODEL, NUM_CTX, OLLAMA_HOST, SEED
from backend.indexing.validators import decode_json_object

OUTPUT = Path("evaluate/questions/sensemaking_30.jsonl")
CACHE = Path(".cache/sensemaking_generation.json")
FORBIDDEN = re.compile(
    r"\b(this episode|the episode|this transcript|the transcript|this podcast episode|the guest)\b",
    re.IGNORECASE,
)
CROSS_DATASET = re.compile(
    r"\b(across|throughout|recurring|patterns?|compare|contrasts?|different guests|"
    r"interviews|conversations|themes|perspectives|collectively|multiple)\b",
    re.IGNORECASE,
)
WORD = re.compile(r"\b[\w'-]+\b")


def valid_question(question: str, prior: list[str]) -> bool:
    value = question.strip()
    word_count = len(WORD.findall(value))
    if not value.endswith("?") or not 12 <= word_count <= 40:
        return False
    if FORBIDDEN.search(value) or not CROSS_DATASET.search(value):
        return False
    normalized = re.sub(r"\W+", " ", value.casefold()).strip()
    for previous in prior:
        other = re.sub(r"\W+", " ", previous.casefold()).strip()
        if normalized == other or SequenceMatcher(None, normalized, other).ratio() >= 0.86:
            return False
    return True


class QuestionGenerator:
    def __init__(self):
        self.client = ollama.Client(host=OLLAMA_HOST, timeout=240)
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        self.cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
        self.calls = 0
        self.seconds = 0.0
        self.low_quality = 0

    def json_call(self, prompt: str, key: str, expected_key: str, expected_count: int) -> list[dict]:
        if key in self.cache:
            return self.cache[key]
        last_items = []
        for attempt in range(3):
            repair = ""
            if attempt:
                repair = (
                    f"\nRepair the output as valid JSON with an array named {expected_key} "
                    f"containing exactly {expected_count} suitable objects."
                )
            started = time.monotonic()
            try:
                response = self.client.chat(
                    model=GEN_MODEL,
                    messages=[{"role": "user", "content": prompt + repair}],
                    format="json",
                    options={"temperature": 0.2, "num_ctx": NUM_CTX},
                )
            except (ollama.ResponseError, httpx.HTTPError, ConnectionError, TimeoutError, OSError):
                self.seconds += time.monotonic() - started
                self.calls += 1
                continue
            self.seconds += time.monotonic() - started
            self.calls += 1
            payload, decoded = decode_json_object(response.message.content)
            items = payload.get(expected_key, [])
            if isinstance(items, list):
                last_items = [item for item in items if isinstance(item, dict)]
            if decoded and len(last_items) == expected_count:
                self.cache[key] = last_items
                CACHE.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")
                return last_items
        self.low_quality += 1
        if last_items:
            self.cache[key] = last_items
            CACHE.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")
        return last_items


def load_topics() -> list[str]:
    db = GraphDB()
    try:
        rows = db.execute(
            "MATCH (e:Entity) RETURN e.name AS topic "
            "ORDER BY e.mentions DESC, topic LIMIT 40"
        )
    finally:
        db.close()
    return [row["topic"] for row in rows]


def generate() -> tuple[list[dict], dict]:
    generator = QuestionGenerator()
    topics = load_topics()
    personas = generator.json_call(
        "You are designing sensemaking research questions for a selected collection of English "
        "technology podcast interviews. Create exactly five distinct plausible user personas. "
        "Return JSON with a personas array. Each object has persona_id, role, and goals.",
        "personas", "personas", 5,
    )
    if len(personas) != 5:
        raise RuntimeError(f"Sinh được {len(personas)} persona, cần đúng 5")
    task_groups = []
    prior_tasks = []
    for persona in personas:
        persona_id = str(persona.get("persona_id", f"persona_{len(task_groups)+1}"))
        prompt = (
            "For this persona, create exactly three distinct research tasks answerable solely "
            "from what speakers say in the supplied podcast interview transcripts. Each task must "
            "synthesize multiple interviews or recurring themes. Do not ask for surveys, audience "
            "engagement, external research, financial metrics, exact frequency counts, time trends, "
            "or future predictions. Use the supplied extracted topic names as hints, not verified "
            "claims, and do not invent unsupported topics. Make each task meaningfully different from the prior tasks and "
            "from the other tasks for this persona. Return JSON with a tasks array; each object has "
            "task_id and task.\nPERSONA:\n" + json.dumps(persona, ensure_ascii=False)
            + "\nPRIOR TASKS:\n" + json.dumps(prior_tasks, ensure_ascii=False)
            + "\nEXTRACTED TOPICS:\n" + json.dumps(topics, ensure_ascii=False)
        )
        tasks = generator.json_call(
            prompt, f"tasks:v3:{persona_id}", "tasks", 3
        )
        if len(tasks) != 3:
            raise RuntimeError(f"Persona {persona_id} chỉ có {len(tasks)} tác vụ hợp lệ")
        prior_tasks.extend(str(task.get("task", "")) for task in tasks)
        task_groups.append((persona, tasks))
    output = []
    prior = []
    for persona, tasks in task_groups:
        persona_id = str(persona.get("persona_id", "persona"))
        for task_index, task in enumerate(tasks, start=1):
            task_id = str(task.get("task_id", f"{persona_id}_task_{task_index}"))
            accepted = []
            for attempt in range(3):
                prompt = (
                    "For the user persona and research task below, create exactly two concise, "
                    "self-contained English questions (12 to 40 words each) that are answerable "
                    "from the podcast interview content. Require synthesis across recurring themes "
                    "or multiple interviews, not a single event. Avoid future predictions, exact "
                    "frequency/count requests, and external facts. Make the two questions meaningfully "
                    "different in analytic angle, and avoid repeating any prior question listed below. "
                    "Do not write 'this episode' or refer to 'the transcript'. Return JSON with a "
                    "questions array of objects, each containing question. Do not refer to an "
                    "unnamed person as 'the guest'.\nPERSONA:\n"
                    + json.dumps(persona, ensure_ascii=False)
                    + "\nTASK:\n" + json.dumps(task, ensure_ascii=False)
                    + "\nPRIOR QUESTIONS:\n" + json.dumps(prior + accepted, ensure_ascii=False)
                    + "\nEXTRACTED TOPICS:\n" + json.dumps(topics, ensure_ascii=False)
                )
                candidates = generator.json_call(
                    prompt, f"questions:v4:{task_id}:{attempt}", "questions", 2
                )
                for candidate in candidates:
                    question = str(candidate.get("question", "")).strip()
                    if valid_question(question, prior + accepted):
                        accepted.append(question)
                if len(accepted) >= 2:
                    break
            if len(accepted) < 2:
                raise RuntimeError(
                    f"Tác vụ {task_id} chỉ có {len(accepted)} câu đạt bộ lọc tự động"
                )
            for question_index, question in enumerate(accepted[:2], start=1):
                prior.append(question)
                output.append({
                    "question_id": f"q{len(output)+1:02d}",
                    "question": question,
                    "persona_id": persona_id,
                    "persona": str(persona.get("role", "")),
                    "task_id": task_id,
                    "task": str(task.get("task", "")),
                    "reviewed": False,
                })
    if len(output) != 30:
        raise RuntimeError(f"Cần 30 câu hỏi, đã sinh {len(output)}")
    return output, {
        "llm_calls": generator.calls,
        "seconds": generator.seconds,
        "low_quality_outputs": generator.low_quality,
        "topic_count": len(topics),
    }


def main() -> None:
    questions, stats = generate()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in questions),
        encoding="utf-8",
    )
    print(json.dumps({
        **stats, "question_count": len(questions), "reviewed": False,
        "filters": ["self-contained", "not episode/transcript-specific", "cross-dataset", "deduplicated"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
