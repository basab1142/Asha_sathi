"""Everything she reads. Keep it short, simple Bengali."""
from __future__ import annotations

from datetime import date

from .schemas import VisitEntry, VisitType

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
BN_MONTHS = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই",
             "আগস্ট", "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"]
VISIT_BN = {
    VisitType.ANC: "গর্ভবতী (ANC)",
    VisitType.PNC: "প্রসূতি (PNC)",
    VisitType.HBNC: "নবজাতক (HBNC)",
    VisitType.IMMUNISATION: "টিকা",
    VisitType.FAMILY_PLANNING: "পরিবার পরিকল্পনা",
    VisitType.OTHER: "অন্যান্য",
}
# Fixed safety line. Do not make the bot give medical judgement — see CLAUDE.md.
REFER_LINE = "⚠️ সমস্যার কথা লেখা হল। ANM দিদি / স্বাস্থ্যকেন্দ্রে জানান।"

HELP_TEXT = (
    "নমস্কার 🙏\n"
    "🎤 ভিজিটের পর ভয়েস মেসেজ পাঠান — আমি খাতায় লিখে দেব।\n"
    "📅 *আজ* লিখুন — আজকের ভিজিট দেখতে।\n"
    "📒 *খাতা* লিখুন — পুরো খাতা Excel-এ পেতে।\n"
    "🔍 *ইতিহাস <নাম>* লিখুন — পুরনো ভিজিট দেখতে।\n"
    "🗑️ *মুছে দাও* লিখুন — শেষ এন্ট্রি মুছতে।"
)

RETRY_MSG = "✏️ ঠিক আছে — পুরো ভিজিটের কথা আবার বলুন। 🎤"
DELETE_OK = "✅ শেষ এন্ট্রি মুছে দেওয়া হল — {name}"
DELETE_EMPTY = "কিছু মুছতে নেই।"
RATE_LIMIT_MSG = "🙏 একটু পরে আবার পাঠান — আমি একটু ব্যস্ত।"
HISTORY_USAGE = "কার ইতিহাস দেখবেন? লিখুন: ইতিহাস <নাম>"
HISTORY_EMPTY = "কোনো এন্ট্রি পাইনি।"


def bn_num(n: int | str) -> str:
    return str(n).translate(BN_DIGITS)


def bn_date(d: date) -> str:
    return f"{bn_num(d.day)} {BN_MONTHS[d.month - 1]}"


def entry_summary(e: VisitEntry) -> str:
    lines = [f"📝 *{e.beneficiary}* — {VISIT_BN[e.visit_type]}",
             f"তারিখ: {bn_date(e.visit_date)}"]
    if e.pregnancy_month:
        lines.append(f"গর্ভের মাস: {bn_num(e.pregnancy_month)}")
    if e.child_age_days is not None:
        lines.append(f"বাচ্চার বয়স: {bn_num(e.child_age_days)} দিন")
    if e.services_given:
        lines.append("দেওয়া হয়েছে: " + ", ".join(e.services_given))
    if e.next_due:
        lines.append(f"পরের ভিজিট: {bn_date(e.next_due)}")
    if e.notes:
        lines.append(f"নোট: {e.notes}")
    if e.danger_signs_mentioned:
        lines.append("সমস্যা: " + ", ".join(e.danger_signs_mentioned))
        lines.append(REFER_LINE)
    if e.missing_info:
        lines.append("❓ বলা হয়নি: " + ", ".join(e.missing_info))
    lines.append("\nঠিক আছে?")
    return "\n".join(lines)


def beneficiary_history(rows: list[dict], query: str) -> str:
    if not rows:
        return HISTORY_EMPTY
    out = [f'📒 "{query}" — {bn_num(len(rows))}টি ভিজিট']
    for r in rows:
        vdate = date.fromisoformat(r["visit_date"])
        vt = VisitType(r["visit_type"])
        out.append(f"• {bn_date(vdate)} — {r['beneficiary']} — {VISIT_BN[vt]}")
        if r.get("services_given"):
            out.append("  দেওয়া হয়েছে: " + ", ".join(r["services_given"]))
        if r.get("next_due"):
            out.append("  পরের: " + bn_date(date.fromisoformat(r["next_due"])))
    return "\n".join(out)


def due_list(rows: list[dict], on: date) -> str:
    if not rows:
        return f"📅 {bn_date(on)} — আজ কোনো ভিজিট বাকি নেই। 🌸"
    out = [f"📅 {bn_date(on)} — আজকের ভিজিট ({bn_num(len(rows))}টি):"]
    for i, r in enumerate(rows, 1):
        due = date.fromisoformat(r["next_due"])
        late = f" (বাকি {bn_num((on - due).days)} দিন)" if due < on else ""
        out.append(f"{bn_num(i)}. {r['beneficiary']} — {VISIT_BN[VisitType(r['visit_type'])]}{late}")
    return "\n".join(out)
