"""Lightweight language detection for Urdu (Arabic script), Roman Urdu, Punjabi
and English. No model download required."""
from __future__ import annotations

import re

_ROMAN_URDU_WORDS = {
    "hai", "hain", "hoon", "hun", "mein", "main", "mujhe", "mujh", "mera", "meri", "mere", "aap", "ap", "tum",
    "kya", "kyun", "kaise", "kesay", "kaisay", "nahi", "nahin", "acha", "achha", "theek", "thik", "batao", "bataen",
    "karo", "karna", "kar", "dena", "do", "kal", "aaj", "subah", "shaam", "raat", "baje", "bohat", "bahut", "bohot",
    "dil", "udaas", "pareshan", "khush", "shukriya", "assalam", "alaikum", "walaikum", "salam", "yaar", "bhai",
    "behn", "ammi", "abbu", "mama", "baba", "ke", "ka", "ki", "ko", "se", "par", "pe", "wala", "wali", "jee", "ji",
    "haan", "han", "nai", "sab", "kuch", "koi", "abhi", "phir", "lekin", "magar", "aur", "ya", "samjhao", "sunao",
    "yaad", "dilao", "liye", "kab", "kahan", "kaun", "kitna", "kitne", "zaroor", "bilkul", "thori", "thora",
}
_URDU_RE = re.compile(r"[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")
_GURMUKHI_RE = re.compile(r"[਀-੿]")
_WORD_RE = re.compile(r"[a-zA-Z']+")


def detect_language(text: str) -> str:
    """Return 'ur', 'roman_ur', 'pa' or 'en'."""
    if not text or not text.strip():
        return "en"
    if _GURMUKHI_RE.search(text):
        return "pa"
    urdu_chars = len(_URDU_RE.findall(text))
    if urdu_chars >= max(2, 0.3 * len(re.sub(r"\s", "", text))):
        return "ur"
    words = [w.lower() for w in _WORD_RE.findall(text)]
    if not words:
        return "ur" if urdu_chars else "en"
    hits = sum(1 for w in words if w in _ROMAN_URDU_WORDS)
    if hits >= 2 or (len(words) <= 3 and hits >= 1):
        return "roman_ur"
    return "en"


LANGUAGE_NAMES = {
    "ur": "Urdu (Arabic/Nastaliq script)",
    "roman_ur": "Roman Urdu (Urdu written in Latin letters)",
    "en": "English",
    "pa": "Punjabi",
}


def resolve_reply_language(detected: str, preferred: str) -> str:
    """Reply in the language the user is speaking; fall back to the preference."""
    if detected in ("ur", "roman_ur", "pa"):
        return detected
    if detected == "en" and preferred in ("ur", "roman_ur", "pa"):
        # User explicitly wrote English: answer in English unless they asked otherwise
        return "en"
    return preferred or "en"
