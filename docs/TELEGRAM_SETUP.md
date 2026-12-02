# Telegram Bot setup (free, for one user)

Telegram's Bot API is free with no per-month limits for personal use — no business
verification, no templates, no 24-hour reply window.

## Steps

1. **Create the bot.** Open Telegram → message **@BotFather** → `/newbot` → pick a display
   name (e.g. *ASHA Sathi*) and a unique username ending in `bot`. BotFather replies with
   a **token** like `123456789:ABCDEF...`. Put it in `.env` as `TG_BOT_TOKEN`.
2. **Get the allowed Telegram IDs.** Mom opens Telegram → messages **@userinfobot** →
   copies her numeric `id`. You do the same. Put both in `.env` as
   `ALLOWED_TG_IDS=<her_id>,<your_id>` (comma-separated, no spaces required).
3. **Pick a webhook secret.** Any random string, e.g. `asha-sathi-xyz`. Put in `.env` as
   `TG_WEBHOOK_SECRET`. Telegram will send it back in the
   `X-Telegram-Bot-Api-Secret-Token` header on every update; the bot rejects any POST
   whose header doesn't match.
4. **Start the bot locally.**
   ```
   .venv/Scripts/python.exe -m uvicorn asha_sathi.app:app --reload --port 8000
   ```
5. **Tunnel with ngrok** (claim a free static domain at ngrok.com → Domains if needed):
   ```
   ngrok http --url=<your-domain>.ngrok-free.app 8000
   ```
6. **Register the webhook with Telegram** (one-time per URL change):
   ```
   curl -X POST "https://api.telegram.org/bot<TG_BOT_TOKEN>/setWebhook" \
     -d "url=https://<your-domain>.ngrok-free.app/webhook" \
     -d "secret_token=<TG_WEBHOOK_SECRET>" \
     -d 'allowed_updates=["message","callback_query"]'
   ```
   Verify: `curl "https://api.telegram.org/bot<TG_BOT_TOKEN>/getWebhookInfo"` — should show
   your URL, pending_update_count 0, and no `last_error_message`.
7. **First message.** Mom opens the bot (search by its @username) → taps **Start** (sends
   `/start`) → should see the Bengali help text.

## Cost
Free. No rate limits for personal use. Telegram also stores voice files for the bot to
download, so no media upload dance.

## Troubleshooting
- **No POSTs arriving** → `getWebhookInfo`. `last_error_message` tells you why
  (wrong port, cert issue, 403 from the server).
- **403 on every request** → `TG_WEBHOOK_SECRET` in `.env` doesn't match the value passed
  to `setWebhook`. Re-run the setWebhook call.
- **Bot replies to anyone, including strangers** → `ALLOWED_TG_IDS` is empty. Fill it in.
- **Switch bot off cleanly** → `curl -X POST "https://api.telegram.org/bot<TOKEN>/deleteWebhook"`.
- **Change the domain** → ngrok restarts usually keep the same static domain; if not,
  rerun `setWebhook` with the new URL.
