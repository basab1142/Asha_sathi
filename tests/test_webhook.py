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


def test_delete_last_command(monkeypatch):
    c, sent = setup(monkeypatch)
    while appmod.db.delete_last_entry(CHAT) is not None:
        pass  # strip leftover rows from earlier tests (shared test DB)
    c.post("/webhook", json=voice_update(10, CHAT, "fid1"), headers=HEADERS)
    c.post("/webhook", json=button_update(11, CHAT, "confirm"), headers=HEADERS)
    c.post("/webhook", json=text_update(12, CHAT, "মুছে দাও"), headers=HEADERS)
    assert sent[-1][0] == "text" and "মুছে দেওয়া হল" in sent[-1][1]
    c.post("/webhook", json=text_update(13, CHAT, "মুছে দাও"), headers=HEADERS)
    assert "কিছু মুছতে নেই" in sent[-1][1]


def test_edit_by_voice_replaces_pending(monkeypatch):
    c, sent = setup(monkeypatch)
    entries = iter([
        ENTRY,
        ENTRY.model_copy(update={"beneficiary": "সুমিতা দাস"}),
    ])
    monkeypatch.setattr(appmod.extract, "extract", lambda t: next(entries))
    c.post("/webhook", json=voice_update(20, CHAT, "fid1"), headers=HEADERS)
    c.post("/webhook", json=button_update(21, CHAT, "retry"), headers=HEADERS)
    assert "পুরো ভিজিটের কথা আবার বলুন" in sent[-1][1]
    c.post("/webhook", json=voice_update(22, CHAT, "fid2"), headers=HEADERS)
    assert sent[-1][0] == "buttons" and "সুমিতা দাস" in sent[-1][1]
    c.post("/webhook", json=button_update(23, CHAT, "confirm"), headers=HEADERS)
    assert sent[-1][0] == "text" and "সুমিতা দাস" in sent[-1][1]


def test_history_command(monkeypatch):
    c, sent = setup(monkeypatch)
    while appmod.db.delete_last_entry(CHAT) is not None:
        pass
    c.post("/webhook", json=voice_update(40, CHAT, "fid1"), headers=HEADERS)
    c.post("/webhook", json=button_update(41, CHAT, "confirm"), headers=HEADERS)
    c.post("/webhook", json=voice_update(42, CHAT, "fid2"), headers=HEADERS)
    c.post("/webhook", json=button_update(43, CHAT, "confirm"), headers=HEADERS)
    c.post("/webhook", json=text_update(44, CHAT, "ইতিহাস রিনা"), headers=HEADERS)
    body = sent[-1][1]
    assert sent[-1][0] == "text" and "২টি ভিজিট" in body and body.count("রিনা মণ্ডল") == 2
    c.post("/webhook", json=text_update(45, CHAT, "ইতিহাস কেউ নেই"), headers=HEADERS)
    assert "কোনো এন্ট্রি পাইনি" in sent[-1][1]
    c.post("/webhook", json=text_update(46, CHAT, "ইতিহাস"), headers=HEADERS)
    assert "কার ইতিহাস দেখবেন" in sent[-1][1]


def test_rate_limit_shows_friendly_message(monkeypatch):
    c, sent = setup(monkeypatch)

    def boom(_t):
        raise appmod.llm.RateLimitError("429 RESOURCE_EXHAUSTED")

    monkeypatch.setattr(appmod.extract, "extract", boom)
    c.post("/webhook", json=text_update(30, CHAT, "রিনা মণ্ডল, সাত মাসের পোয়াতি"), headers=HEADERS)
    assert sent[-1][0] == "text" and "একটু পরে আবার পাঠান" in sent[-1][1]
