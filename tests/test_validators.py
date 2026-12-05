from backend.indexing.validators import validate_extraction, validate_report


def test_extraction_validator_keeps_valid_items_and_flags_missing_fields():
    raw = (
        '{"entities":[{"name":"Ada Lovelace","type":"person","description":"mathematician"},'
        '{"name":"","type":"person"}],"relationships":[{"source":"Ada Lovelace",'
        '"target":"Engine","description":"designed","strength":7},{"source":"x"}]}'
    )
    parsed, valid = validate_extraction(raw)
    assert not valid
    assert len(parsed["entities"]) == 1
    assert len(parsed["relationships"]) == 1


def test_report_validator_accepts_one_to_five_findings():
    parsed, valid = validate_report(
        '{"title":"Systems","summary":"A summary","rating":8,'
        '"findings":[{"summary":"Finding","explanation":"Evidence"}]}'
    )
    assert valid
    assert parsed["rating"] == 8
    assert len(parsed["findings"]) == 1


def test_report_validator_flags_invalid_json_without_dropping_partial_report():
    parsed, valid = validate_report(
        'prefix {"title":"Systems","summary":"Summary","rating":5,'
        '"findings":[{"summary":"One","explanation":"Evidence"}]} suffix'
    )
    assert not valid
    assert parsed["title"] == "Systems"
