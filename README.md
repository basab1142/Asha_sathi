# ASHA Sathi

A tiny Telegram helper for a single [ASHA](https://en.wikipedia.org/wiki/Accredited_Social_Health_Activist)
worker. She sends a Bengali voice note (or text) after a home visit; the bot turns it into a
structured register entry, reads it back in Bengali, and saves it to SQLite when she taps ✅.

Built as a personal tool — one user, laptop + free tiers, ₹0/month. Not a product.

## What it does

- Accepts Bengali voice notes and text messages on Telegram.
- Transcribes voice (Gemini) and extracts a structured `VisitEntry`
  (beneficiary, visit type, pregnancy month / child age, services, next due date,
  danger signs mentioned).
- Replies with a short Bengali summary and ✅ / ✏️ buttons; saves to SQLite on ✅.
- `আজ` → today's due-today list. `খাতা` → exports the register as an `.xlsx`.
- Records danger signs verbatim and appends a fixed "ANM দিদি / স্বাস্থ্যকেন্দ্রে জানান"
  line. **It never diagnoses or gives medical advice.**

## Design constraints

- **Zero budget.** Telegram Bot API (free), Gemini free tier, SQLite file, laptop + ngrok.
- **Bengali-first UX.** Short messages, simple words. Dialect words (পোয়াতি, ছাওয়াল) handled.
- **Allow-list only.** Only numeric Telegram IDs in `ALLOWED_TG_IDS` are answered.
- **Privacy.** `.env`, `data/`, `*.db`, and `*.xlsx` are gitignored.
  Transcripts are never logged at INFO level.

## Requirements

- Python 3.11+
- A Gemini API key — free from https://aistudio.google.com/apikey
- A Telegram bot token (from `@BotFather`) and your numeric Telegram id (from `@userinfobot`)
- `ngrok` with a free static domain (to receive Telegram webhooks on your laptop)

## Setup

```bash
git clone https://github.com/<you>/asha-sathi.git
cd asha-sathi

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[dev]"

cp .env.example .env               # fill in the values below
```

Edit `.env`:

```ini
LLM_PROVIDER=gemini
GEMINI_API_KEY=...                 # from aistudio.google.com/apikey
GEMINI_MODEL=gemini-3.5-flash-lite

TG_BOT_TOKEN=...                   # from @BotFather
TG_WEBHOOK_SECRET=pick-any-random-string
ALLOWED_TG_IDS=123456789,234567890 # comma-separated numeric ids from @userinfobot

DB_PATH=data/asha.db
TIMEZONE=Asia/Kolkata
```

Verify everything works offline:

```bash
pytest -q
python cli.py "রিনা মণ্ডল, সাত মাসের পোয়াতি, প্রেসার মাপলাম, আয়রন দিলাম, পরের ভিজিট ১৫ তারিখে"
python scripts/eval_extract.py     # extraction accuracy on tests/samples/cases.jsonl
```

## Running the bot

Three terminals:

**1. Start the FastAPI app:**
```bash
uvicorn asha_sathi.app:app --port 8000
```

**2. Expose it with ngrok** (claim a free static domain at ngrok.com → Domains):
```bash
ngrok http --domain=<your-domain>.ngrok-free.app 8000
```

**3. Register the webhook with Telegram** (one-time per URL change):
```bash
curl -X POST "https://api.telegram.org/bot<TG_BOT_TOKEN>/setWebhook" \
  -d "url=https://<your-domain>.ngrok-free.app/webhook" \
  -d "secret_token=<TG_WEBHOOK_SECRET>" \
  -d 'allowed_updates=["message","callback_query"]'
```

Check it took:
```bash
curl "https://api.telegram.org/bot<TG_BOT_TOKEN>/getWebhookInfo"
```

Now open Telegram, find your bot by its `@username`, and send `/start`. You should see the
Bengali help text. Send a voice note describing a visit; tap ✅ to save.

Full setup walkthrough: [`docs/TELEGRAM_SETUP.md`](docs/TELEGRAM_SETUP.md).

## Project layout

```
asha_sathi/
  app.py          FastAPI webhook (POST /webhook, secret-token auth) + message router
  config.py       env vars via python-dotenv
  schemas.py      VisitEntry (Pydantic v2) — the register row
  llm.py          provider wrapper: Gemini | Groq → generate_json(), transcribe()
  extract.py      Bengali text → VisitEntry (prompt in prompts/extract_bn.md)
  asr.py          audio bytes → Bengali text (Gemini)
  formatting.py   VisitEntry → Bengali summary; due-list text; help text
  db.py           SQLite: pending entries, saved entries, due_today, export_xlsx
  telegram.py     Bot API client: send text/buttons/document, download media, parse updates
cli.py            type Bengali text → see the extracted VisitEntry
scripts/
  eval_extract.py field-accuracy harness over tests/samples/cases.jsonl
prompts/
  extract_bn.md   the system prompt (examples > rules)
tests/            offline tests — no network, no API keys
```

## Development

```bash
pytest -q                          # all offline tests must stay green
python scripts/eval_extract.py     # field accuracy on 30 synthetic cases (target ≥ 90%)
```

When the schema changes, update together: `schemas.py`, `prompts/extract_bn.md`,
`formatting.py`, `db.py` export columns, and `tests/samples/cases.jsonl`.

## Troubleshooting

- **403 on every webhook POST** → `TG_WEBHOOK_SECRET` in `.env` doesn't match the value
  passed to `setWebhook`. Re-run `setWebhook`.
- **Bot ignores your messages** → your Telegram id isn't in `ALLOWED_TG_IDS`. Check via
  `@userinfobot` and update `.env`.
- **`getWebhookInfo` shows `last_error_message`** → ngrok tunnel is down, or the uvicorn
  process isn't running on the port ngrok points at.
- **Gemini 404 "model not found"** → the free-tier flash model name changes periodically.
  Check https://ai.google.dev/gemini-api/docs/models and update `GEMINI_MODEL` in `.env`.
- **Gemini 503 UNAVAILABLE during extraction** → transient overload. The eval script
  retries automatically; the live bot will show a Bengali "try again" message.

## Status

- Extraction (text → `VisitEntry`): tested on 30 synthetic cases, ≥ 90% field accuracy.
- Telegram round-trip (text + voice): live.
- SQLite save, `আজ` due-list, `খাতা` Excel export: wired.
- Local Bengali ASR (IndicConformer): deferred — Gemini for now.
