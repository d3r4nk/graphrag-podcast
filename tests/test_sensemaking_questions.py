from evaluate.generate_questions import valid_question


def test_sensemaking_filter_requires_cross_collection_context():
    valid = (
        "How do recurring ideas across different guests connect their perspectives "
        "on technology and society?"
    )
    assert valid_question(valid, [])
    assert not valid_question(
        "What happened in this episode and how did the guest respond to it?",
        [],
    )
    assert not valid_question(valid, [valid])
    too_long = (
        "How do recurring ideas across different guests connect their perspectives "
        "on technology and society? "
    ) * 5
    assert not valid_question(too_long, [])
