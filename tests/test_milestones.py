from datetime import datetime
from zoneinfo import ZoneInfo

from babylog_bot.milestones import due_milestone_numbers


def test_due_milestones_first_month_and_monthly() -> None:
    dob = datetime(2025, 1, 1, tzinfo=ZoneInfo("Asia/Bangkok"))
    now = datetime(2025, 3, 5, tzinfo=ZoneInfo("Asia/Bangkok"))
    due = due_milestone_numbers(dob, now)
    assert 1 in due
    assert 2 in due
    assert 3 in due
