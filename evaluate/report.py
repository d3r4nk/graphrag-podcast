import json
from pathlib import Path

from config import EVALUATE_DIR


def build_report() -> str:
    result_dir = EVALUATE_DIR / "results"
    graph = json.loads((result_dir / "graph_stats.json").read_text(encoding="utf-8"))
    aggregate_path = result_dir / "aggregate.json"
    aggregate = (
        json.loads(aggregate_path.read_text(encoding="utf-8"))
        if aggregate_path.exists()
        else None
    )
    reference = json.loads((EVALUATE_DIR / "paper_reference.json").read_text(encoding="utf-8"))
    aggregate_data = aggregate or {}
    indexing_wall_seconds = graph.get(
        "total_indexing_wall_seconds", graph.get("elapsed_seconds", "chưa có")
    )
    final_attempt_seconds = graph.get(
        "final_cached_attempt_seconds", graph.get("elapsed_seconds", "chưa có")
    )
    lines = [
        "# Báo cáo đánh giá GraphRAG",
        "",
        "## Thiết lập và khác biệt",
        "",
        "| Hạng mục | Thực nghiệm | Bài báo |",
        "|---|---|---|",
        "| Dữ liệu | Podcast BenchmarkQED, tiếng Anh | Podcast và news |",
        "| Mô hình sinh | qwen2.5:3b cục bộ | GPT-4 trong nghiên cứu gốc |",
        (
            "| Giám khảo | Copilot agent cùng phiên với người dựng hệ thống | GPT-4 |"
            if aggregate is not None
            else "| Giám khảo | Chưa chấm vì không có bộ câu hỏi/pending | GPT-4 |"
        ),
        (
            "| Số câu hỏi | 30, tự lọc, chưa được người duyệt | 125 mỗi tập |"
            if aggregate is not None
            else "| Số câu hỏi | Chưa tạo được bộ câu hỏi hợp lệ | 125 mỗi tập |"
        ),
        "| Findings | Từ 1 đến 5 theo cộng đồng | Thiết lập bài báo |",
        "",
        "## Bảng đồ thị tương đương Bảng 2",
        "",
        "| Cấp | Cộng đồng | Token báo cáo | Tỉ lệ so với TS |",
        "|---|---:|---:|---:|",
    ]
    for level in sorted(graph.get("levels", {}), key=lambda value: int(value[1:])):
        item = graph["levels"][level]
        lines.append(
            f"| {level} | {item['communities']} | {item['report_tokens']} | "
            f"{item['ratio_to_source_tokens']} |"
        )
    lines.extend([
        "",
        "## Tỉ lệ thắng theo cặp và tiêu chí",
        "",
        "| So sánh | Tiêu chí | Trái thắng | Phải thắng | Hoà | Tỉ lệ thắng trái | p Holm |",
        "|---|---|---:|---:|---:|---:|---:|",
    ])
    for comparison, record in aggregate_data.get("comparisons", {}).items():
        for criterion, metric in record["criteria"].items():
            lines.append(
                f"| {comparison} | {criterion} | {metric['left_wins']} | "
                f"{metric['right_wins']} | {metric['ties']} | "
                f"{metric['left_win_rate']} | {metric['p_holm']} |"
            )
    lines.extend([
        "",
        "## Đồ thị và chi phí chạy",
        "",
        f"Nút Neo4j: {graph.get('neo4j_nodes', 'chưa có')}, cạnh: "
        f"{graph.get('neo4j_relationships', 'chưa có')}, thực thể cô lập: "
        f"{graph.get('isolated_entity_count', 'chưa có')}, thành phần liên thông: "
        f"{graph.get('connected_component_count', 'chưa có')}.",
        f"Thực thể trước gộp: {graph.get('entities_before_merge', 'chưa có')}, "
        f"sau gộp: {graph.get('entity_count', 'chưa có')}, quan hệ hợp lệ: "
        f"{graph.get('valid_relationships', 'chưa có')}.",
        f"LLM calls: {graph.get('llm_calls', 'chưa có')}, low_quality trích xuất: "
        f"{graph.get('low_quality_extractions', 'chưa có')}, low_quality báo cáo: "
        f"{graph.get('low_quality_reports', 'chưa có')}, thời gian toàn pha lập chỉ mục: "
        f"{indexing_wall_seconds} giây (lượt ghi thống kê cuối: {final_attempt_seconds} giây).",
        "",
        "## Đối chiếu tỉ lệ thắng với khoảng bài báo",
        "",
        "| Cấp | Tiêu chí | Tỉ lệ nhóm thắng SS | Khoảng Podcast | Verified |",
        "|---|---|---:|---:|---|",
    ])
    for level in sorted(
        (name for name in graph.get("levels", {}) if name.startswith("C")),
        key=lambda value: int(value[1:]),
    ):
        comparison = aggregate_data.get("comparisons", {}).get(f"ss_vs_{level.lower()}")
        if comparison is None:
            comparison = aggregate_data.get("comparisons", {}).get(f"{level.lower()}_vs_ss")
        for criterion in ("comprehensiveness", "diversity"):
            metric = comparison.get("criteria", {}).get(criterion) if comparison else None
            group_rate = (
                metric["right_win_rate"]
                if comparison and comparison["left"] == "ss"
                else metric["left_win_rate"] if metric else None
            )
            paper_range = reference.get("win_rate_ranges", {}).get("podcast", {}).get(criterion)
            rate_text = str(group_rate) if group_rate is not None else "chưa có"
            range_text = (
                f"{paper_range[0]:.0%} đến {paper_range[1]:.0%}" if paper_range else "không có"
            )
            lines.append(
                f"| {level} | {criterion} | {rate_text} | {range_text} | "
                f"{str(reference.get('verified', False)).lower()} |"
            )
    lines.extend([
        "",
        "## Đối chiếu và cảnh báo",
        "",
        f"Số liệu tham chiếu bài báo verified={str(reference.get('verified', False)).lower()}. "
        "Các giá trị sao chép từ bản tóm tắt chưa được kiểm tra với PDF, không dùng làm kết luận.",
        "",
        (
            f"Số cặp hoán đổi: {aggregate['swapped_pair_count']}. "
            f"Độ nhất quán theo tiêu chí: {aggregate['swap_consistency']}."
            if aggregate is not None
            else "Chưa chấm cặp: không có aggregate.json; tỉ lệ thắng và độ nhất quán cặp hoán đổi chưa có."
        ),
        "",
        "Giám khảo và người dựng hệ thống là cùng một phiên agent. Việc làm mù chỉ dựa trên "
        "quy ước sử dụng công cụ; không phải bảo đảm kỹ thuật độc lập.",
        "",
        (
            "Mẫu 15 cặp hiệu chuẩn dành cho người dùng được tạo riêng. Chưa có điểm người chấm "
            "nên Cohen's kappa chưa được tính."
            if aggregate is not None
            else "Mẫu 15 cặp hiệu chuẩn chưa được tạo vì không có pending.jsonl. "
            "Cohen's kappa chưa được tính."
        ),
        "",
        "Hình 2 của bài báo chưa có số liệu trong nguồn hiện có. Để trống để người dùng đối chiếu PDF.",
        "",
        "Diễn giải chỉ mô tả số liệu đã đo. Mọi giải thích nguyên nhân là suy luận, không phải kết quả đo.",
    ])
    return "\n".join(lines) + "\n"


def main() -> None:
    result = build_report()
    path = EVALUATE_DIR / "results" / "report.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(result, encoding="utf-8")
    print(f"Đã ghi {path}")


if __name__ == "__main__":
    main()
