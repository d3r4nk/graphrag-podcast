import math
import warnings

CHARS_PER_TOKEN = 4.0
try:
    import tiktoken

    _ENCODER = tiktoken.get_encoding("cl100k_base")
except ImportError:
    _ENCODER = None


def count_tokens(text: str) -> int:
    if _ENCODER is not None:
        return len(_ENCODER.encode(text))
    warnings.warn(
        f"Ước lượng token bằng {CHARS_PER_TOKEN:g} ký tự mỗi token.",
        RuntimeWarning,
        stacklevel=2,
    )
    return math.ceil(len(text) / CHARS_PER_TOKEN)


def split_by_tokens(text: str, size_tokens: int) -> list[str]:
    if size_tokens <= 0:
        raise ValueError("size_tokens phải lớn hơn 0")
    if _ENCODER is not None:
        encoded = _ENCODER.encode(text)
        return [
            _ENCODER.decode(encoded[i : i + size_tokens])
            for i in range(0, len(encoded), size_tokens)
        ]
    max_chars = max(1, int(size_tokens * CHARS_PER_TOKEN))
    return [text[i : i + max_chars] for i in range(0, len(text), max_chars)]
