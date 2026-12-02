"""FastAPI webhook for Telegram Bot API.

Run:   uvicorn asha_sathi.app:app --reload --port 8000
Expose: ngrok http --url=<static-domain> 8000, then register the webhook:

    curl -X POST "https://api.telegram.org/bot<TG_BOT_TOKEN>/setWebhook" \
      -d "url=https://<your-domain>/webhook" \
      -d "secret_token=<TG_WEBHOOK_SECRET>" \
      -d 'allowed_updates=["message","callback_query"]'
"""
from __future__ import annotations

import logging
import tempfile
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, Header, Request, Response

from . import asr, db, extract, formatting, llm, telegram
from .config import settings, today

log = logging.getLogger("asha_sathi")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

app = FastAPI(title="ASHA Sathi")

CMD_TODAY = {"আজ", "aaj", "aj", "today"}
CMD_REGISTER = {"খাতা", "khata", "register", "excel"}
CMD_HELP = {"hi", "hello", "help", "হ্যালো", "নমস্কার", "সাহায্য", "/start", "/help"}
CMD_YES = {"হ্যাঁ", "হ্যা", "ha", "haan", "yes", "ok", "ঠিক আছে"}
CMD_DELETE_LAST = {"মুছে দাও", "মুছে দিন", "undo", "delete"}
CMD_HISTORY = {"ইতিহাস", "খোঁজ", "history"}
BTN_OK, BTN_RETRY = "confirm", "retry"


@app.get("/health")
def health() -> dict:
    return {"ok": True}


@app.post("/webhook")
async def receive(
    request: Request,
    background: BackgroundTasks,
    x_telegram_bot_api_secret_token: str | None = Header(None),
) -> Response:
    if settings.tg_webhook_secret and x_telegram_bot_api_secret_token != settings.tg_webhook_secret:
        return Response(status_code=403)
    body = await request.json()
    for msg in telegram.parse_updates(body):
        if settings.allowed_tg_ids and msg["from"] not in settings.allowed_tg_ids:
            log.warning("Ignoring update from non-allowed sender")
            continue
        if not db.mark_seen(msg["id"]):
            continue  # Telegram retry / duplicate
        background.add_task(handle, msg)
    return Response(content='{"ok":true}', media_type="application/json")


def handle(msg: dict) -> None:
    to = msg["from"]
    try:
        route(msg)
    except llm.RateLimitError:
        log.warning("Rate limited on type=%s", msg["type"])
        telegram.send_text(to, formatting.RATE_LIMIT_MSG)
    except Exception:
        log.exception("Failed handling message type=%s", msg["type"])
        telegram.send_text(to, "😔 বুঝতে পারিনি। আবার একটু ধীরে বলে পাঠান।")


def route(msg: dict) -> None:
    to, kind = msg["from"], msg["type"]

    if kind == "interactive":
        telegram.answer_callback(msg["callback_query_id"])
        return on_button(to, msg.get("button_id", ""))

    if kind == "audio":
        audio, mime = telegram.download_media(msg["media_id"])
        text = asr.transcribe(audio, mime)
        log.info("Transcribed %d chars", len(text))  # never log the text itself
        return on_visit_note(to, text)

    if kind == "text":
        t = msg["text"].strip()
        key = t.lower()
        if key in CMD_TODAY:
            rows = db.due_today(to, today())
            return telegram.send_text(to, formatting.due_list(rows, today()))
        if key in CMD_REGISTER:
            return send_register(to)
        if key in CMD_HELP:
            return telegram.send_text(to, formatting.HELP_TEXT)
        if key in CMD_DELETE_LAST:
            deleted = db.delete_last_entry(to)
            if deleted:
                return telegram.send_text(to, formatting.DELETE_OK.format(name=deleted["beneficiary"]))
            return telegram.send_text(to, formatting.DELETE_EMPTY)
        parts = t.split(maxsplit=1)
        if parts and parts[0].lower() in CMD_HISTORY:
            query = parts[1].strip() if len(parts) > 1 else ""
            if not query:
                return telegram.send_text(to, formatting.HISTORY_USAGE)
            rows = db.find_history(to, query)
            return telegram.send_text(to, formatting.beneficiary_history(rows, query))
        if key in CMD_YES:
            return on_button(to, BTN_OK)
        return on_visit_note(to, t)

    telegram.send_text(to, formatting.HELP_TEXT)


def on_visit_note(to: str, text: str) -> None:
    entry = extract.extract(text)
    db.set_pending(to, entry, transcript=text)
    telegram.send_buttons(to, formatting.entry_summary(entry),
                          [(BTN_OK, "✅ ঠিক আছে"), (BTN_RETRY, "✏️ আবার বলব")])


def on_button(to: str, button_id: str) -> None:
    entry = db.pop_pending(to)
    if button_id == BTN_OK and entry:
        db.save_entry(to, entry)
        telegram.send_text(to, f"✅ খাতায় লেখা হল — {entry.beneficiary}")
    elif button_id == BTN_RETRY:
        telegram.send_text(to, formatting.RETRY_MSG)
    else:
        telegram.send_text(to, "কোনো লেখা বাকি নেই। নতুন ভয়েস মেসেজ পাঠান। 🎤")


def send_register(to: str) -> None:
    d = today()
    out = Path(tempfile.gettempdir()) / f"khata_{d.isoformat()}.xlsx"
    db.export_xlsx(to, str(out))
    telegram.send_document(to, str(out), filename=f"খাতা_{d.isoformat()}.xlsx",
                           caption="📒 আপনার খাতা")
