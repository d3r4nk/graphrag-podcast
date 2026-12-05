from dataclasses import dataclass
from typing import Protocol

from config import USE_FAKE_SERVICE

CONDITIONS = ("normal", "ss", "c0", "c1", "c2", "c3", "ts")


@dataclass(frozen=True)
class ContextItem:
    kind: str
    ref_id: str
    title: str
    text: str
    score: float


@dataclass
class Answer:
    condition: str
    question: str
    text: str
    ctx_tokens: int = 0
    llm_calls: int = 0
    seconds: float = 0.0
    context: list[ContextItem] | None = None
    error: str | None = None


class Service(Protocol):
    def available_conditions(self) -> list[str]: ...

    def answer(self, condition: str, question: str) -> Answer: ...

    def status(self) -> dict: ...


def get_service() -> Service:
    if USE_FAKE_SERVICE:
        from backend.fake_service import FakeService

        return FakeService()
    try:
        from backend.service_impl import GraphRAGService
    except ImportError as exc:
        raise NotImplementedError("Dịch vụ thật được triển khai trong Prompt 2") from exc
    return GraphRAGService()
