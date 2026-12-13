import re
import time
import json
import random

import ollama
import httpx
from neo4j.exceptions import Neo4jError


from backend.graphdb import GraphDB
from backend.service import Answer, ContextItem
from config import EMBED_MODEL, ENABLE_TS, GEN_MODEL, NUM_CTX, OLLAMA_HOST, SEED
from data.src.tokens import count_tokens

_SYSTEM = (
    "Answer in clear English using only the supplied context. If the context does not support "
    "a claim, say so. Be direct, accurate, and do not invent facts. Copy every proper name "
    "exactly as spelled in the question or supplied evidence. Never alter, shorten, or guess "
    "the spelling of a name; if its spelling is not available, say you cannot verify it."
)
_SCORE = re.compile(r"(?:useful\s*score|score)\s*[:=]\s*(\d{1,3})", re.IGNORECASE)


class GraphRAGService:
    def __init__(self):
        self.db = GraphDB()
        self.client = ollama.Client(host=OLLAMA_HOST, timeout=300)
    import difflib

    def _load_vocab(self):
        rows = self.db.execute("MATCH (e:Entity) RETURN e.name AS name")
        words = set()
        for r in rows:
            for w in re.findall(r"[A-Z][a-z]{4,}", r["name"] or ""):
                words.add(w)
        self._vocab = sorted(words)

    def _fix_names(self, text: str) -> str:
        if not hasattr(self, "_vocab"):
            self._load_vocab()
        def fix(m):
            w = m.group(0)
            if w in self._vocab:
                return w
            close = difflib.get_close_matches(w, self._vocab, n=1, cutoff=0.8)
            return close[0] if close and close[0][:3] == w[:3] else w
        return re.sub(r"\b[A-Z][a-z]{4,}\b", fix, text)

    def available_conditions(self) -> list[str]:
        result = self.db.execute(
            "MATCH (c:Community) RETURN DISTINCT c.paper_level AS level ORDER BY level"
        )
        conditions = ["normal", "ss"]
        conditions.extend(f"c{row['level']}" for row in result)
        if ENABLE_TS:
            conditions.append("ts")
        return conditions

    def status(self) -> dict:
        self.db.verify_connectivity()
        counts = self.db.execute(
            "MATCH (n) RETURN labels(n)[0] AS label, count(*) AS count"
        )
        return {"service": "graphrag", "available": True, "nodes": counts}

    def _chat(self, prompt: str) -> str:
        response = self.client.chat(
            model=GEN_MODEL,
            messages=[
                {"role": "system", "content": _SYSTEM},
                {"role": "user", "content": prompt},
            ],
            options={"temperature": 0, "seed": SEED, "num_ctx": NUM_CTX},
        )
        return response.message.content.strip()

    def _embed_question(self, question: str) -> list[float]:
        return self.client.embed(model=EMBED_MODEL, input=question).embeddings[0]

    def _normal(self, question: str) -> tuple[str, list[ContextItem], int]:
        return self._chat(question), [], 1

    def _ss(self, question: str) -> tuple[str, list[ContextItem], int, int]:
        vector = self._embed_question(question)
        rows = self.db.execute(
            "CALL db.index.vector.queryNodes('chunk_embedding_index', 20, $vector) "
            "YIELD node, score RETURN node.chunk_id AS chunk_id, node.doc_id AS doc_id, "
            "node.text AS text, score ORDER BY score DESC",
            {"vector": vector},
        )
        context = []
        token_total = 0
        for row in rows:
            n_tokens = count_tokens(row["text"])
            if token_total + n_tokens > NUM_CTX - 1200:
                continue
            token_total += n_tokens
            context.append(ContextItem(
                kind="chunk", ref_id=row["chunk_id"], title=row["doc_id"],
                text=row["text"], score=float(row["score"]),
            ))
        prompt = (
            f"Question: {question}\n\nRetrieved transcript chunks:\n"
            + "\n\n".join(f"[{item.ref_id}]\n{item.text}" for item in context)
        )
        return self._chat(prompt), context, 2, token_total

    def _communities(self, level: int) -> list[dict]:
        rows = self.db.execute(
            "MATCH (c:Community {paper_level: $level}) "
            "RETURN c.community_id AS community_id, c.title AS title, "
            "c.summary AS summary, c.findings_json AS findings_json, c.rating AS rating "
            "ORDER BY c.community_id",
            {"level": level},
        )
        for row in rows:
            row["findings"] = json.loads(row.pop("findings_json") or "[]")
        return rows

    def _map_reduce(self, question: str, items: list[dict], kind: str) -> tuple[str, list[ContextItem], int, int]:
        prompt_budget = max(1000, NUM_CTX - 1800)
        items = list(items)
        random.Random(SEED).shuffle(items)
        groups: list[list[dict]] = []
        current: list[dict] = []
        current_tokens = 0
        for item in items:
            text = self._item_text(item, kind)
            tokens = count_tokens(text)
            if current and current_tokens + tokens > prompt_budget:
                groups.append(current)
                current, current_tokens = [], 0
            current.append({**item, "_text": text})
            current_tokens += tokens
        if current:
            groups.append(current)
        mapped = []
        context = []
        call_count = 0
        token_total = 0
        for index, group in enumerate(groups, start=1):
            group_text = "\n\n".join(item["_text"] for item in group)
            token_total += count_tokens(group_text)
            result = self._chat(
                f"Question: {question}\n\nEvidence group {index}/{len(groups)}:\n{group_text}\n\n"
                "Provide a concise evidence-based partial answer, followed by "
                "'Useful score: N' where N is an integer from 0 to 100."
            )
            call_count += 1
            score_match = _SCORE.search(result)
            score = max(0, min(100, int(score_match.group(1)))) if score_match else 50
            if score > 0:
                mapped.append((score, result))
            for item in group:
                context.append(ContextItem(
                    kind=kind,
                    ref_id=item.get("community_id", item.get("chunk_id", "")),
                    title=item.get("title", ""),
                    text=item["_text"],
                    score=float(score),
                ))
        mapped.sort(key=lambda pair: pair[0], reverse=True)
        selected = []
        selected_tokens = 0
        for score, text in mapped:
            size = count_tokens(text)
            if selected and selected_tokens + size > prompt_budget:
                continue
            selected.append(text)
            selected_tokens += size
        final = self._chat(
            f"Question: {question}\n\nSynthesize a direct, comprehensive answer from these "
            "useful evidence summaries. Do not add unsupported facts.\n\n"
            + "\n\n".join(selected)
        )
        return final, context, call_count + 1, token_total

    @staticmethod
    def _item_text(item: dict, kind: str) -> str:
        if kind == "chunk":
            return f"[{item.get('chunk_id', '')}] {item.get('text', '')}"
        findings = item.get("findings") or []
        if isinstance(findings, list):
            findings_text = "\n".join(
                f"- {finding.get('summary', '')}: {finding.get('explanation', '')}"
                for finding in findings if isinstance(finding, dict)
            )
        else:
            findings_text = str(findings)
        return (
            f"[{item.get('community_id', '')}] {item.get('title', '')}\n"
            f"{item.get('summary', '')}\n{findings_text}"
        )

    def answer(self, condition: str, question: str) -> Answer:
        if condition not in self.available_conditions():
            return Answer(condition, question, "", error="Điều kiện chưa khả dụng")
        started = time.monotonic()
        try:
            if condition == "normal":
                text, context, calls = self._normal(question)
                tokens = 0
            elif condition == "ss":
                text, context, calls, tokens = self._ss(question)
            elif condition == "ts":
                rows = self.db.execute(
                    "MATCH (c:Chunk) RETURN c.chunk_id AS chunk_id, c.text AS text "
                    "ORDER BY c.index LIMIT 1000"
                )
                text, context, calls, tokens = self._map_reduce(question, rows, "chunk")
            else:
                level = int(condition[1:])
                reports = self._communities(level)
                text, context, calls, tokens = self._map_reduce(question, reports, "community")
        except (ollama.ResponseError, httpx.HTTPError, Neo4jError, ConnectionError, TimeoutError, OSError) as exc:
            text = self._fix_names(text) 
            return Answer(
                condition=condition, question=question, text="", error=str(exc),
                seconds=time.monotonic() - started,
            )
        return Answer(
            condition=condition,
            question=question,
            text=text,
            ctx_tokens=tokens,
            llm_calls=calls,
            seconds=time.monotonic() - started,
            context=context,
        )

    def close(self) -> None:
        self.db.close()
