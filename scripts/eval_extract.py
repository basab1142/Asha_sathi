"""Score extraction on tests/samples/cases.jsonl (calls the real LLM — needs an API key).

    python scripts/eval_extract.py
    python scripts/eval_extract.py --cases tests/samples/my_cases.jsonl

Each case lists only the fields we care about. Special key `has_danger_sign` (bool) checks
whether danger_signs_mentioned is non-empty. Free tiers are rate-limited: there's a small sleep.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from asha_sathi.extract import ExtractionError, extract  # noqa: E402


def check(entry, expected: dict) -> tuple[dict[str, bool], dict]:
    got = json.loads(entry.model_dump_json())
    res = {}
    for k, v in expected.items():
        if k == "has_danger_sign":
            res[k] = bool(got["danger_signs_mentioned"]) == v
        else:
            res[k] = got.get(k) == v
    return res, got


def _got_for(got: dict, k: str):
    if k == "has_danger_sign":
        return bool(got.get("danger_signs_mentioned"))
    return got.get(k)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--cases", default="tests/samples/cases.jsonl")
    p.add_argument("--sleep", type=float, default=4.0)
    p.add_argument("--retry-on-503", type=int, default=3)
    a = p.parse_args()

    total = ok = 0
    for line in Path(a.cases).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        case = json.loads(line)
        got: dict = {}
        res: dict[str, bool] = {}
        for attempt in range(a.retry_on_503 + 1):
            try:
                e = extract(case["input"], on=date.fromisoformat(case["today"]))
                res, got = check(e, case["expected"])
                break
            except ExtractionError as err:
                res = {k: False for k in case["expected"]}
                print(f"  ! extraction failed: {err}")
                break
            except Exception as err:
                msg = str(err)
                if "503" in msg or "UNAVAILABLE" in msg or "429" in msg:
                    wait = 10 * (attempt + 1)
                    print(f"  ~ transient ({type(err).__name__}); backoff {wait}s")
                    time.sleep(wait)
                    continue
                res = {k: False for k in case["expected"]}
                print(f"  ! error: {type(err).__name__}: {msg[:200]}")
                break
        total += len(res)
        ok += sum(res.values())
        bad = [k for k, v in res.items() if not v]
        mark = "✅" if not bad else "❌"
        line_out = f"{mark} {case['input'][:40]}"
        if bad:
            diffs = [f"{k}: want={case['expected'][k]!r} got={_got_for(got, k)!r}" for k in bad]
            line_out += "  wrong: " + " | ".join(diffs)
        print(line_out)
        time.sleep(a.sleep)
    print(f"\nField accuracy: {ok}/{total} = {ok / max(total, 1):.0%}")


if __name__ == "__main__":
    main()
