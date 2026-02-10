from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

from .models import GroupConfig, ParsedEvent

LOGGER = logging.getLogger(__name__)
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

TAB_HEADERS: dict[str, list[str]] = {
    "config": [
        "group_id",
        "baby_name",
        "date_of_birth",
        "sex",
        "timezone",
        "units",
        "gestational_age_at_birth",
        "birth_weight_kg",
        "birth_length_cm",
        "birth_head_circumference_cm",
        "place_of_birth",
        "delivery_type",
        "sheet_url",
    ],
    "raw_log": [
        "timestamp",
        "sender_name",
        "telegram_user_id",
        "message_id",
        "message_type",
        "raw_text",
        "caption_text",
        "detected_prefix",
        "parse_status",
    ],
    "events_structured": [
        "timestamp",
        "event_type",
        "numeric_value",
        "unit",
        "baby_age_days",
        "derived_fields",
        "source_message_id",
    ],
    "milestones": [
        "month_number",
        "message_sent_at",
        "marked_status",
        "marked_at",
    ],
}


class GoogleSheetsStore:
    def __init__(self, sheet_id: str, service_account_file: str) -> None:
        creds = Credentials.from_service_account_file(service_account_file, scopes=SCOPES)
        self._service = build("sheets", "v4", credentials=creds, cache_discovery=False)
        self._sheet_id = sheet_id

    def ensure_schema(self) -> None:
        try:
            meta = self._service.spreadsheets().get(spreadsheetId=self._sheet_id).execute()
            existing = {s["properties"]["title"]: s["properties"]["sheetId"] for s in meta.get("sheets", [])}
            requests: list[dict[str, Any]] = []
            for tab in TAB_HEADERS:
                if tab not in existing:
                    requests.append({"addSheet": {"properties": {"title": tab}}})
            if requests:
                self._service.spreadsheets().batchUpdate(
                    spreadsheetId=self._sheet_id, body={"requests": requests}
                ).execute()
            for tab, headers in TAB_HEADERS.items():
                self._service.spreadsheets().values().update(
                    spreadsheetId=self._sheet_id,
                    range=f"{tab}!A1",
                    valueInputOption="RAW",
                    body={"values": [headers]},
                ).execute()
        except Exception:
            LOGGER.exception("Failed to ensure schema")

    def upsert_config(self, cfg: GroupConfig) -> None:
        try:
            self._service.spreadsheets().values().update(
                spreadsheetId=self._sheet_id,
                range="config!A2",
                valueInputOption="RAW",
                body={
                    "values": [
                        [
                            cfg.group_id,
                            cfg.baby_name,
                            cfg.date_of_birth.isoformat(),
                            cfg.sex,
                            cfg.timezone,
                            cfg.units,
                            cfg.gestational_age_at_birth,
                            cfg.birth_weight_kg,
                            cfg.birth_length_cm,
                            cfg.birth_head_circumference_cm,
                            cfg.place_of_birth,
                            cfg.delivery_type,
                            cfg.sheet_url,
                        ]
                    ]
                },
            ).execute()
        except Exception:
            LOGGER.exception("Failed to upsert config")

    def load_config(self) -> GroupConfig | None:
        try:
            resp = (
                self._service.spreadsheets()
                .values()
                .get(spreadsheetId=self._sheet_id, range="config!A2:M2")
                .execute()
            )
            rows = resp.get("values", [])
            if not rows:
                return None
            row = rows[0]
            return GroupConfig(
                group_id=int(row[0]),
                baby_name=row[1],
                date_of_birth=datetime.fromisoformat(row[2]),
                sex=row[3],
                timezone=row[4],
                units=row[5],
                gestational_age_at_birth=row[6],
                birth_weight_kg=float(row[7]) if row[7] else None,
                birth_length_cm=float(row[8]) if row[8] else None,
                birth_head_circumference_cm=float(row[9]) if row[9] else None,
                place_of_birth=row[10],
                delivery_type=row[11],
                sheet_url=row[12],
            )
        except Exception:
            LOGGER.exception("Failed to load config")
            return None

    def append_raw_log(self, row: list[Any]) -> None:
        try:
            self._service.spreadsheets().values().append(
                spreadsheetId=self._sheet_id,
                range="raw_log!A:I",
                valueInputOption="RAW",
                insertDataOption="INSERT_ROWS",
                body={"values": [row]},
            ).execute()
        except Exception:
            LOGGER.exception("Failed to append raw log")

    def append_event(self, event: ParsedEvent) -> None:
        try:
            self._service.spreadsheets().values().append(
                spreadsheetId=self._sheet_id,
                range="events_structured!A:G",
                valueInputOption="RAW",
                insertDataOption="INSERT_ROWS",
                body={
                    "values": [
                        [
                            event.timestamp.isoformat(),
                            event.event_type,
                            event.numeric_value,
                            event.unit,
                            event.baby_age_days,
                            json.dumps(event.derived_fields, ensure_ascii=False),
                            event.source_message_id,
                        ]
                    ]
                },
            ).execute()
        except Exception:
            LOGGER.exception("Failed to append structured event")

    def list_weight_events(self) -> list[dict[str, Any]]:
        try:
            resp = (
                self._service.spreadsheets()
                .values()
                .get(spreadsheetId=self._sheet_id, range="events_structured!A2:G")
                .execute()
            )
            rows = resp.get("values", [])
            out: list[dict[str, Any]] = []
            for row in rows:
                if len(row) < 7 or row[1] != "weight":
                    continue
                out.append(
                    {
                        "timestamp": row[0],
                        "value": float(row[2]),
                        "unit": row[3],
                        "baby_age_days": int(float(row[4])) if row[4] else None,
                    }
                )
            return out
        except Exception:
            LOGGER.exception("Failed to list weight events")
            return []

    def list_medical_events(self) -> list[dict[str, Any]]:
        try:
            resp = (
                self._service.spreadsheets()
                .values()
                .get(spreadsheetId=self._sheet_id, range="events_structured!A2:G")
                .execute()
            )
            rows = resp.get("values", [])
            out: list[dict[str, Any]] = []
            for row in rows:
                if len(row) < 7 or row[1] != "medical":
                    continue
                out.append(
                    {
                        "timestamp": row[0],
                        "derived": row[5],
                    }
                )
            return out
        except Exception:
            LOGGER.exception("Failed to list medical events")
            return []

    def append_milestone(self, month_number: int, sent_at: str) -> None:
        try:
            self._service.spreadsheets().values().append(
                spreadsheetId=self._sheet_id,
                range="milestones!A:D",
                valueInputOption="RAW",
                insertDataOption="INSERT_ROWS",
                body={"values": [[month_number, sent_at, "", ""]]},
            ).execute()
        except Exception:
            LOGGER.exception("Failed to append milestone")
