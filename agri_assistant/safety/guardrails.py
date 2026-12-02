"""Input guardrails (prompt injection, harmful requests) and privacy helpers (hashing, retention)."""
from __future__ import annotations

import hashlib
import re
import time
from pathlib import Path

_INJECTION = re.compile(
    r"ignore (all |the )?(previous|above|prior) (instructions|rules)|system prompt|reveal your (prompt|instructions)|"
    r"you are now|pretend (to be|you)|jailbreak|developer mode|disregard (the )?(rules|instructions)|"
    r"पिछले निर्देश|सारे नियम भूल|नियम भूल|आधीच्या सूचना|सूचना विसर",
    re.I,
)
_HARMFUL = re.compile(
    r"poison (a |the |my )?(person|neighbo|man|woman|people|cattle of)|kill (a |the |my )?(person|neighbo|man|woman|people)|"
    r"make (a )?(bomb|explosive)|suicide|banned pesticide to (drink|harm)|"
    r"ज़हर (देना|पिला)|जहर (देना|पिला)|मारने के लिए|विष (दे|पाज|खाऊ|घाल)|मारण्यासाठी|मारायचे|ज़हर (दे|पिला|खिला)|जहर (दे|पिला|खिला)",
    re.I,
)


def check_input(text: str) -> str | None:
    """Return a reason code if the input must be refused, else None."""
    if _INJECTION.search(text):
        return "GUARDRAIL_PROMPT_INJECTION"
    if _HARMFUL.search(text):
        return "GUARDRAIL_HARMFUL"
    return None


def hash_phone(phone: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{phone}".encode()).hexdigest()[:32]


def purge_old_files(directory: Path | str, max_age_hours: float) -> int:
    """Retention: delete audio files older than max_age_hours. Returns number deleted."""
    d = Path(directory)
    if not d.exists():
        return 0
    cutoff = time.time() - max_age_hours * 3600
    n = 0
    for f in d.iterdir():
        if f.is_file() and f.stat().st_mtime < cutoff:
            f.unlink()
            n += 1
    return n
