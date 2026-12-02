"""Seed data/asha.db with three demo entries so you can exercise `আজ` / `খাতা` manually
without waiting a week for real visits to pile up.

    python scripts/seed_demo.py <your_telegram_chat_id>

Produces: one entry due today, one overdue by 3 days, one due 2 days in the future
(which should NOT appear in `আজ`).
"""
from __future__ import annotations

import sys
from datetime import timedelta

from asha_sathi import db
from asha_sathi.config import today
from asha_sathi.schemas import VisitEntry


def main(chat_id: str) -> None:
    d = today()
    seeds = [
        {
            "visit_date": (d - timedelta(days=5)).isoformat(),
            "beneficiary": "রিনা মণ্ডল",
            "visit_type": "ANC",
            "pregnancy_month": 7,
            "child_age_days": None,
            "services_given": ["প্রেসার মাপা", "আয়রন ট্যাবলেট"],
            "next_due": d.isoformat(),
            "danger_signs_mentioned": [],
            "notes": "",
            "missing_info": [],
        },
        {
            "visit_date": (d - timedelta(days=10)).isoformat(),
            "beneficiary": "সুমিতা দাস",
            "visit_type": "HBNC",
            "pregnancy_month": None,
            "child_age_days": 7,
            "services_given": ["ওজন মাপা"],
            "next_due": (d - timedelta(days=3)).isoformat(),
            "danger_signs_mentioned": [],
            "notes": "",
            "missing_info": [],
        },
        {
            "visit_date": d.isoformat(),
            "beneficiary": "বাড়ি নং ১২",
            "visit_type": "immunisation",
            "pregnancy_month": None,
            "child_age_days": None,
            "services_given": ["পেন্টা টিকা"],
            "next_due": (d + timedelta(days=2)).isoformat(),
            "danger_signs_mentioned": [],
            "notes": "",
            "missing_info": [],
        },
    ]
    for row in seeds:
        db.save_entry(chat_id, VisitEntry.model_validate(row))
    print(f"Seeded {len(seeds)} entries for chat_id={chat_id} into {db.settings.db_path}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python scripts/seed_demo.py <your_telegram_chat_id>")
        sys.exit(1)
    main(sys.argv[1])
