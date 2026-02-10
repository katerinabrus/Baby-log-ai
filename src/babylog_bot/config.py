from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(slots=True)
class RuntimeConfig:
    telegram_bot_token: str
    telegram_group_id: int
    google_sheet_id: str
    google_service_account_file: str
    default_timezone: str = "Asia/Bangkok"

    @classmethod
    def from_env(cls) -> "RuntimeConfig":
        return cls(
            telegram_bot_token=os.environ["TELEGRAM_BOT_TOKEN"],
            telegram_group_id=int(os.environ["TELEGRAM_GROUP_ID"]),
            google_sheet_id=os.environ["GOOGLE_SHEET_ID"],
            google_service_account_file=os.environ["GOOGLE_SERVICE_ACCOUNT_FILE"],
            default_timezone=os.getenv("DEFAULT_TIMEZONE", "Asia/Bangkok"),
        )
