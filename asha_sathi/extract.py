"""Bengali visit note (text) -> VisitEntry."""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Callable

from pydantic import ValidationError

from . import llm
from .config import today as _today
from .schemas import VisitEntry, json_schema_for_prompt

PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "extract_bn.md"
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


class ExtractionError(RuntimeError):
    pass


def build_system_prompt(on: date) -> str:
    tmpl = PROMPT_PATH.read_text(encoding="utf-8")
    return (tmpl.replace("{{TODAY}}", on.isoformat())
                .replace("{{WEEKDAY}}", WEEKDAYS[on.weekday()])
                .replace("{{SCHEMA}}", json_schema_for_prompt()))


def _parse(raw: str) -> VisitEntry:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)  # tolerate fenced output
    return VisitEntry.model_validate(json.loads(raw))


def extract(text: str, on: date | None = None,
            generate: Callable[[str, str], str] | None = None,
            retries: int = 1) -> VisitEntry:
    """`generate` is injectable for tests; defaults to llm.generate_json."""
    on = on or _today()
    generate = generate or llm.generate_json
    system = build_system_prompt(on)
    user = f"Input: {text.strip()}\nOutput:"
    last_err: Exception | None = None
    for _ in range(retries + 1):
        raw = generate(system, user)
        try:
            return _parse(raw)
        except (json.JSONDecodeError, ValidationError) as e:
            last_err = e
            user = (f"Input: {text.strip()}\n"
                    f"Your previous output was invalid ({type(e).__name__}: {str(e)[:300]}). "
                    f"Return only valid JSON for the schema.\nOutput:")
    raise ExtractionError(str(last_err))
