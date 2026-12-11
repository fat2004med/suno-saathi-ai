"""Rule-based intent detection for Urdu, Roman Urdu and English.

Used both online (before calling the LLM) and as the offline command set. The
same rules are mirrored in the Android app (src/utils/intent.ts) so that basic
commands work without the backend.
"""
from __future__ import annotations

import ast
import operator
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta

WEEKDAYS = {
    "monday": 0, "peer": 0, "pir": 0, "tuesday": 1, "mangal": 1, "wednesday": 2, "budh": 2, "bud": 2,
    "thursday": 3, "jumerat": 3, "jumeraat": 3, "friday": 4, "juma": 4, "jumma": 4, "saturday": 5, "hafta": 5,
    "haftay": 5, "sunday": 6, "itwar": 6, "itwaar": 6,
}
NAV_TARGETS = {
    "voice_studio": ["voice studio", "وائس اسٹوڈیو"],
    "apno_se_baat": ["apno se baat", "apnon se baat", "memories", "yaadein", "یادیں", "اپنوں سے بات"],
    "reminders": ["reminders", "reminder list", "tasks", "task manager", "kaam"],
    "settings": ["settings", "setting", "سیٹنگ"],
    "privacy": ["privacy", "پرائیویسی"],
    "history": ["history", "conversation history", "purani baatein"],
    "assistant": ["assistant", "chat"],
}


@dataclass
class Intent:
    name: str  # create_reminder | list_reminders | time | date | calculate | create_note | navigate | chat
    data: dict = field(default_factory=dict)
    needs_confirmation: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


# ------------------------------------------------------------------ helpers
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.Mod: operator.mod, ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}


def safe_eval(expr: str) -> float:
    node = ast.parse(expr, mode="eval").body

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            left, right = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(right) > 100:
                raise ValueError("exponent too large")
            return _OPS[type(n.op)](left, right)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        raise ValueError("unsupported expression")

    return ev(node)


def _extract_math(text: str) -> str | None:
    t = text.lower()
    for a, b in [("×", "*"), ("÷", "/"), (" x ", " * "), ("multiplied by", "*"), ("times", "*"), ("guna", "*"),
                 ("divided by", "/"), ("taqseem", "/"), ("plus", "+"), ("jama", "+"), ("minus", "-"),
                 ("manfi", "-"), ("percent of", "/100*")]:
        t = t.replace(a, b)
    m = re.findall(r"[\d\.\s\+\-\*/%\(\)]+", t)
    cands = [c.strip() for c in m if re.search(r"\d", c) and re.search(r"[\+\-\*/%]", c)]
    if not cands:
        return None
    return max(cands, key=len)


_TIME_RE = re.compile(
    r"(?<!\d)(\d{1,2})(?:[:\.](\d{2}))?\s*(am|pm|a\.m\.|p\.m\.|baje|bajay|bjy|bje|o'?clock|بجے)?", re.IGNORECASE
)
_REL_RE = re.compile(
    r"(\d+)\s*(minute|minutes|mins|min|minat|mint|ghante|ghanta|ghantay|hours|hour|hrs|din|days|day)\s*(baad|bad|later|mein|me|بعد)?",
    re.IGNORECASE,
)


def parse_reminder(text: str, now: datetime) -> dict:
    t = text.lower()
    ambiguous = False
    notes: list[str] = []
    due: datetime | None = None

    rel = _REL_RE.search(t)
    if rel and (rel.group(3) or re.search(r"\bin\s+\d+", t)):
        n = int(rel.group(1))
        unit = rel.group(2)
        if unit.startswith(("min", "mint", "minat")):
            due = now + timedelta(minutes=n)
        elif unit.startswith(("ghant", "hour", "hr")):
            due = now + timedelta(hours=n)
        else:
            due = (now + timedelta(days=n)).replace(hour=9, minute=0, second=0, microsecond=0)
            ambiguous = True
    if due is None:
        day_offset = 0
        if re.search(r"\b(parson|parsoon|day after tomorrow)\b|پرسوں", t):
            day_offset = 2
        elif re.search(r"\b(kal|tomorrow|kl)\b|کل", t):
            day_offset = 1
        base = now + timedelta(days=day_offset)
        for name, wd in WEEKDAYS.items():
            if re.search(rf"\b{name}\b", t):
                delta = (wd - now.weekday()) % 7 or 7
                base = now + timedelta(days=delta)
                break
        hour, minute = 9, 0
        tm = None
        for m in _TIME_RE.finditer(t):
            num = int(m.group(1))
            suffix = (m.group(3) or "").lower()
            # skip numbers that are clearly not times (e.g. "2 hours", dates)
            if not suffix and not re.search(r"\b(at|pe|par|ko)\s*$", t[: m.start()]) and not re.search(
                r"(subah|sobah|morning|shaam|sham|evening|raat|night|dopahar|afternoon|baje)", t
            ):
                continue
            if 0 <= num <= 23:
                tm = m
                break
        if tm:
            hour = int(tm.group(1))
            minute = int(tm.group(2) or 0)
            suffix = (tm.group(3) or "").lower().replace(".", "")
            if suffix == "pm" and hour < 12:
                hour += 12
            elif suffix == "am" and hour == 12:
                hour = 0
            elif suffix not in ("am", "pm") and hour <= 12:
                if re.search(r"\b(subah|sobah|morning|fajr)\b|صبح", t):
                    hour = 0 if hour == 12 else hour
                elif re.search(r"\b(dopahar|dopehar|afternoon|noon)\b|دوپہر", t):
                    hour = hour if hour == 12 else hour + 12 if hour < 6 else hour
                elif re.search(r"\b(shaam|sham|evening|raat|night|maghrib|isha)\b|شام|رات", t):
                    hour = hour + 12 if hour < 12 else hour
                    if hour == 24:
                        hour = 0
                else:
                    ambiguous = True
                    notes.append("AM/PM was not specified")
                    if 1 <= hour <= 6:
                        hour += 12  # "5 baje" usually means 5 PM
        else:
            ambiguous = True
            notes.append("No time was given; 9:00 was assumed")
        due = base.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if due <= now and day_offset == 0:
            due += timedelta(days=1)
            notes.append("That time has passed today, so tomorrow was used")

    recurrence = "none"
    if re.search(r"(har roz|rozana|roz|daily|every day|everyday|روزانہ|ہر روز)", t):
        recurrence = "daily"
    elif re.search(r"(har hafte|har haftay|weekly|every week|ہر ہفتے)", t):
        recurrence = "weekly"
    elif re.search(r"(har mahine|monthly|every month|ہر مہینے)", t):
        recurrence = "monthly"

    title = _reminder_title(text)
    return {
        "title": title,
        "due_at": due.replace(second=0, microsecond=0).isoformat(timespec="minutes"),
        "recurrence": recurrence,
        "ambiguous": ambiguous,
        "notes": notes,
    }


_STRIP = [
    r"remind me (to|about)?", r"set (a )?reminder( for| to)?", r"reminder (set )?(karo|kar do|dena|de dena|lagao|laga do)",
    r"ka reminder( dena| de dena| set karo| lagao)?", r"ki reminder", r"yaad (dilana|dila dena|dilao|karwana)",
    r"mujhe", r"mujhay", r"please", r"plz", r"\b(aaj|kal|parson|today|tomorrow)\b", r"\b(subah|shaam|sham|raat|dopahar|morning|evening|night|afternoon)\b",
    r"\d{1,2}([:\.]\d{2})?\s*(am|pm|baje|bajay|o'?clock)?", r"\b(at|pe|par|ko|ke|ki|ka|baje|bajay)\b",
    r"\b(har roz|rozana|daily|every day|weekly|every week|monthly|every month)\b", r"\b(minute|minutes|mins|ghante|hours?|baad|later|in)\b",
    r"\breminder\b", r"\bdena\b", r"\bkarne\b", r"\bkarna\b", "یاد دلانا", "یاد دلا دینا", "ریمائنڈر",
]


def _reminder_title(text: str) -> str:
    t = text
    for p in _STRIP:
        t = re.sub(p, " ", t, flags=re.IGNORECASE)
    t = re.sub(r"[\s\.,!?،۔]+", " ", t).strip(" -")
    if len(t) < 2:
        return "Reminder"
    # keep "karna" semantics: "assignment submit" -> "Assignment submit"
    return t[:1].upper() + t[1:120]


def detect_intent(text: str, now: datetime | None = None) -> Intent:
    now = now or datetime.now()
    t = text.lower().strip()

    if re.search(r"(remind|reminder|yaad dila|یاد دلا|ریمائنڈر)", t) and not re.search(
        r"(show|list|dikhao|dekhao|batao|kitne|mere reminders|my reminders)", t
    ):
        data = parse_reminder(text, now)
        return Intent("create_reminder", data, needs_confirmation=True)
    if re.search(r"(show|list|dikhao|batao|mere|my).*(reminders|tasks)|(reminders|tasks).*(dikhao|batao|show)", t):
        return Intent("list_reminders")
    if re.search(r"(schedule|aaj ka plan|aaj kya karna)", t):
        return Intent("list_reminders", {"scope": "today"})
    if re.search(r"(note (karo|kar lo|likho|save)|note:|save (a )?note|likh lo|نوٹ)", t):
        content = re.sub(r"^(please\s+)?(note( karo| kar lo| likho| save karo)?:?|save (a )?note:?|likh lo:?)\s*", "", text.strip(), flags=re.I)
        content = re.sub(r"\s*(note (karo|kar lo|likho)|likh lo)\s*$", "", content, flags=re.I).strip()
        return Intent("create_note", {"content": content or text.strip()}, needs_confirmation=False)
    if re.search(r"\b(time|waqt|kitne baje|ٹائم|وقت)\b", t) and re.search(r"(kya|what|batao|hai|کیا)", t):
        return Intent("time", {"now": now.strftime("%I:%M %p")})
    if re.search(r"\b(date|tareekh|tarikh|aaj kya din|which day|what day|تاریخ)\b", t):
        return Intent("date", {"today": now.strftime("%A, %d %B %Y")})
    expr = _extract_math(t)
    if expr and (re.search(r"(calculate|calc|hisab|kitna|kitne|what is|=|\?)", t) or re.fullmatch(r"[\d\.\s\+\-\*/%\(\)]+", t)):
        try:
            val = safe_eval(expr)
            val = int(val) if float(val).is_integer() else round(val, 6)
            return Intent("calculate", {"expression": expr, "result": val})
        except Exception:  # noqa: BLE001
            pass
    if re.search(r"(open|kholo|khol do|chalo|go to|le chalo|کھولو)", t):
        for target, kws in NAV_TARGETS.items():
            if any(k in t for k in kws):
                return Intent("navigate", {"target": target})
    return Intent("chat")
