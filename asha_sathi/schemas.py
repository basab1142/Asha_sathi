"""The register row. Change this to match the columns of mom's real register."""
from __future__ import annotations

from datetime import date
from enum import Enum

from pydantic import BaseModel, Field


class VisitType(str, Enum):
    ANC = "ANC"                    # pregnancy check (গর্ভবতী)
    PNC = "PNC"                    # after delivery, mother (প্রসূতি)
    HBNC = "HBNC"                  # home-based newborn care (নবজাতক)
    IMMUNISATION = "immunisation"  # টিকা
    FAMILY_PLANNING = "family_planning"
    OTHER = "other"


class VisitEntry(BaseModel):
    visit_date: date
    beneficiary: str = Field(description="Name or household number as she said it")
    visit_type: VisitType
    pregnancy_month: int | None = Field(default=None, ge=1, le=10)
    child_age_days: int | None = Field(default=None, ge=0)
    services_given: list[str] = Field(default_factory=list,
                                      description="Short Bengali phrases, e.g. 'প্রেসার মাপা', 'আয়রন ট্যাবলেট'")
    next_due: date | None = None
    danger_signs_mentioned: list[str] = Field(default_factory=list,
                                              description="Only record what she said. Never infer.")
    notes: str = ""
    missing_info: list[str] = Field(default_factory=list,
                                    description="Bengali names of fields she didn't mention, e.g. 'পরের ভিজিটের তারিখ'")


def json_schema_for_prompt() -> str:
    import json
    return json.dumps(VisitEntry.model_json_schema(), ensure_ascii=False, indent=1)
