import argparse
import json
import statistics
import warnings

from config import MAX_CHUNKS, PROCESSED_DIR
from data.src.chunking import chunk_document


def read_documents() -> list[dict]:
    path = PROCESSED_DIR / "documents.jsonl"
    if not path.exists():
        raise FileNotFoundError(f"Chưa có {path}; hãy chạy load_data và preprocess trước")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def write_chunks(documents: list[dict], size: int, overlap: int, output_name: str) -> tuple[list[dict], dict]:
    chunks = [
        chunk.to_dict()
        for doc in documents
        for chunk in chunk_document(doc, size, overlap)
    ]
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    output = PROCESSED_DIR / output_name
    with output.open("w", encoding="utf-8") as file:
        for chunk in chunks:
            file.write(json.dumps(chunk, ensure_ascii=False) + "\n")
    stats = {
        "file": output_name,
        "n_chunks": len(chunks),
        "avg_tokens": statistics.mean(c["n_tokens"] for c in chunks) if chunks else 0,
        "max_tokens": max((c["n_tokens"] for c in chunks), default=0),
        "n_tokens_source": sum(doc.get("n_tokens", 0) for doc in documents),
    }
    return chunks, stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Tạo chunk paper600 và chunk đã chọn")
    parser.add_argument("--tokens", type=int, default=600)
    parser.add_argument("--overlap", type=int, default=None)
    parser.add_argument("--size", type=int, default=None)
    parser.add_argument("--episodes", type=int, default=5)
    args = parser.parse_args()
    documents = read_documents()
    paper_overlap = 100 if args.overlap is None else args.overlap
    paper_chunks, paper_stats = write_chunks(
        documents, args.tokens, paper_overlap, "chunks_paper600.jsonl"
    )
    if args.size is None:
        selection_path = PROCESSED_DIR.parent / "chunk_eval" / "selection.json"
        size = 600
        if selection_path.exists():
            size = int(json.loads(selection_path.read_text(encoding="utf-8"))["selected_size"])
    else:
        size = args.size
    overlap = (
        args.overlap
        if args.size is not None and args.overlap is not None
        else max(0, round(size * 0.15))
    )
    _, selected_stats = write_chunks(documents, size, overlap, "chunks.jsonl")
    if len(paper_chunks) > MAX_CHUNKS:
        warnings.warn(
            f"{len(paper_chunks)} chunk paper600 vượt MAX_CHUNKS={MAX_CHUNKS}. "
            f"Giảm --episodes (hiện {args.episodes}) rồi dựng lại.",
            RuntimeWarning,
        )
    print(json.dumps({"paper600": paper_stats, "selected": selected_stats}, ensure_ascii=False))


if __name__ == "__main__":
    main()
