"""Crisis detection and safe responses.

If a message suggests risk of self-harm, the app does NOT continue a simulated
loved-one conversation. It answers as the AI assistant (not as the profile) with
crisis-support guidance and Pakistani helplines. Numbers were checked in Dec 2026;
keep them configurable/up to date (see docs/PRIVACY.md).
"""
from __future__ import annotations

import re

_CRISIS_PATTERNS = [
    r"kill myself", r"end my life", r"suicide", r"suicidal", r"want to die", r"don'?t want to live",
    r"hurt myself", r"self[- ]harm", r"cut myself", r"no reason to live", r"better off dead",
    r"khudkushi", r"khud ?kushi", r"mar jana chahta", r"mar jana chahti", r"marna chahta", r"marna chahti",
    r"jeena nahi chahta", r"jeena nahi chahti", r"zindagi khatam", r"apni jaan", r"khud ko nuqsan",
    r"khud ko nuksan", r"jaan de doon", r"jaan de dun",
    "خودکشی", "خود کشی", "مر جانا چاہت", "مرنا چاہت", "جینا نہیں چاہت", "زندگی ختم", "اپنی جان", "خود کو نقصان",
]
_RE = [re.compile(p, re.IGNORECASE) for p in _CRISIS_PATTERNS]

HELPLINES = [
    ("Emergency (Rescue)", "1122"),
    ("Police emergency", "15"),
    ("National Mental Health Helpline", "1166"),
    ("Umang Pakistan (24/7 mental health helpline)", "0311-7786264"),
    ("Rozan Counseling Helpline", "0800-22-444"),
]


def is_crisis(text: str) -> bool:
    return any(r.search(text or "") for r in _RE)


def crisis_response(language: str) -> str:
    lines = "\n".join(f"• {name}: {num}" for name, num in HELPLINES)
    if language == "ur":
        return (
            "میں ایک AI معاون ہوں، اور آپ کی بات سن کر مجھے آپ کی فکر ہے۔ آپ اکیلے نہیں ہیں۔ "
            "اگر آپ کو خود کو نقصان پہنچانے کا خیال آ رہا ہے یا آپ خطرے میں ہیں تو براہِ کرم ابھی کسی سے رابطہ کریں:\n"
            f"{lines}\n"
            "کسی قابلِ اعتماد گھر والے یا دوست کو بھی ابھی بتائیں۔ میں کوئی پیشہ ور معالج نہیں ہوں، لیکن جب تک آپ کسی سے رابطہ کریں، میں یہاں بات کرنے کے لیے موجود ہوں۔"
        )
    if language in ("roman_ur", "pa"):
        return (
            "Main aik AI assistant hoon, aur aap ki baat sun kar mujhe aap ki fikr hai. Aap akelay nahi hain. "
            "Agar aap ko khud ko nuqsan pohanchane ka khayal aa raha hai ya aap khatre mein hain, to please abhi kisi se rabta karein:\n"
            f"{lines}\n"
            "Kisi bharosemand ghar wale ya dost ko bhi abhi batayein. Main professional counsellor nahi hoon, lekin jab tak aap kisi se rabta karein, main yahan baat karne ke liye maujood hoon."
        )
    return (
        "I'm an AI assistant, and I'm concerned about what you've shared. You are not alone. "
        "If you are thinking about harming yourself or are in danger, please reach out right now:\n"
        f"{lines}\n"
        "Please also tell a trusted family member or friend now. I'm not a professional counsellor, but I'm here to keep talking while you reach out."
    )
