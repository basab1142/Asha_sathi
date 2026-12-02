"""Offline tests: no network, no API keys. Run with `pytest -q`."""
import json
from datetime import date

import pytest

from asha_sathi import db, extract, formatting
from asha_sathi.schemas import VisitEntry, VisitType

TODAY = date(2026, 12, 2)
GOOD = {"visit_date": "2026-12-02", "beneficiary": "রিনা মণ্ডল", "visit_type": "ANC",
        "pregnancy_month": 7, "child_age_days": None, "services_given": ["প্রেসার মাপা"],
        "next_due": "2026-12-15", "danger_signs_mentioned": [], "notes": "", "missing_info": []}


def test_prompt_fills_placeholders():
    p = extract.build_system_prompt(TODAY)
    assert "2026-12-02" in p and "Wednesday" in p and "{{" not in p


def test_extract_with_fake_llm():
    e = extract.extract("x", on=TODAY, generate=lambda s, u: json.dumps(GOOD, ensure_ascii=False))
    assert e.visit_type is VisitType.ANC and e.next_due == date(2026, 12, 15)


def test_extract_tolerates_code_fence_and_retries():
    calls = iter(["not json", "```json\n" + json.dumps(GOOD) + "\n```"])
    e = extract.extract("x", on=TODAY, generate=lambda s, u: next(calls))
    assert e.beneficiary == "রিনা মণ্ডল"


def test_extract_gives_up():
    with pytest.raises(extract.ExtractionError):
        extract.extract("x", on=TODAY, generate=lambda s, u: "{}", retries=1)


def test_summary_has_refer_line_only_with_danger_sign():
    e = VisitEntry.model_validate(GOOD)
    assert formatting.REFER_LINE not in formatting.entry_summary(e)
    e2 = e.model_copy(update={"danger_signs_mentioned": ["রক্ত যাচ্ছে"]})
    assert formatting.REFER_LINE in formatting.entry_summary(e2)
    assert "১৫ ডিসেম্বর" in formatting.entry_summary(e)


def test_db_pending_save_due_export(tmp_path):
    p = str(tmp_path / "t.db")
    wa = "919800000000"
    e = VisitEntry.model_validate({**GOOD, "next_due": "2026-12-02"})
    db.set_pending(wa, e, "t", db_path=p)
    got = db.pop_pending(wa, db_path=p)
    assert got == e and db.pop_pending(wa, db_path=p) is None
    db.save_entry(wa, got, db_path=p)
    rows = db.due_today(wa, TODAY, db_path=p)
    assert [r["beneficiary"] for r in rows] == ["রিনা মণ্ডল"]
    assert "রিনা মণ্ডল" in formatting.due_list(rows, TODAY)
    out = db.export_xlsx(wa, str(tmp_path / "k.xlsx"), db_path=p)
    import pandas as pd
    df = pd.read_excel(out)
    assert list(df.columns)[0] == "তারিখ" and len(df) == 1


def test_mark_seen_dedup(tmp_path):
    p = str(tmp_path / "t.db")
    assert db.mark_seen("u1", db_path=p) is True
    assert db.mark_seen("u1", db_path=p) is False


def test_delete_last_entry(tmp_path):
    p = str(tmp_path / "t.db")
    wa = "919800000000"
    e1 = VisitEntry.model_validate(GOOD)
    e2 = e1.model_copy(update={"beneficiary": "সুমিতা দাস"})
    db.save_entry(wa, e1, db_path=p)
    db.save_entry(wa, e2, db_path=p)
    deleted = db.delete_last_entry(wa, db_path=p)
    assert deleted and deleted["beneficiary"] == "সুমিতা দাস"
    remaining = db.delete_last_entry(wa, db_path=p)
    assert remaining and remaining["beneficiary"] == "রিনা মণ্ডল"
    assert db.delete_last_entry(wa, db_path=p) is None


def test_find_history(tmp_path):
    p = str(tmp_path / "t.db")
    wa = "919800000000"
    for d in ("2026-11-25", "2026-12-08", "2026-12-15"):
        db.save_entry(wa, VisitEntry.model_validate({**GOOD, "visit_date": d}), db_path=p)
    db.save_entry(wa, VisitEntry.model_validate({**GOOD, "beneficiary": "সুমিতা দাস"}), db_path=p)
    rows = db.find_history(wa, "রিনা", db_path=p)
    assert [r["visit_date"] for r in rows] == ["2026-12-15", "2026-12-08", "2026-11-25"]
    assert all(r["beneficiary"] == "রিনা মণ্ডল" for r in rows)
    assert db.find_history(wa, "কেউ নেই", db_path=p) == []
    assert db.find_history("other-user", "রিনা", db_path=p) == []
    assert "১৫ ডিসেম্বর" in formatting.beneficiary_history(rows, "রিনা")
