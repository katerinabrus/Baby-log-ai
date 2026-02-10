from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(slots=True)
class GroupConfig:
    group_id: int
    baby_name: str
    date_of_birth: datetime
    sex: str
    timezone: str = "Asia/Bangkok"
    units: str = "kg, cm"
    gestational_age_at_birth: str = ""
    birth_weight_kg: float | None = None
    birth_length_cm: float | None = None
    birth_head_circumference_cm: float | None = None
    place_of_birth: str = ""
    delivery_type: str = "other"
    sheet_url: str = ""


@dataclass(slots=True)
class ParsedEvent:
    timestamp: datetime
    event_type: str
    numeric_value: float | None
    unit: str | None
    baby_age_days: int | None
    derived_fields: dict[str, Any]
    source_message_id: int
