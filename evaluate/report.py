from config import EVALUATE_DIR


def build_report() -> str:
    comparison = EVALUATE_DIR / "results" / "compare_cheap.md"
    if not comparison.exists():
        return (
            "# Báo cáo đánh giá GraphRAG\n\n"
            "Nhóm không thực hiện đánh giá chất lượng bằng giám khảo vì thiếu thời gian "
            "và tài nguyên. Đánh giá chỉ gồm số đo khách quan, chỉ số thay thế và ví dụ "
            "định tính.\n\n"
            "Chưa chạy `python -m evaluate.compare_cheap`, chưa có kết quả để trình bày.\n"
        )
    return comparison.read_text(encoding="utf-8")


def main() -> None:
    path = EVALUATE_DIR / "results" / "report.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(build_report(), encoding="utf-8")
    print(f"Đã ghi {path}")


if __name__ == "__main__":
    main()
