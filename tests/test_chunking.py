from data.src.chunking import chunk_document


def test_chunk_spans_cover_source_and_keep_overlap():
    text = ("A sentence about people and systems. " * 120).strip()
    chunks = chunk_document({"doc_id": "ep_001", "text": text}, 80, 20)
    assert len(chunks) > 1
    assert chunks[0].char_start == 0
    assert chunks[-1].char_end == len(text)
    assert all(chunk.text and chunk.n_tokens <= 88 for chunk in chunks)
    for previous, current in zip(chunks, chunks[1:]):
        assert current.char_start < previous.char_end
        assert 70 <= previous.char_end - current.char_start <= 90
        assert text[previous.char_start:previous.char_end] == previous.text
        assert text[current.char_start:current.char_end] == current.text
        assert current.index == previous.index + 1


def test_chunking_rejects_invalid_overlap():
    import pytest

    with pytest.raises(ValueError):
        chunk_document({"doc_id": "ep", "text": "hello"}, 10, 10)
