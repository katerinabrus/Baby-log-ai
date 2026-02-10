from __future__ import annotations

from datetime import datetime


def due_milestone_numbers(dob: datetime, now: datetime) -> list[int]:
    age_days = max(0, (now - dob).days)
    due: list[int] = []
    for week_day in (7, 14, 21, 28):
        if age_days >= week_day:
            due.append(week_day // 7)
    months = age_days // 30
    if months >= 1:
        for m in range(1, months + 1):
            due.append(m)
    return sorted(set(due))


def milestone_text(month_number: int) -> str:
    if month_number <= 1:
        return "Week milestones to notice: improving alertness, feeding rhythm, longer wake windows."
    return (
        f"Month {month_number} milestones to notice: social smile, head control, improved alertness."
    )
