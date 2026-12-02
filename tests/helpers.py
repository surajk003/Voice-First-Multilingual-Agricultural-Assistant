"""Test helpers: synthetic WAV fixtures and signed WhatsApp payloads."""
from __future__ import annotations

import array
import hashlib
import hmac
import json
import math
from pathlib import Path

from agri_assistant.speech.audio import write_wav


def make_wav(path: Path, seconds: float = 2.0, amp: int = 8000, noise_only: bool = False) -> None:
    """Synthetic tone 'speech' (SYNTHETIC test audio, not real speech)."""
    rate = 16000
    n = int(seconds * rate)
    if noise_only:
        import random

        rnd = random.Random(0)
        data = array.array("h", (rnd.randint(-30, 30) for _ in range(n)))
    else:
        data = array.array("h", (int(amp * math.sin(2 * math.pi * 300 * i / rate)) for i in range(n)))
    write_wav(path, data, rate)


def sign(body: bytes, secret: str) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def wa_payload(msg_id: str, sender: str, *, text: str | None = None, media_id: str | None = None, button: str | None = None) -> bytes:
    if text is not None:
        m = {"id": msg_id, "from": sender, "type": "text", "text": {"body": text}}
    elif media_id is not None:
        m = {"id": msg_id, "from": sender, "type": "audio", "audio": {"id": media_id}}
    else:
        m = {"id": msg_id, "from": sender, "type": "interactive", "interactive": {"button_reply": {"id": button}}}
    return json.dumps({"entry": [{"changes": [{"value": {"messages": [m]}}]}]}).encode()
