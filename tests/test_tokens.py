import pytest

from data.src.tokens import CHARS_PER_TOKEN, count_tokens, split_by_tokens


def test_fallback_token_count_and_split_are_consistent():
    text = "abcdefgh"
    parts = split_by_tokens(text, 1)
    assert parts == ["abcd", "efgh"]
    assert count_tokens(text) == 2
    with pytest.raises(ValueError):
        split_by_tokens(text, 0)
    assert CHARS_PER_TOKEN == 4.0
