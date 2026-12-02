"""WhatsApp Business Cloud API channel: webhook verification/parsing, media I/O with retries, and the
ChannelService that runs consent -> idempotency -> voice pipeline -> audio reply -> feedback buttons.

The raw phone number only lives in memory while a message is handled; storage uses a salted hash."""
from __future__ import annotations

import hashlib
import hmac
import logging
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import httpx

from agri_assistant import i18n
from agri_assistant.channel.store import Store
from agri_assistant.config import Settings
from agri_assistant.pipeline import Pipeline
from agri_assistant.safety.guardrails import hash_phone
from agri_assistant.speech.audio import ffmpeg_exe, to_opus, to_wav16k
from agri_assistant.types import Action

log = logging.getLogger("agri.channel")
GRAPH = "https://graph.facebook.com/v21.0"


@dataclass
class Incoming:
    id: str
    sender: str
    kind: str  # text | audio | button
    text: str = ""
    media_id: str = ""


def verify_signature(body: bytes, header: str | None, app_secret: str) -> bool:
    """Validate X-Hub-Signature-256 (HMAC-SHA256 of the raw body with the app secret)."""
    if not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.split("=", 1)[1])


def parse_webhook(payload: dict[str, Any]) -> tuple[list[Incoming], list[dict[str, Any]]]:
    """Return (messages, statuses) from a WhatsApp webhook payload."""
    msgs: list[Incoming] = []
    statuses: list[dict[str, Any]] = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            val = change.get("value", {})
            statuses += val.get("statuses", [])
            for m in val.get("messages", []):
                t = m.get("type")
                if t == "text":
                    msgs.append(Incoming(m["id"], m["from"], "text", text=m["text"]["body"]))
                elif t in ("audio", "voice"):
                    msgs.append(Incoming(m["id"], m["from"], "audio", media_id=m["audio"]["id"]))
                elif t == "interactive":
                    br = m["interactive"].get("button_reply", {})
                    msgs.append(Incoming(m["id"], m["from"], "button", text=br.get("id", "")))
    return msgs, statuses


class WhatsAppClient(Protocol):
    def download_media(self, media_id: str) -> bytes: ...
    def send_text(self, to: str, text: str) -> str: ...
    def send_audio(self, to: str, ogg_path: str) -> str: ...
    def send_buttons(self, to: str, text: str, buttons: list[tuple[str, str]]) -> str: ...


class MockClient:
    """Records outbound traffic; media bytes are served from `media` (tests/demo)."""

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []
        self.media: dict[str, bytes] = {}
        self.sidecars: dict[str, dict[str, Any]] = {}  # mock-ASR transcripts per media id
        self._n = 0

    def download_media(self, media_id: str) -> bytes:
        return self.media[media_id]

    def _rec(self, **kw: Any) -> str:
        self._n += 1
        mid = f"wamid.out{self._n}"
        self.sent.append({"id": mid, **kw})
        return mid

    def send_text(self, to: str, text: str) -> str:
        return self._rec(kind="text", to=to, text=text)

    def send_audio(self, to: str, ogg_path: str) -> str:
        return self._rec(kind="audio", to=to, path=ogg_path, size=Path(ogg_path).stat().st_size)

    def send_buttons(self, to: str, text: str, buttons: list[tuple[str, str]]) -> str:
        return self._rec(kind="buttons", to=to, text=text, buttons=buttons)


class CloudClient:  # pragma: no cover - needs real credentials
    def __init__(self, token: str, phone_number_id: str, retries: int = 3):
        self.h = {"Authorization": f"Bearer {token}"}
        self.pid, self.retries = phone_number_id, retries

    def _req(self, method: str, url: str, **kw: Any) -> httpx.Response:
        for attempt in range(self.retries):
            try:
                r = httpx.request(method, url, headers=self.h, timeout=30, **kw)
                if r.status_code in (429, 500, 502, 503, 504) and attempt < self.retries - 1:
                    time.sleep(2**attempt)
                    continue
                r.raise_for_status()
                return r
            except httpx.TransportError:
                if attempt == self.retries - 1:
                    raise
                time.sleep(2**attempt)
        raise RuntimeError("unreachable")

    def download_media(self, media_id: str) -> bytes:
        url = self._req("GET", f"{GRAPH}/{media_id}").json()["url"]
        return self._req("GET", url).content

    def _send(self, body: dict[str, Any]) -> str:
        r = self._req("POST", f"{GRAPH}/{self.pid}/messages", json={"messaging_product": "whatsapp", **body})
        return str(r.json()["messages"][0]["id"])

    def send_text(self, to: str, text: str) -> str:
        return self._send({"to": to, "type": "text", "text": {"body": text}})

    def send_audio(self, to: str, ogg_path: str) -> str:
        with open(ogg_path, "rb") as f:
            up = self._req("POST", f"{GRAPH}/{self.pid}/media", data={"messaging_product": "whatsapp", "type": "audio/ogg"},
                           files={"file": ("reply.ogg", f, "audio/ogg")})
        return self._send({"to": to, "type": "audio", "audio": {"id": up.json()["id"]}})

    def send_buttons(self, to: str, text: str, buttons: list[tuple[str, str]]) -> str:
        return self._send({"to": to, "type": "interactive", "interactive": {
            "type": "button", "body": {"text": text},
            "action": {"buttons": [{"type": "reply", "reply": {"id": i, "title": t}} for i, t in buttons]}}})


class ChannelService:
    def __init__(self, settings: Settings, pipeline: Pipeline, store: Store, client: WhatsAppClient):
        self.s, self.pipe, self.store, self.client = settings, pipeline, store, client
        self.stats = {"duplicates": 0, "failed_statuses": 0}

    def handle_statuses(self, statuses: list[dict[str, Any]]) -> None:
        for st in statuses:
            if st.get("status") == "failed":
                self.stats["failed_statuses"] += 1
                log.warning("whatsapp delivery failed: %s", st.get("errors"))

    def process(self, msg: Incoming) -> None:
        if not self.store.mark_processed(msg.id):  # idempotency: WhatsApp retries webhooks
            self.stats["duplicates"] += 1
            return
        ph = hash_phone(msg.sender, self.s.phone_hash_salt)
        sess = self.store.get_session(ph)
        lang = sess.language

        if msg.kind == "button":
            self._feedback(msg)
            return
        if not sess.consent:
            self._consent_step(msg, ph, sess.consent_asked, lang)
            return

        if msg.kind == "text":
            res = self.pipe.handle_text(msg.text, session_lang=lang, farmer_state=sess.state, phone_hash=ph, channel="whatsapp")
        else:
            with tempfile.TemporaryDirectory() as td:
                wav = self._prepare_wav(msg, td)
                res = self.pipe.handle_audio(wav, session_lang=lang, farmer_state=sess.state, phone_hash=ph)
        if res.understanding and res.understanding.entities.get("state"):
            self.store.update_session(ph, state=res.understanding.entities["state"])
        if res.decision.action == Action.ANSWER or res.language != lang:
            self.store.update_session(ph, language=res.language)

        reply_id = ""
        if res.audio_path:
            ogg = str(Path(res.audio_path).with_suffix(".ogg"))
            try:
                to_opus(res.audio_path, ogg)
                reply_id = self.client.send_audio(msg.sender, ogg)
            except Exception:  # no ffmpeg / upload failure: still deliver the text so the farmer gets an answer
                log.exception("audio reply failed; sending text only")
        text_id = self.client.send_text(msg.sender, res.answer_text)  # optional text copy (also low-bandwidth fallback)
        if res.interaction_id:
            self.store.update_reply_id(res.interaction_id, reply_id or text_id)
            if res.decision.action == Action.ANSWER:
                self.client.send_buttons(msg.sender, "👍 / 👎", [(f"fb_up:{res.interaction_id}", "👍"), (f"fb_down:{res.interaction_id}", "👎")])

    # ----- helpers -----
    def _prepare_wav(self, msg: Incoming, td: str) -> str:
        raw = self.client.download_media(msg.media_id)
        src, wav = Path(td) / "in.ogg", Path(td) / "in.wav"
        src.write_bytes(raw)
        if ffmpeg_exe():
            to_wav16k(src, wav)
        elif raw[:4] == b"RIFF":  # mock/demo without ffmpeg: media is already WAV
            wav.write_bytes(raw)
        else:
            raise RuntimeError("ffmpeg required to decode OGG/Opus voice notes")
        side = getattr(self.client, "sidecars", {}).get(msg.media_id)
        if side is not None:  # mock ASR needs a transcript sidecar
            import json

            wav.with_suffix(".json").write_text(json.dumps(side, ensure_ascii=False), encoding="utf-8")
        return str(wav)

    def _consent_step(self, msg: Incoming, ph: str, asked: bool, lang: str) -> None:
        if not asked:
            self.store.update_session(ph, consent_asked=True)
            self.client.send_text(msg.sender, "\n\n".join(i18n.msg("consent", lg, h=self.s.retention_audio_hours) for lg in ("hi", "mr")))
            return
        if msg.kind == "text" and i18n.is_consent_yes(msg.text):
            self.store.update_session(ph, consent=True)
            self.client.send_text(msg.sender, i18n.msg("consent_ok", lang))
        else:
            self.client.send_text(msg.sender, i18n.msg("consent_declined", lang))

    def _feedback(self, msg: Incoming) -> None:
        kind, _, iid = msg.text.partition(":")
        if iid.isdigit() and kind in ("fb_up", "fb_down"):
            self.store.set_feedback(int(iid), 1 if kind == "fb_up" else -1)
