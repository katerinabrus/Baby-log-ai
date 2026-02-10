from babylog_bot.parser import parse_message


def test_weight_prefix_parses() -> None:
    result = parse_message("w: 4300 g", None)
    assert result.parse_status == "success"
    assert result.event_type == "weight"
    assert result.numeric_value == 4.3
    assert result.unit == "kg"


def test_medical_prefix_parses() -> None:
    result = parse_message("doctor: follow-up scheduled", None)
    assert result.parse_status == "success"
    assert result.event_type == "medical"


def test_non_matching_ignored() -> None:
    result = parse_message("just a random update", None)
    assert result.parse_status == "ignored"
