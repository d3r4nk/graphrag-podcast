from backend.service import Answer, ContextItem


class FakeService:
    def available_conditions(self) -> list[str]:
        return ["normal", "ss"]

    def answer(self, condition: str, question: str) -> Answer:
        if condition not in self.available_conditions():
            return Answer(condition, question, "", error="Điều kiện chưa khả dụng")
        context = []
        if condition == "ss":
            context = [ContextItem("chunk", "ep_001_0000", "Episode 1", "Sample context.", 0.9)]
        return Answer(
            condition=condition,
            question=question,
            text=f"Example response for: {question}",
            ctx_tokens=4 if context else 0,
            llm_calls=1,
            seconds=0.01,
            context=context,
        )

    def status(self) -> dict:
        return {"service": "fake", "available": True}
