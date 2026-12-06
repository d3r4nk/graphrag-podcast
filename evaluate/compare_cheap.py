import itertools
import json
import math
import re
import warnings
from html import escape
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import ollama
from scipy.stats import rankdata, wilcoxon

from backend.graphdb import GraphDB
from config import EVALUATE_DIR, OLLAMA_HOST
from data.src import tokens as token_utils
from data.src.tokens import count_tokens

CONDITIONS = ("ss", "c0", "c1", "c2", "c3")
METRICS = (
    "distinct_entities",
    "entities_per_100_words",
    "sentence_count",
    "sentence_diversity",
)
WORD_PATTERN = re.compile(r"\b[\w'-]+\b", re.UNICODE)
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
EMBED_MODEL = "bge-m3"
RESULTS_DIR = EVALUATE_DIR / "results"


def load_answers(answer_dir: Path, conditions: tuple[str, ...] = CONDITIONS):
    answers = {}
    excluded = {}
    missing = []
    for condition in conditions:
        path = answer_dir / f"{condition}.jsonl"
        if not path.exists():
            missing.append(condition)
            excluded[condition] = 0
            continue
        rows = []
        excluded_count = 0
        seen_ids = set()
        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            row = json.loads(line)
            error = row.get("error")
            if error is not None and str(error).strip():
                excluded_count += 1
                continue
            question_id = str(row.get("question_id", "")).strip()
            if not question_id:
                raise ValueError(f"{path}:{line_number}: thiếu question_id")
            if question_id in seen_ids:
                raise ValueError(f"{path}:{line_number}: question_id trùng {question_id}")
            seen_ids.add(question_id)
            rows.append(row)
        answers[condition] = {str(row["question_id"]): row for row in rows}
        excluded[condition] = excluded_count
    return answers, excluded, missing


def count_words(text: str) -> int:
    return len(WORD_PATTERN.findall(text or ""))


def count_distinct_entity_mentions(text: str, entity_names: list[str]) -> int:
    normalized_text = text or ""
    seen = set()
    for name in entity_names:
        value = str(name).strip()
        if value and re.search(r"(?<!\w)" + re.escape(value) + r"(?!\w)", normalized_text, re.I):
            seen.add(value.casefold())
    return len(seen)


def mentions_per_100_words(entity_count: int, word_count: int):
    return entity_count * 100 / word_count if word_count else None


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in SENTENCE_SPLIT.split((text or "").strip()) if part.strip()]


def mean_pairwise_cosine_distance(vectors) -> float | None:
    values = np.asarray(vectors, dtype=float)
    if len(values) < 2:
        return None
    distances = []
    for left, right in itertools.combinations(values, 2):
        denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
        if denominator == 0:
            continue
        similarity = float(np.dot(left, right) / denominator)
        distances.append(1 - min(1.0, max(-1.0, similarity)))
    return float(np.mean(distances)) if distances else None


def diversity_by_answer(records: list[dict], embed_sentences):
    split = {record["question_id"]: split_sentences(str(record.get("text", ""))) for record in records}
    flat_sentences = [
        sentence
        for sentences in split.values()
        if len(sentences) >= 2
        for sentence in sentences
    ]
    vectors = iter(embed_sentences(flat_sentences)) if flat_sentences else iter(())
    output = {}
    for question_id, sentences in split.items():
        if len(sentences) < 2:
            output[question_id] = None
            continue
        sentence_vectors = [next(vectors) for _ in sentences]
        output[question_id] = mean_pairwise_cosine_distance(sentence_vectors)
    return output


def holm_adjust(p_values: list[float]) -> list[float]:
    if not p_values:
        return []
    order = sorted(range(len(p_values)), key=lambda index: p_values[index])
    adjusted = [1.0] * len(p_values)
    running_max = 0.0
    total = len(p_values)
    for rank, index in enumerate(order):
        candidate = min(1.0, (total - rank) * p_values[index])
        running_max = max(running_max, candidate)
        adjusted[index] = running_max
    return adjusted


def paired_wilcoxon(graph_values: list[float], ss_values: list[float]) -> dict:
    if len(graph_values) != len(ss_values):
        raise ValueError("Wilcoxon cần hai dãy ghép cặp có cùng số phần tử")
    differences = np.asarray(graph_values, dtype=float) - np.asarray(ss_values, dtype=float)
    nonzero = differences[differences != 0]
    if not len(differences):
        return {
            "n": 0,
            "statistic": None,
            "p_value": None,
            "rank_biserial": None,
        }
    if not len(nonzero):
        statistic, p_value, effect = 0.0, 1.0, 0.0
    else:
        result = wilcoxon(
            graph_values,
            ss_values,
            zero_method="wilcox",
            alternative="two-sided",
            method="auto",
        )
        ranks = rankdata(np.abs(nonzero), method="average")
        positive = float(ranks[nonzero > 0].sum())
        negative = float(ranks[nonzero < 0].sum())
        statistic = float(result.statistic)
        p_value = float(result.pvalue)
        effect = (positive - negative) / (positive + negative)
    return {
        "n": int(len(differences)),
        "statistic": statistic,
        "p_value": p_value,
        "rank_biserial": float(effect),
    }


def select_qualitative_examples(answers: dict[str, dict[str, dict]]) -> list[dict]:
    required = ("ss", "c0", "c2")
    if any(condition not in answers for condition in required):
        return []
    question_ids = sorted(set.intersection(*(set(answers[c]) for c in required)))
    candidates = []
    for question_id in question_ids:
        rows = {condition: answers[condition][question_id] for condition in required}
        question = str(rows["ss"].get("question", "")).strip()
        c0_count = rows["c0"].get("distinct_entities")
        ss_count = rows["ss"].get("distinct_entities")
        if not question or c0_count is None or ss_count is None:
            continue
        candidates.append({
            "question_id": question_id,
            "question": question,
            "question_words": count_words(question),
            "entity_difference": int(c0_count) - int(ss_count),
            "answers": rows,
        })
    if not candidates:
        return []
    remaining = list(candidates)
    selected = []
    largest = min(
        remaining,
        key=lambda item: (-abs(item["entity_difference"]), item["question_id"]),
    )
    selected.append(("Chênh lệch số thực thể lớn nhất theo trị tuyệt đối", largest))
    remaining.remove(largest)
    if remaining:
        smallest = min(
            remaining,
            key=lambda item: (abs(item["entity_difference"]), item["question_id"]),
        )
        selected.append(("Chênh lệch số thực thể nhỏ nhất theo trị tuyệt đối", smallest))
        remaining.remove(smallest)
    if remaining:
        median_words = float(np.median([item["question_words"] for item in candidates]))
        median = min(
            remaining,
            key=lambda item: (abs(item["question_words"] - median_words), item["question_id"]),
        )
        selected.append(("Số từ câu hỏi gần trung vị nhất", median))
    return [
        {"selection_rule": rule, **item}
        for rule, item in selected
    ]


def _read_graph_measurements(graph_stats: dict, graph_db: GraphDB) -> dict:
    counts = graph_db.run_readonly("MATCH (n) RETURN count(n) AS count")
    related = graph_db.run_readonly(
        "MATCH ()-[r:RELATED]->() RETURN count(r) AS count"
    )
    entities = graph_db.run_readonly(
        "MATCH (e:Entity) RETURN count(DISTINCT e) AS count"
    )
    communities = graph_db.run_readonly(
        "MATCH (c:Community) RETURN c.paper_level AS level, count(c) AS count ORDER BY level"
    )
    community_counts = {f"C{row['level']}": int(row["count"]) for row in communities}
    graph_levels = graph_stats.get("levels", {})
    levels = {}
    for level in ("C0", "C1", "C2", "C3"):
        if level in graph_levels:
            item = graph_levels[level]
            levels[level] = {
                "communities": community_counts.get(level, 0),
                "report_tokens": int(item["report_tokens"]),
            }
    node_count = int(counts[0]["count"])
    related_count = int(related[0]["count"])
    return {
        "nodes": node_count,
        "related_relationships": related_count,
        "entities": int(entities[0]["count"]),
        "related_per_node": related_count / node_count if node_count else None,
        "levels": levels,
    }


def _source_token_total(chunks_path: Path) -> tuple[int, int]:
    if not chunks_path.exists():
        raise FileNotFoundError(f"Không tìm thấy dữ liệu chunk: {chunks_path}")
    chunk_texts = []
    for line_number, line in enumerate(chunks_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        row = json.loads(line)
        text = row.get("text")
        if not isinstance(text, str):
            raise ValueError(f"{chunks_path}:{line_number}: trường text không hợp lệ")
        chunk_texts.append(text)
    with warnings.catch_warnings():
        warnings.simplefilter("once", RuntimeWarning)
        token_total = sum(count_tokens(text) for text in chunk_texts)
    return len(chunk_texts), token_total


def _summary(values: list[float | int | None]) -> dict:
    valid = [float(value) for value in values if value is not None and math.isfinite(float(value))]
    return {
        "n": len(valid),
        "mean": float(np.mean(valid)) if valid else None,
        "std": float(np.std(valid, ddof=1)) if len(valid) > 1 else None,
    }


def _build_table_b(metrics) -> dict:
    table = {}
    for condition, answers in metrics.items():
        table[condition] = {
            name: _summary([row.get(name) for row in answers.values()])
            for name in ("ctx_tokens", "llm_calls", "seconds", "word_count")
        }
    return table


def _build_table_c(metrics) -> tuple[dict, list[dict]]:
    table = {}
    tests = []
    for condition, answers in metrics.items():
        table[condition] = {
            name: _summary([row.get(name) for row in answers.values()])
            for name in METRICS
        }
    if "ss" not in metrics:
        return table, tests
    for condition in CONDITIONS:
        if condition == "ss" or condition not in metrics:
            continue
        for metric in METRICS:
            shared = sorted(set(metrics["ss"]) & set(metrics[condition]))
            pairs = [
                (metrics[condition][question_id][metric], metrics["ss"][question_id][metric])
                for question_id in shared
            ]
            pairs = [(graph, ss) for graph, ss in pairs if graph is not None and ss is not None]
            result = paired_wilcoxon(
                [float(pair[0]) for pair in pairs],
                [float(pair[1]) for pair in pairs],
            )
            tests.append({
                "condition": condition,
                "metric": metric,
                "effect_size_type": "rank-biserial",
                **result,
            })
    valid_tests = [test for test in tests if test["p_value"] is not None]
    adjusted = holm_adjust([test["p_value"] for test in valid_tests])
    for test, p_adjusted in zip(valid_tests, adjusted):
        test["p_holm"] = p_adjusted
    for test in tests:
        test.setdefault("p_holm", None)
    return table, tests


def _paper_table(reference: dict) -> dict:
    podcast = reference.get("table_2", {}).get("podcast", {})
    return {
        "verified": bool(reference.get("verified", False)),
        "levels": podcast,
    }


def _make_figures(table_b, table_c, figure_dir: Path) -> dict:
    figure_dir.mkdir(parents=True, exist_ok=True)
    outputs = {}
    for filename, table, metric, title, ylabel in (
        (
            "context_tokens.png", table_b, "ctx_tokens",
            "Trung bình token ngữ cảnh theo điều kiện", "Token ngữ cảnh",
        ),
        (
            "entity_mentions.png", table_c, "distinct_entities",
            "Trung bình thực thể được nhắc theo điều kiện", "Thực thể khác nhau",
        ),
    ):
        conditions = [
            condition for condition in CONDITIONS
            if condition in table and table[condition][metric]["mean"] is not None
        ]
        values = [table[condition][metric]["mean"] for condition in conditions]
        figure, axis = plt.subplots(figsize=(7, 4))
        axis.bar(conditions, values, color="#4472C4")
        axis.set_title(title)
        axis.set_xlabel("Điều kiện")
        axis.set_ylabel(ylabel)
        axis.grid(axis="y", alpha=0.25)
        figure.tight_layout()
        figure.savefig(figure_dir / filename, dpi=150)
        plt.close(figure)
        outputs[filename.removesuffix(".png")] = f"figures/{filename}"
    return outputs


def _format(value, digits=3):
    return "chưa có" if value is None else f"{value:.{digits}f}"


def _format_p(value):
    if value is None:
        return "chưa có"
    if value < 0.001:
        return "<0.001"
    return f"{value:.3f}"


def _answer_cell(value: str) -> str:
    escaped = escape(value, quote=False)
    for character, entity in (
        ("|", "&#124;"),
        ("*", "&#42;"),
        ("_", "&#95;"),
        ("`", "&#96;"),
        ("[", "&#91;"),
        ("]", "&#93;"),
    ):
        escaped = escaped.replace(character, entity)
    return escaped.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "<br>")


def render_compare_markdown(data: dict) -> str:
    lines = [
        "# Đánh giá bằng số đo và chỉ số thay thế",
        "",
        "Đánh giá này không dùng giám khảo và không đưa ra kết luận chất lượng như Thí nghiệm 2 của bài. "
        "Các chỉ số ở Bảng C là chỉ số thay thế, không đo chất lượng câu trả lời.",
        "",
        f"Câu trả lời bị loại do trường error khác rỗng: {data['excluded_error_counts']}. "
        f"Điều kiện thiếu tệp: {', '.join(data['missing_conditions']) or 'không có'}.",
        "",
        "compare_cheap không sinh câu trả lời. Độ đa dạng câu dùng embedding bge-m3. "
        "llm_calls và seconds là số liệu lưu cùng câu trả lời, không phải lệnh phát sinh trong lần đo này.",
        "",
        "Độ lệch chuẩn là độ lệch chuẩn mẫu, tính với ddof=1. Thực thể được khớp không phân biệt "
        "hoa thường và theo ranh giới từ; số thực thể trên 100 từ dùng số từ của chính câu trả lời. "
        "Câu được tách theo dấu chấm, chấm hỏi và chấm than; độ đa dạng là khoảng cách cosine "
        "trung bình của mọi cặp câu trong cùng câu trả lời.",
        "",
        "## Bảng A. Quy mô đồ thị và token báo cáo",
        "",
        f"Token nguồn được đếm bằng `data.src.tokens.count_tokens` trên từng chunk trong "
        f"`chunks_paper600.jsonl`; phương thức: {data['table_a']['token_count_method']}.",
        "",
        "| Số đo | Thực nghiệm | Bài báo podcast |",
        "|---|---:|---:|",
        f"| Số chunk nguồn | {data['table_a']['source_chunks']} | Không nêu ở dòng này |",
        f"| Tổng token chunk nguồn | {data['table_a']['source_tokens']} | "
        f"{data['table_a']['paper_source_tokens']} |",
        f"| Số nút Neo4j | {data['table_a']['graph']['nodes']} | Không có số liệu tương ứng |",
        f"| Quan hệ RELATED | {data['table_a']['graph']['related_relationships']} | Không có số liệu tương ứng |",
        f"| Thực thể Neo4j | {data['table_a']['graph']['entities']} | Không có số liệu tương ứng |",
        f"| RELATED trên mỗi nút | {_format(data['table_a']['graph']['related_per_node'])} | Không có số liệu tương ứng |",
    ]
    paper_ts = data["table_a"]["paper_reference"]["levels"].get("TS", {})
    lines.append(
        f"| Bài báo podcast TS: cộng đồng / token nguồn | Không có số liệu tương ứng | "
        f"{paper_ts.get('communities', 'không có')} / {paper_ts.get('tokens', 'không có')} |"
    )
    for level, record in data["table_a"]["graph"]["levels"].items():
        paper = data["table_a"]["paper_reference"]["levels"].get(level, {})
        ratio = record["ratio_to_source_tokens"]
        lines.append(
            f"| {level}: cộng đồng / token báo cáo / tỉ lệ token nguồn | "
            f"{record['communities']} / {record['report_tokens']} / {_format(ratio)} | "
            f"{paper.get('communities', 'không có')} / {paper.get('tokens', 'không có')} / "
            f"{_format(paper.get('ratio'))} |"
        )
    lines.extend([
        "",
        f"Cảnh báo: số liệu bài báo được giữ nguyên từ tham chiếu chưa xác minh, "
        f"`verified={str(data['table_a']['paper_reference']['verified']).lower()}`.",
        "",
        "## Bảng B. Chi phí và độ dài câu trả lời",
        "",
        "| Điều kiện | Số đo | n | Trung bình | Độ lệch chuẩn |",
        "|---|---|---:|---:|---:|",
    ])
    metric_labels = {
        "ctx_tokens": "Token ngữ cảnh",
        "llm_calls": "Số lệnh mô hình sinh",
        "seconds": "Thời gian (giây)",
        "word_count": "Số từ câu trả lời",
    }
    for condition, row in data["table_b"].items():
        for metric, label in metric_labels.items():
            summary = row[metric]
            lines.append(
                f"| {condition} | {label} | {summary['n']} | {_format(summary['mean'])} | "
                f"{_format(summary['std'])} |"
            )
    lines.extend([
        "",
        "## Bảng C. Chỉ số thay thế, không phải kết luận như Thí nghiệm 2",
        "",
        "| Điều kiện | Chỉ số | n | Trung bình | Độ lệch chuẩn |",
        "|---|---|---:|---:|---:|",
    ])
    c_labels = {
        "distinct_entities": "Thực thể khác nhau được nhắc",
        "entities_per_100_words": "Thực thể khác nhau trên 100 từ",
        "sentence_count": "Số câu",
        "sentence_diversity": "Khoảng cách cosine trung bình giữa câu",
    }
    for condition, row in data["table_c"].items():
        for metric, label in c_labels.items():
            summary = row[metric]
            lines.append(
                f"| {condition} | {label} | {summary['n']} | {_format(summary['mean'])} | "
                f"{_format(summary['std'])} |"
            )
    lines.extend([
        "",
        "Kiểm định Wilcoxon signed-rank hai phía so với ss, chỉ trên câu hỏi còn đủ ở cả hai điều kiện. "
        "Hiệu chỉnh Holm áp dụng chung cho toàn bộ phép so sánh. Cỡ hiệu ứng là rank-biserial; "
        "dấu dương biểu thị giá trị chỉ số cao hơn ở điều kiện đồ thị, không biểu thị chất lượng.",
        "",
        "| Điều kiện | Chỉ số | n cặp | W | p | p Holm | Rank-biserial |",
        "|---|---|---:|---:|---:|---:|---:|",
    ])
    for test in data["wilcoxon_tests"]:
        lines.append(
            f"| {test['condition']} | {c_labels[test['metric']]} | {test['n']} | "
            f"{_format(test['statistic'])} | {_format_p(test['p_value'])} | "
            f"{_format_p(test['p_holm'])} | {_format(test['rank_biserial'])} |"
        )
    lines.extend([
        "",
        "## Hình",
        "",
        f"![Token ngữ cảnh theo điều kiện]({data['figures']['context_tokens']})",
        "",
        f"![Thực thể được nhắc theo điều kiện]({data['figures']['entity_mentions']})",
        "",
        "Ví dụ định tính theo quy tắc cố định được lưu tại [qualitative_examples.md](qualitative_examples.md).",
        "",
        "Số đo mô tả dữ liệu đã chạy. Mọi giải thích nguyên nhân là suy luận, không phải kết quả đo.",
    ])
    return "\n".join(lines) + "\n"


def render_qualitative_markdown(examples: list[dict]) -> str:
    lines = [
        "# Ví dụ định tính",
        "",
        "Chọn trên các câu hỏi có câu trả lời hợp lệ đồng thời ở ss, c0 và c2. "
        "Quy tắc chọn: trị tuyệt đối chênh lệch số thực thể c0 với ss lớn nhất, "
        "trị tuyệt đối chênh lệch nhỏ nhất, rồi số từ câu hỏi gần trung vị nhất. "
        "Hòa được phân xử theo question_id. Đây không phải lựa chọn theo chất lượng.",
        "",
    ]
    for index, example in enumerate(examples, 1):
        lines.extend([
            f"## Ví dụ {index}: {example['selection_rule']}",
            "",
            f"Question ID: {example['question_id']}",
            "",
            f"Số từ câu hỏi: {example['question_words']}. "
            f"Chênh lệch số thực thể c0 trừ ss: {example['entity_difference']}.",
            "",
            f"Câu hỏi: {example['question']}",
            "",
            "| Điều kiện | Câu trả lời nguyên văn | ctx_tokens | llm_calls | seconds |",
            "|---|---|---:|---:|---:|",
        ])
        for condition in ("ss", "c0", "c2"):
            record = example["answers"][condition]
            lines.append(
                f"| {condition} | {_answer_cell(str(record.get('text', '')))} | "
                f"{record.get('ctx_tokens', '')} | "
                f"{record.get('llm_calls', '')} | {record.get('seconds', '')} |"
            )
        lines.extend(["", "Nhận xét của nhóm:", "", ""])
    if not examples:
        lines.extend(["Chưa có đủ câu hỏi hợp lệ đồng thời ở ss, c0 và c2.", "", "Nhận xét của nhóm:", ""])
    return "\n".join(lines) + "\n"


def run_comparison() -> dict:
    answer_dir = EVALUATE_DIR / "answers"
    answers, excluded, missing = load_answers(answer_dir)
    graph_stats_path = RESULTS_DIR / "graph_stats.json"
    reference_path = EVALUATE_DIR / "paper_reference.json"
    if not graph_stats_path.exists():
        raise FileNotFoundError(f"Không tìm thấy số liệu đồ thị: {graph_stats_path}")
    graph_stats = json.loads(graph_stats_path.read_text(encoding="utf-8"))
    reference = json.loads(reference_path.read_text(encoding="utf-8"))
    chunks_path = EVALUATE_DIR.parent / "data" / "processed" / "chunks_paper600.jsonl"
    source_chunks, source_tokens = _source_token_total(chunks_path)

    graph_db = GraphDB()
    try:
        graph = _read_graph_measurements(graph_stats, graph_db)
        entity_rows = graph_db.run_readonly(
            "MATCH (e:Entity) RETURN DISTINCT e.name AS name ORDER BY name"
        )
    finally:
        graph_db.close()
    entity_names = [str(row["name"]) for row in entity_rows if row.get("name")]

    client = ollama.Client(host=OLLAMA_HOST, timeout=300)

    def embed_sentences(sentences):
        vectors = []
        for start in range(0, len(sentences), 64):
            response = client.embed(
                model=EMBED_MODEL,
                input=sentences[start : start + 64],
            )
            vectors.extend(response.embeddings)
        return vectors

    records_for_diversity = [
        {**row, "question_id": f"{condition}:{question_id}"}
        for condition, condition_rows in answers.items()
        for question_id, row in condition_rows.items()
    ]
    all_sentences = []
    for row in records_for_diversity:
        sentences = split_sentences(str(row.get("text", "")))
        if len(sentences) >= 2:
            all_sentences.extend(sentences)
    if all_sentences:
        all_diversity = diversity_by_answer(records_for_diversity, embed_sentences)
    else:
        all_diversity = {}
    per_condition = {}
    for condition, condition_rows in answers.items():
        diversities = {
            question_id: all_diversity.get(f"{condition}:{question_id}")
            for question_id in condition_rows
        }
        analyzed = {}
        for question_id, record in condition_rows.items():
            text = str(record.get("text", ""))
            words = count_words(text)
            distinct = count_distinct_entity_mentions(text, entity_names)
            analyzed[question_id] = {
                "question_id": question_id,
                "question": str(record.get("question", "")),
                "text": text,
                "ctx_tokens": record.get("ctx_tokens"),
                "llm_calls": record.get("llm_calls"),
                "seconds": record.get("seconds"),
                "word_count": words,
                "distinct_entities": distinct,
                "entities_per_100_words": mentions_per_100_words(distinct, words),
                "sentence_count": len(split_sentences(text)),
                "sentence_diversity": diversities[question_id],
            }
        per_condition[condition] = analyzed

    table_b = _build_table_b(per_condition)
    table_c, tests = _build_table_c(per_condition)
    token_method = (
        "tiktoken cl100k_base"
        if token_utils._ENCODER is not None
        else "ước lượng ceil(số ký tự / 4), do thiếu tiktoken"
    )
    table_a = {
        "source_chunks": source_chunks,
        "source_tokens": source_tokens,
        "token_count_method": f"data.src.tokens.count_tokens, {token_method}",
        "paper_source_tokens": reference.get("table_2", {}).get("podcast", {}).get("TS", {}).get("tokens"),
        "graph": graph,
        "paper_reference": _paper_table(reference),
    }
    for level in table_a["graph"]["levels"].values():
        level["ratio_to_source_tokens"] = (
            level["report_tokens"] / source_tokens if source_tokens else None
        )
    example_candidates = {}
    for condition in ("ss", "c0", "c2"):
        if condition in per_condition:
            example_candidates[condition] = {
                question_id: {
                    **metric,
                    **answers[condition][question_id],
                }
                for question_id, metric in per_condition[condition].items()
            }
    examples = select_qualitative_examples(example_candidates)
    figure_paths = _make_figures(table_b, table_c, RESULTS_DIR / "figures")
    question_path = EVALUATE_DIR / "questions" / "sensemaking_30.jsonl"
    question_rows = [
        json.loads(line)
        for line in question_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ] if question_path.exists() else []
    result = {
        "conditions": list(per_condition),
        "missing_conditions": missing,
        "excluded_error_counts": excluded,
        "answer_counts": {condition: len(rows) for condition, rows in per_condition.items()},
        "question_count": len(question_rows) if question_rows else (
            len(set().union(*(set(rows) for rows in per_condition.values()))) if per_condition else 0
        ),
        "questions_reviewed": (
            all(row.get("reviewed") is True for row in question_rows)
            if question_rows else None
        ),
        "table_a": table_a,
        "table_b": table_b,
        "table_c": table_c,
        "wilcoxon_tests": tests,
        "figures": figure_paths,
        "qualitative_example_ids": [item["question_id"] for item in examples],
        "embedding_model": EMBED_MODEL,
        "generation_calls": 0,
        "multiple_comparison_method": "Holm trên toàn bộ phép Wilcoxon có p-value",
        "quality_claim": False,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "compare_cheap.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )
    (RESULTS_DIR / "compare_cheap.md").write_text(
        render_compare_markdown(result), encoding="utf-8"
    )
    (RESULTS_DIR / "qualitative_examples.md").write_text(
        render_qualitative_markdown(examples), encoding="utf-8"
    )
    print(json.dumps({
        "conditions": result["conditions"],
        "missing_conditions": missing,
        "excluded_error_counts": excluded,
        "question_count": result["question_count"],
        "source_tokens": source_tokens,
        "wilcoxon_tests": len(tests),
    }, ensure_ascii=False, indent=2))
    return result


def main() -> None:
    run_comparison()


if __name__ == "__main__":
    main()
