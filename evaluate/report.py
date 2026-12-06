import json

from config import EVALUATE_DIR, GEN_MODEL
from evaluate.compare_cheap import render_compare_markdown


def _jsonl_count(path):
    if not path.exists():
        return None
    return sum(bool(line.strip()) for line in path.read_text(encoding="utf-8").splitlines())


def build_report() -> str:
    results_dir = EVALUATE_DIR / "results"
    comparison_path = results_dir / "compare_cheap.json"
    if not comparison_path.exists():
        return (
            "# Báo cáo đánh giá GraphRAG\n\n"
            "Chưa chạy `python -m evaluate.compare_cheap`, nên chưa có số liệu thực nghiệm "
            "để trình bày.\n\n"
            "Nhóm không thực hiện đánh giá chất lượng bằng giám khảo vì thiếu thời gian "
            "và tài nguyên. Đánh giá chỉ gồm số đo khách quan, chỉ số thay thế và ví dụ "
            "định tính.\n\n"
            "## Hạn chế\n\n"
            "Chỉ số thay thế không đo chất lượng câu trả lời. Câu hỏi sinh tự động chưa "
            "được người duyệt. Số liệu bài báo chưa được xác minh với PDF. Hình 2 cần "
            "đối chiếu PDF nếu nhóm muốn bổ sung."
        )

    data = json.loads(comparison_path.read_text(encoding="utf-8"))
    questions_path = EVALUATE_DIR / "questions" / "sensemaking_30.jsonl"
    question_rows = []
    if questions_path.exists():
        question_rows = [
            json.loads(line)
            for line in questions_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    docs_count = _jsonl_count(EVALUATE_DIR.parent / "data" / "processed" / "documents.jsonl")
    paper_reference = data["table_a"]["paper_reference"]
    reference_status = f"verified={str(paper_reference['verified']).lower()}"
    setup = [
        "## Khác biệt thiết lập so với bài báo",
        "",
        "| Hạng mục | Thực nghiệm này | Bài báo hoặc ghi chú |",
        "|---|---|---|",
        f"| Quy mô dữ liệu | {docs_count if docs_count is not None else 'chưa có'} tài liệu, "
        f"{data['table_a']['source_chunks']} chunk | Bài báo dùng bộ Podcast và News; "
        f"số liệu bảng tham chiếu chưa xác minh ({reference_status}) |",
        f"| Mô hình sinh | Câu trả lời đã lưu; cấu hình hiện tại là {GEN_MODEL}, "
        "metadata mô hình từng câu chưa có | GPT-4 theo ghi chú dự án, chưa xác minh PDF |",
        "| Ngôn ngữ | Tiếng Anh | Bản chép lời và câu hỏi tiếng Anh |",
        f"| Số câu hỏi | {data['question_count']} câu trong bộ câu hỏi hiện có | "
        "125 câu mỗi tập theo ghi chú dự án, chưa xác minh PDF |",
        f"| Người tạo câu hỏi | Công cụ sinh tự động của dự án, "
        f"{'đã được người duyệt' if data.get('questions_reviewed') else 'chưa được người duyệt'} "
        f"({len(question_rows)} câu trong tệp câu hỏi) | Không khẳng định đây là câu do Copilot sinh |",
        "",
        "Quy mô, mô hình và số câu trong cột bài báo được ghi để nêu khác biệt, không phải "
        "đối chiếu đã xác minh. Cấu hình mô hình không xác nhận nguồn gốc của từng câu trả lời.",
        "",
    ]
    comparison = render_compare_markdown(data).split("\n", 1)[1]
    limitations = [
        "",
        "## Hạn chế",
        "",
        "Nhóm không thực hiện đánh giá chất lượng bằng giám khảo vì thiếu thời gian và tài nguyên. "
        "Các chỉ số thay thế không đo chất lượng câu trả lời. Bộ câu hỏi được sinh tự động và "
        "chưa được người duyệt. Số liệu bài báo chưa được xác minh với PDF.",
        "",
        "Hình 2 của bài báo chưa có số liệu trong nguồn hiện có. Nhóm cần tự đối chiếu PDF nếu "
        "muốn điền thêm. Số liệu ở đây là số đo; mọi giải thích nguyên nhân là suy luận của nhóm.",
    ]
    return "\n".join([
        "# Báo cáo đánh giá GraphRAG",
        "",
        *setup,
        comparison,
        *limitations,
    ])


def main() -> None:
    path = EVALUATE_DIR / "results" / "report.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build_report() + "\n", encoding="utf-8")
    print(f"Đã ghi {path}")


if __name__ == "__main__":
    main()
