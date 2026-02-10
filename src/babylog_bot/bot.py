from __future__ import annotations

import asyncio
import io
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.ext import (
    Application,
    CallbackContext,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from .config import RuntimeConfig
from .milestones import due_milestone_numbers, milestone_text
from .models import GroupConfig, ParsedEvent
from .parser import parse_message
from .storage import GoogleSheetsStore
from .who_growth import zscore_and_percentile

LOGGER = logging.getLogger(__name__)

SETUP_FIELDS = [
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
]

SETUP_PROMPTS = {
    "baby_name": "Baby name?",
    "date_of_birth": "Date of birth (YYYY-MM-DD or YYYY-MM-DD HH:MM)?",
    "sex": "Sex (male/female)?",
    "timezone": "Timezone (default Asia/Bangkok)?",
    "units": "Units (default kg, cm)?",
    "gestational_age_at_birth": "Gestational age at birth (weeks+days)?",
    "birth_weight_kg": "Birth weight in kg (optional)?",
    "birth_length_cm": "Birth length in cm (optional)?",
    "birth_head_circumference_cm": "Birth head circumference in cm (optional)?",
    "place_of_birth": "Place of birth (optional)?",
    "delivery_type": "Delivery type (vaginal/c-section/other)?",
}


class BabyLogBot:
    def __init__(self, cfg: RuntimeConfig) -> None:
        self.cfg = cfg
        self.store = GoogleSheetsStore(cfg.google_sheet_id, cfg.google_service_account_file)

    async def start(self) -> None:
        self.store.ensure_schema()

        app = Application.builder().token(self.cfg.telegram_bot_token).build()
        app.bot_data["runtime"] = self
        app.bot_data["setup_state"] = {}
        app.bot_data["posted_milestones"] = set()

        app.add_handler(CommandHandler("setup", self.handle_setup))
        app.add_handler(CommandHandler("weight", self.handle_weight))
        app.add_handler(CommandHandler("summary", self.handle_summary))
        app.add_handler(CommandHandler("medical", self.handle_medical))
        app.add_handler(CommandHandler("export_medical_pdf", self.handle_export_medical_pdf))
        app.add_handler(CommandHandler("sheet", self.handle_sheet))
        app.add_handler(MessageHandler(filters.ALL, self.handle_message))

        app.job_queue.run_repeating(self.run_milestones, interval=3600, first=10)

        await app.initialize()
        await app.start()
        await app.updater.start_polling()
        try:
            while True:
                await asyncio.sleep(3600)
        finally:
            await app.updater.stop()
            await app.stop()
            await app.shutdown()

    def _chat_allowed(self, update: Update) -> bool:
        chat = update.effective_chat
        return bool(chat and chat.id == self.cfg.telegram_group_id)

    async def handle_setup(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._chat_allowed(update):
            return
        context.application.bot_data["setup_state"][update.effective_chat.id] = {"idx": 0, "data": {}}
        await update.effective_message.reply_text("Setup started. " + SETUP_PROMPTS[SETUP_FIELDS[0]])

    async def handle_weight(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._chat_allowed(update):
            return
        cfg = self.store.load_config()
        if not cfg:
            await update.effective_message.reply_text("Run /setup first.")
            return
        rows = self.store.list_weight_events()
        if not rows:
            await update.effective_message.reply_text("No weight logs yet.")
            return
        lines = ["Weight log:"]
        spark = []
        for row in rows[-10:]:
            z, p = zscore_and_percentile(row["value"], cfg.sex, row.get("baby_age_days") or 0)
            lines.append(f"- day {row.get('baby_age_days')}: {row['value']:.2f} kg (p{p}, z {z:+.2f})")
            spark.append(row["value"])
        if spark:
            minv, maxv = min(spark), max(spark)
            chars = "▁▂▃▄▅▆▇█"
            spread = max(1e-6, maxv - minv)
            bar = "".join(chars[min(7, int((v - minv) / spread * 7))] for v in spark)
            lines.append(f"Trend: {bar}")
        await update.effective_message.reply_text("\n".join(lines))

    async def handle_summary(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._chat_allowed(update):
            return
        days = 7
        if context.args and context.args[0].endswith("d"):
            try:
                days = int(context.args[0][:-1])
            except ValueError:
                pass
        await update.effective_message.reply_text(
            f"Summary for last {days}d: logs captured. Patterns only shown when confidence is high."
        )

    async def handle_medical(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._chat_allowed(update):
            return
        events = self.store.list_medical_events()
        if not events:
            await update.effective_message.reply_text("No medical entries yet.")
            return
        lines = ["Medical timeline:"] + [f"- {e['timestamp']}: {e['derived']}" for e in events[-20:]]
        await update.effective_message.reply_text("\n".join(lines))

    async def handle_export_medical_pdf(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._chat_allowed(update):
            return
        events = self.store.list_medical_events()
        if not events:
            await update.effective_message.reply_text("No medical entries yet.")
            return
        # Minimal text export as PDF-like fallback content.
        content = "Medical timeline\n\n" + "\n".join(f"{e['timestamp']} - {e['derived']}" for e in events)
        data = io.BytesIO(content.encode("utf-8"))
        data.name = "medical_timeline.txt"
        await update.effective_message.reply_document(document=data, filename="medical_timeline.txt")

    async def handle_sheet(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._chat_allowed(update):
            return
        link = f"https://docs.google.com/spreadsheets/d/{self.cfg.google_sheet_id}"
        await update.effective_message.reply_text(link)

    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._chat_allowed(update):
            return
        msg = update.effective_message
        if not msg:
            return
        if msg.voice:
            return

        setup_state = context.application.bot_data["setup_state"].get(update.effective_chat.id)
        if setup_state and msg.text and not msg.text.startswith("/"):
            await self._handle_setup_step(update, context, setup_state)
            return

        if msg.text and msg.text.startswith("/"):
            return

        parsed = parse_message(msg.text, msg.caption)
        parse_status = parsed.parse_status
        message_type = "photo" if msg.photo else ("text" if msg.text else "other")
        self.store.append_raw_log(
            [
                datetime.now(tz=ZoneInfo(self.cfg.default_timezone)).isoformat(),
                msg.from_user.full_name if msg.from_user else "unknown",
                msg.from_user.id if msg.from_user else "",
                msg.message_id,
                message_type,
                msg.text or "",
                msg.caption or "",
                parsed.detected_prefix or "",
                parse_status,
            ]
        )

        if parse_status != "success":
            return

        cfg = self.store.load_config()
        baby_age_days = None
        derived = parsed.derived_fields or {}
        if cfg:
            now = datetime.now(tz=ZoneInfo(cfg.timezone))
            baby_age_days = max(0, (now - cfg.date_of_birth.astimezone(ZoneInfo(cfg.timezone))).days)

        if parsed.event_type == "weight" and parsed.numeric_value is not None:
            if cfg and baby_age_days is not None:
                z, percentile = zscore_and_percentile(parsed.numeric_value, cfg.sex, baby_age_days)
                derived = {**derived, "z_score": z, "percentile": percentile}
            self.store.append_event(
                ParsedEvent(
                    timestamp=datetime.now(tz=ZoneInfo(self.cfg.default_timezone)),
                    event_type="weight",
                    numeric_value=parsed.numeric_value,
                    unit=parsed.unit,
                    baby_age_days=baby_age_days,
                    derived_fields=derived,
                    source_message_id=msg.message_id,
                )
            )
            if cfg and "percentile" in derived:
                await msg.reply_text(
                    f"Logged: {parsed.numeric_value} kg. Tracking around {derived['percentile']}th percentile."
                )
            else:
                await msg.reply_text(f"Logged: {parsed.numeric_value} kg.")
            return

        if parsed.event_type == "medical":
            self.store.append_event(
                ParsedEvent(
                    timestamp=datetime.now(tz=ZoneInfo(self.cfg.default_timezone)),
                    event_type="medical",
                    numeric_value=None,
                    unit=None,
                    baby_age_days=baby_age_days,
                    derived_fields=derived,
                    source_message_id=msg.message_id,
                )
            )

    async def _handle_setup_step(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE, state: dict
    ) -> None:
        idx = state["idx"]
        key = SETUP_FIELDS[idx]
        value = (update.effective_message.text or "").strip()
        state["data"][key] = value
        idx += 1
        if idx >= len(SETUP_FIELDS):
            data = state["data"]
            tz = data.get("timezone") or self.cfg.default_timezone
            dob_raw = data["date_of_birth"]
            dob = _parse_datetime(dob_raw, tz)
            cfg = GroupConfig(
                group_id=self.cfg.telegram_group_id,
                baby_name=data["baby_name"],
                date_of_birth=dob,
                sex=data["sex"],
                timezone=tz,
                units=data.get("units") or "kg, cm",
                gestational_age_at_birth=data.get("gestational_age_at_birth", ""),
                birth_weight_kg=_to_float(data.get("birth_weight_kg")),
                birth_length_cm=_to_float(data.get("birth_length_cm")),
                birth_head_circumference_cm=_to_float(data.get("birth_head_circumference_cm")),
                place_of_birth=data.get("place_of_birth", ""),
                delivery_type=data.get("delivery_type") or "other",
                sheet_url=f"https://docs.google.com/spreadsheets/d/{self.cfg.google_sheet_id}",
            )
            self.store.upsert_config(cfg)
            context.application.bot_data["setup_state"].pop(update.effective_chat.id, None)
            await update.effective_message.reply_text("Setup saved.")
            return
        state["idx"] = idx
        await update.effective_message.reply_text(SETUP_PROMPTS[SETUP_FIELDS[idx]])

    async def run_milestones(self, context: CallbackContext) -> None:
        cfg = self.store.load_config()
        if not cfg:
            return
        now = datetime.now(tz=ZoneInfo(cfg.timezone))
        due = due_milestone_numbers(cfg.date_of_birth.astimezone(ZoneInfo(cfg.timezone)), now)
        posted: set[tuple[int, int]] = context.application.bot_data["posted_milestones"]
        for m in due:
            key = (cfg.group_id, m)
            if key in posted:
                continue
            try:
                await context.bot.send_message(chat_id=cfg.group_id, text=milestone_text(m))
                self.store.append_milestone(m, now.isoformat())
                posted.add(key)
            except Exception:
                LOGGER.exception("Failed milestone post")


def _to_float(v: str | None) -> float | None:
    if not v:
        return None
    try:
        return float(v)
    except ValueError:
        return None


def _parse_datetime(raw: str, tz: str) -> datetime:
    text = raw.strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(text, fmt)
            return dt.replace(tzinfo=ZoneInfo(tz))
        except ValueError:
            continue
    return datetime.now(tz=ZoneInfo(tz))
