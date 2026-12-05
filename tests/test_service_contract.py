from backend.fake_service import FakeService
from backend.service import CONDITIONS


def test_fake_service_obeys_contract():
    service = FakeService()
    assert CONDITIONS == ("normal", "ss", "c0", "c1", "c2", "c3", "ts")
    assert service.available_conditions() == ["normal", "ss"]
    answer = service.answer("ss", "What did the speakers discuss?")
    assert answer.condition == "ss"
    assert answer.context
