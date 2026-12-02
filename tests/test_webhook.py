"""Webhook flow with Telegram + LLM mocked."""
from fastapi.testclient import TestClient

from asha_sathi import app as appmod
from asha_sathi.schemas import VisitEntry

CHAT = "123456789"
HEADERS = {"X-Telegram-Bot-Api-Secret-Token": "test-secret"}
ENTRY = VisitEntry.model_validate({
    "visit_date": "2026-12-02", "beneficiary": "রিনা মণ্ডল", "visit_type": "ANC",
    "pregnancy_month": 7, "services_given": [], "next_due": "2026-12-15"})


def text_update(uid: int, chat_id: str, body: str) -> dict:
    return {"update_id": uid, "message": {
        "message_id": uid, "date": 1700000000,
        "chat": {"id": int(chat_id), "type": "private"},
        "from": {"id": int(chat_id)},
        "text": body,
    }}


def voice_update(uid: int, chat_id: str, file_id: str) -> dict:
    return {"update_id": uid, "message": {
        "message_id": uid, "date": 1700000000,
        "chat": {"id": int(chat_id), "type": "private"},
        "from": {"id": int(chat_id)},
        "voice": {"file_id": file_id, "duration": 3, "mime_type": "audio/ogg"},
    }}


def button_update(uid: int, chat_id: str, data: str) -> dict:
    return {"update_id": uid, "callback_query": {
        "id": f"cb{uid}",
        "from": {"id": int(chat_id)},
        "message": {"message_id": uid, "chat": {"id": int(chat_id), "type": "private"}},
        "data": data,
    }}


def setup(monkeypatch):
    sent = []
    monkeypatch.setattr(appmod.telegram, "send_text", lambda to, b: sent.append(("text", b)))
    monkeypatch.setattr(appmod.telegram, "send_buttons", lambda to, b, btns: sent.append(("buttons", b)))
    monkeypatch.setattr(appmod.telegram, "answer_callback", lambda cq: None)
    monkeypatch.setattr(appmod.telegram, "download_media", lambda fid: (b"ogg", "audio/ogg"))
    monkeypatch.setattr(appmod.asr, "transcribe", lambda a, m: "রিনা মণ্ডল ...")
    monkeypatch.setattr(appmod.extract, "extract", lambda t: ENTRY)
    return TestClient(appmod.app), sent


def test_secret_token_required(monkeypatch):
    c, sent = setup(monkeypatch)
    r = c.post("/webhook", json=text_update(1, CHAT, "hi"))  # no header
    assert r.status_code == 403
    assert sent == []


def test_voice_note_then_confirm(monkeypatch):
    c, sent = setup(monkeypatch)
    c.post("/webhook", json=voice_update(1, CHAT, "fid1"), headers=HEADERS)
    assert sent[-1][0] == "buttons" and "রিনা মণ্ডল" in sent[-1][1]
    c.post("/webhook", json=button_update(2, CHAT, "confirm"), headers=HEADERS)
    assert sent[-1][0] == "text" and "খাতায় লেখা হল" in sent[-1][1]


def test_duplicate_and_stranger_ignored(monkeypatch):
    c, sent = setup(monkeypatch)
    c.post("/webhook", json=text_update(3, CHAT, "hi"), headers=HEADERS)
    c.post("/webhook", json=text_update(3, CHAT, "hi"), headers=HEADERS)
    c.post("/webhook", json=text_update(4, "999999999", "hi"), headers=HEADERS)
    assert len(sent) == 1
