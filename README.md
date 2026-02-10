# Baby Log AI (initial build)

Private Telegram group bot for newborn logging with Google Sheets as the only datastore.

## Implemented in this initial build

- Group-only operation (ignores DMs/other chats by group ID config)
- `/setup` interactive flow with persistent single-row config storage
- Raw capture pipeline with `raw_log` appends for all eligible messages
- Voice hard-ignore (not logged, not parsed)
- Selective parsing:
  - Weight: `w:` prefix or numeric forms like `4.3kg`, `4300 g`
  - Medical: `v:`, `doctor:`, `hospital:` prefixes only
- Structured event writes to `events_structured`
- `/weight` quick trend and percentile text output
- `/medical` chronological timeline output
- `/sheet` Google Sheet URL output
- Milestone scheduler (weekly first month + monthly thereafter)

## Setup

1. Create a Telegram bot and get token.
2. Create a Google Sheet and share it with your service account email.
3. Export service account key JSON.
4. Set env vars:

```bash
export TELEGRAM_BOT_TOKEN=...
export TELEGRAM_GROUP_ID=...
export GOOGLE_SHEET_ID=...
export GOOGLE_SERVICE_ACCOUNT_FILE=/path/to/key.json
export DEFAULT_TIMEZONE=Asia/Bangkok
```

5. Install and run:

```bash
pip install -e '.[dev]'
python -m babylog_bot.main
```

## Notes

- This is a calm/silent-first foundation.
- Failures are logged server-side and mostly silent in-group.
- `/export_medical_pdf` currently emits a text document placeholder and can be upgraded to true PDF next.
