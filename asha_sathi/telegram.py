"""Minimal Telegram Bot API client.

Docs: https://core.telegram.org/bots/api
Public surface:
    send_text / send_buttons / send_document / download_media / parse_updates
    answer_callback (dismisses the inline-button "loading" spinner).
"""
from __future__ import annotations

import httpx

from .config import settings


def _base() -> str:
    return f"https://api.telegram.org/bot{settings.tg_bot_token}"


def _post(method: str, json: dict | None = None,
          data: dict | None = None, files: dict | None = None) -> dict:
    r = httpx.post(f"{_base()}/{method}", json=json, data=data, files=files, timeout=30)
    r.raise_for_status()
    return r.json()


def send_text(chat_id: str | int, body: str) -> dict:
    return _post("sendMessage", json={"chat_id": chat_id, "text": body[:4096]})


def send_buttons(chat_id: str | int, body: str, buttons: list[tuple[str, str]]) -> dict:
    """buttons: [(callback_data, label)] — Telegram caps callback_data at 64 bytes."""
    kb = {"inline_keyboard": [[{"text": t, "callback_data": i} for i, t in buttons[:3]]]}
    return _post("sendMessage", json={
        "chat_id": chat_id, "text": body[:4096], "reply_markup": kb,
    })


def answer_callback(callback_query_id: str) -> None:
    _post("answerCallbackQuery", json={"callback_query_id": callback_query_id})


def send_document(chat_id: str | int, path: str, filename: str, caption: str = "") -> dict:
    with open(path, "rb") as f:
        return _post(
            "sendDocument",
            data={"chat_id": str(chat_id), "caption": caption[:1024]},
            files={"document": (filename, f, "application/octet-stream")},
        )


_MIME_BY_EXT = {
    ".oga": "audio/ogg", ".ogg": "audio/ogg",
    ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".wav": "audio/wav",
}


def download_media(file_id: str) -> tuple[bytes, str]:
    """Telegram is a two-step download: getFile -> file_path, then GET file URL."""
    meta = httpx.get(f"{_base()}/getFile", params={"file_id": file_id}, timeout=30)
    meta.raise_for_status()
    file_path = meta.json()["result"]["file_path"]
    url = f"https://api.telegram.org/file/bot{settings.tg_bot_token}/{file_path}"
    blob = httpx.get(url, timeout=60)
    blob.raise_for_status()
    ext = file_path[file_path.rfind("."):].lower() if "." in file_path else ""
    return blob.content, _MIME_BY_EXT.get(ext, "audio/ogg")


def parse_updates(body: dict) -> list[dict]:
    """Flatten a Telegram Update into our simple dicts.

    Shapes returned:
      text:        {"id", "from", "type": "text", "text"}
      audio/voice: {"id", "from", "type": "audio", "media_id"}
      button:      {"id", "from", "type": "interactive", "button_id", "callback_query_id"}
    `id` uses the per-bot-unique `update_id` for dedup.
    """
    uid = body.get("update_id")
    if uid is None:
        return []
    uid_s = f"u{uid}"
    msg = body.get("message")
    if msg:
        chat = str(msg["chat"]["id"])
        base = {"id": uid_s, "from": chat}
        if "text" in msg:
            return [{**base, "type": "text", "text": msg["text"]}]
        if "voice" in msg:
            return [{**base, "type": "audio", "media_id": msg["voice"]["file_id"]}]
        if "audio" in msg:
            return [{**base, "type": "audio", "media_id": msg["audio"]["file_id"]}]
        return []
    cbq = body.get("callback_query")
    if cbq:
        return [{
            "id": uid_s, "from": str(cbq["from"]["id"]), "type": "interactive",
            "button_id": cbq.get("data", ""), "callback_query_id": cbq["id"],
        }]
    return []
