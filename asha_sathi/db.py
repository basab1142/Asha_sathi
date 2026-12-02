"""SQLite storage. One file, no ORM."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

from .config import settings
from .schemas import VisitEntry

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  wa_id TEXT NOT NULL,
  visit_date TEXT NOT NULL,
  beneficiary TEXT NOT NULL,
  visit_type TEXT NOT NULL,
  next_due TEXT,
  data TEXT NOT NULL,              -- full VisitEntry JSON
  created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS pending (  -- one unconfirmed entry per user
  wa_id TEXT PRIMARY KEY,
  data TEXT NOT NULL,
  transcript TEXT,
  created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS seen_messages (id TEXT PRIMARY KEY);
"""

EXPORT_COLUMNS = {  # db/json key -> Bengali column header
    "visit_date": "তারিখ", "beneficiary": "নাম / বাড়ি", "visit_type": "ধরন",
    "pregnancy_month": "গর্ভের মাস", "child_age_days": "বাচ্চার বয়স (দিন)",
    "services_given": "যা দেওয়া হয়েছে", "next_due": "পরের ভিজিট",
    "danger_signs_mentioned": "সমস্যা", "notes": "নোট",
}


def _path(db_path: str | None) -> str:
    p = db_path or settings.db_path
    Path(p).parent.mkdir(parents=True, exist_ok=True)
    return p


@contextmanager
def connect(db_path: str | None = None):
    conn = sqlite3.connect(_path(db_path))
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(SCHEMA)
        yield conn
        conn.commit()
    finally:
        conn.close()


def mark_seen(message_id: str, db_path: str | None = None) -> bool:
    """Returns True if this is the first time we see the message (process it)."""
    with connect(db_path) as c:
        cur = c.execute("INSERT OR IGNORE INTO seen_messages(id) VALUES (?)", (message_id,))
        return cur.rowcount == 1


def set_pending(wa_id: str, entry: VisitEntry, transcript: str = "", db_path: str | None = None) -> None:
    with connect(db_path) as c:
        c.execute("INSERT OR REPLACE INTO pending(wa_id, data, transcript) VALUES (?,?,?)",
                  (wa_id, entry.model_dump_json(), transcript))


def pop_pending(wa_id: str, db_path: str | None = None) -> VisitEntry | None:
    with connect(db_path) as c:
        row = c.execute("SELECT data FROM pending WHERE wa_id=?", (wa_id,)).fetchone()
        if not row:
            return None
        c.execute("DELETE FROM pending WHERE wa_id=?", (wa_id,))
        return VisitEntry.model_validate_json(row["data"])


def save_entry(wa_id: str, e: VisitEntry, db_path: str | None = None) -> int:
    with connect(db_path) as c:
        cur = c.execute(
            "INSERT INTO entries(wa_id, visit_date, beneficiary, visit_type, next_due, data) "
            "VALUES (?,?,?,?,?,?)",
            (wa_id, e.visit_date.isoformat(), e.beneficiary, e.visit_type.value,
             e.next_due.isoformat() if e.next_due else None, e.model_dump_json()))
        return int(cur.lastrowid)


def delete_last_entry(wa_id: str, db_path: str | None = None) -> dict | None:
    """Delete this user's most recent saved entry. Returns {beneficiary, visit_type} or None."""
    with connect(db_path) as c:
        row = c.execute(
            "SELECT id, beneficiary, visit_type FROM entries WHERE wa_id=? ORDER BY id DESC LIMIT 1",
            (wa_id,),
        ).fetchone()
        if not row:
            return None
        c.execute("DELETE FROM entries WHERE id=?", (row["id"],))
        return {"beneficiary": row["beneficiary"], "visit_type": row["visit_type"]}


def find_history(wa_id: str, name_substr: str, limit: int = 5,
                 db_path: str | None = None) -> list[dict]:
    """Return up to `limit` saved entries whose beneficiary matches `name_substr`, newest first."""
    with connect(db_path) as c:
        rows = c.execute(
            "SELECT data FROM entries WHERE wa_id=? AND beneficiary LIKE ? "
            "ORDER BY visit_date DESC, id DESC LIMIT ?",
            (wa_id, f"%{name_substr}%", limit),
        ).fetchall()
        return [json.loads(r["data"]) for r in rows]


def due_today(wa_id: str, on: date, overdue_days: int = 7, db_path: str | None = None) -> list[dict]:
    """Latest entry per beneficiary whose next_due is today or overdue (up to N days)."""
    lo = (on - timedelta(days=overdue_days)).isoformat()
    with connect(db_path) as c:
        rows = c.execute(
            """
            SELECT e.beneficiary, e.visit_type, e.next_due FROM entries e
            JOIN (SELECT beneficiary, MAX(id) AS mid FROM entries WHERE wa_id=? GROUP BY beneficiary) l
              ON e.id = l.mid
            WHERE e.next_due IS NOT NULL AND e.next_due BETWEEN ? AND ?
            ORDER BY e.next_due, e.beneficiary
            """, (wa_id, lo, on.isoformat())).fetchall()
        return [dict(r) for r in rows]


def export_xlsx(wa_id: str, out_path: str, db_path: str | None = None) -> str:
    import pandas as pd

    with connect(db_path) as c:
        rows = [json.loads(r["data"]) for r in
                c.execute("SELECT data FROM entries WHERE wa_id=? ORDER BY visit_date, id", (wa_id,))]
    for r in rows:
        for k in ("services_given", "danger_signs_mentioned"):
            r[k] = ", ".join(r.get(k) or [])
    df = pd.DataFrame(rows, columns=list(EXPORT_COLUMNS)).rename(columns=EXPORT_COLUMNS)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    df.to_excel(out_path, index=False)
    return out_path
