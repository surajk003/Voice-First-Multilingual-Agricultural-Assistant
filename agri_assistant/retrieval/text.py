"""Tokenisation helpers that keep Devanagari combining marks intact."""
from __future__ import annotations

import re

_TOKEN = re.compile(r"[^\s.,;:!?\"'()\[\]{}।|/\\\-–—]+")

STOPWORDS = {
    "en": {"the", "a", "an", "is", "are", "of", "to", "in", "for", "and", "or", "my", "what", "how", "why", "do", "does", "i", "me", "on", "can", "should", "it", "this", "that", "with", "at", "today", "now"},
    "hi": {"का", "की", "के", "है", "हैं", "में", "से", "को", "और", "या", "क्या", "क्यों", "कैसे", "मेरे", "मेरी", "मेरा", "पर", "यह", "वह", "रहे", "रही", "रहा", "कि", "तो", "आज", "हो", "कर", "करें", "ने", "लिए", "कितना", "कितनी"},
    "mr": {"चा", "ची", "चे", "आहे", "आहेत", "मध्ये", "ला", "आणि", "किंवा", "काय", "का", "कसे", "माझ्या", "माझी", "माझा", "वर", "हे", "ते", "आज", "करावे", "साठी", "किती", "झाली", "झाले", "होत", "आहे."},
}
ALL_STOP = set().union(*STOPWORDS.values())


def tokens(text: str) -> list[str]:
    return _TOKEN.findall(text.lower())


def content_tokens(text: str) -> list[str]:
    return [t for t in tokens(text) if t not in ALL_STOP and len(t) > 1]


def char_ngrams(token: str, n: int = 3) -> list[str]:
    t = f"^{token}$"
    return [t[i : i + n] for i in range(max(1, len(t) - n + 1))]
