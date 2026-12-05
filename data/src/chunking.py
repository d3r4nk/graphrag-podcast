from dataclasses import asdict, dataclass

from data.src.tokens import CHARS_PER_TOKEN, count_tokens


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    doc_id: str
    index: int
    text: str
    char_start: int
    char_end: int
    n_tokens: int

    def to_dict(self) -> dict:
        return asdict(self)


def _boundary(text: str, start: int, target: int, minimum: int, maximum: int) -> int:
    candidates = []
    for marker in (". ", "? ", "! ", "\n"):
        pos = text.rfind(marker, minimum, maximum)
        if pos >= minimum:
            candidates.append(pos + len(marker))
    if candidates:
        return min(candidates, key=lambda pos: abs(pos - target))
    space = text.rfind(" ", minimum, maximum)
    return space + 1 if space >= minimum else target


def chunk_document(doc: dict, size_tokens: int, overlap_tokens: int) -> list[Chunk]:
    if size_tokens <= 0 or overlap_tokens < 0 or overlap_tokens >= size_tokens:
        raise ValueError("Kích thước chunk và overlap không hợp lệ")
    text = doc["text"]
    doc_id = doc["doc_id"]
    target_chars = max(1, int(size_tokens * CHARS_PER_TOKEN))
    overlap_chars = int(overlap_tokens * CHARS_PER_TOKEN)
    chunks = []
    start = 0
    while start < len(text):
        target = min(start + target_chars, len(text))
        if target == len(text):
            end = len(text)
        else:
            end = _boundary(
                text, start, target,
                start + max(1, int(target_chars * 0.9)),
                min(len(text), start + int(target_chars * 1.1)),
            )
            end = max(start + 1, min(end, len(text)))
        chunk_text = text[start:end]
        chunks.append(Chunk(
            chunk_id=f"{doc_id}_{len(chunks):04d}",
            doc_id=doc_id,
            index=len(chunks),
            text=chunk_text,
            char_start=start,
            char_end=end,
            n_tokens=count_tokens(chunk_text),
        ))
        if end == len(text):
            break
        next_start = max(start + 1, end - overlap_chars)
        start = next_start
    return chunks
