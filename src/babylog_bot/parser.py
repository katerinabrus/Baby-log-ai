from __future__ import annotations

import re
from dataclasses import dataclass

WEIGHT_PATTERN = re.compile(r"(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>kg|g)\b", re.IGNORECASE)


@dataclass(slots=True)
class ParseResult:
    parse_status: str
    event_type: str | None = None
    detected_prefix: str | None = None
    numeric_value: float | None = None
    unit: str | None = None
    derived_fields: dict | None = None


def parse_message(text: str | None, caption: str | None) -> ParseResult:
    body = (text or caption or "").strip()
    if not body:
        return ParseResult(parse_status="ignored")

    lowered = body.lower()

    if lowered.startswith("w:"):
        payload = body[2:].strip()
        return _parse_weight_payload(payload, "w:")

    for prefix in ("v:", "doctor:", "hospital:"):
        if lowered.startswith(prefix):
            return ParseResult(
                parse_status="success",
                event_type="medical",
                detected_prefix=prefix,
                derived_fields={"text": body[len(prefix) :].strip()},
            )

    m = WEIGHT_PATTERN.search(body)
    if m:
        value = float(m.group("value"))
        unit = m.group("unit").lower()
        if unit == "g":
            value = value / 1000.0
            unit = "kg"
        return ParseResult(
            parse_status="success",
            event_type="weight",
            numeric_value=round(value, 3),
            unit=unit,
        )

    return ParseResult(parse_status="ignored")


def _parse_weight_payload(payload: str, prefix: str) -> ParseResult:
    m = WEIGHT_PATTERN.search(payload)
    if not m:
        return ParseResult(parse_status="failed", detected_prefix=prefix)
    value = float(m.group("value"))
    unit = m.group("unit").lower()
    if unit == "g":
        value = value / 1000.0
        unit = "kg"
    return ParseResult(
        parse_status="success",
        event_type="weight",
        detected_prefix=prefix,
        numeric_value=round(value, 3),
        unit=unit,
    )
