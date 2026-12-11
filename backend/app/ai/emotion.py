"""Conversational signal detection (text only).

This is deliberately conservative: it reports *signals* with a confidence and
never claims certainty about how the user feels. It can be disabled per user.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_SIGNALS: dict[str, list[str]] = {
    "sadness": [
        "sad", "unhappy", "crying", "cry", "depressed", "heartbroken", "miss her", "miss him", "miss you",
        "udaas", "udas", "dukhi", "dukh", "ro raha", "ro rahi", "rona", "dil toot", "dil bhari", "yaad aa",
        "اداس", "دکھ", "رو رہا", "رو رہی", "دل ٹوٹ", "یاد آ",
    ],
    "stress": [
        "stress", "stressed", "anxious", "anxiety", "pressure", "overwhelmed", "exam", "deadline", "worried",
        "pareshan", "pareshaan", "tension", "fikar", "fikr", "ghabrahat", "dabao",
        "پریشان", "ٹینشن", "فکر", "گھبراہٹ",
    ],
    "loneliness": [
        "lonely", "alone", "no one", "nobody", "isolated", "akela", "akeli", "tanha", "tanhai", "koi nahi",
        "اکیلا", "اکیلی", "تنہا", "تنہائی", "کوئی نہیں",
    ],
    "happiness": [
        "happy", "great news", "excited", "passed", "got the job", "glad", "khush", "khushi", "mubarak", "kamyab",
        "pass ho", "maza", "خوش", "خوشی", "مبارک", "کامیاب",
    ],
    "frustration": [
        "angry", "frustrated", "annoyed", "fed up", "hate this", "ghussa", "gussa", "tang aa", "bezaar", "chir",
        "غصہ", "تنگ آ", "بیزار",
    ],
    "confusion": [
        "confused", "don't understand", "dont understand", "not sure", "samajh nahi", "samajh nahin", "uljhan",
        "kya karun", "kya karoon", "سمجھ نہیں", "الجھن", "کیا کروں",
    ],
    "encouragement": [
        "can't do", "cant do", "give up", "motivate", "hopeless", "himmat", "hosla", "nahi kar sakta",
        "nahi kar sakti", "ہمت", "حوصلہ", "نہیں کر سکتا", "نہیں کر سکتی",
    ],
}

TONE_GUIDANCE = {
    "sadness": "The user may be feeling sad. Respond gently, acknowledge their feelings without judgment, and offer supportive conversation.",
    "stress": "The user may be stressed. Use calm language and, if helpful, break the problem into small manageable steps.",
    "loneliness": "The user may be feeling lonely. Be warm and present; gently encourage connection with people they trust.",
    "happiness": "The user seems happy. Respond positively and share in their joy.",
    "frustration": "The user may be frustrated. Stay calm, validate the frustration and focus on practical help.",
    "confusion": "The user may be confused. Explain simply, step by step, and check understanding.",
    "encouragement": "The user may need encouragement. Be sincere and encouraging, highlight small achievable steps.",
    "neutral": "Respond naturally and warmly.",
}


@dataclass
class EmotionSignal:
    label: str
    confidence: float
    matched: list[str]


def detect_signals(text: str) -> EmotionSignal:
    t = " " + text.lower() + " "
    best = ("neutral", 0, [])
    for label, kws in _SIGNALS.items():
        hits = [k for k in kws if (re.search(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", t) if k.isascii() else k in t)]
        if len(hits) > best[1]:
            best = (label, len(hits), hits)
    label, n, hits = best
    conf = 0.0 if n == 0 else min(0.4 + 0.2 * n, 0.85)  # never "certain"
    return EmotionSignal(label=label, confidence=round(conf, 2), matched=hits)
