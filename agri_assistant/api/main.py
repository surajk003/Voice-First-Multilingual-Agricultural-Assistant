"""FastAPI app: WhatsApp webhook, simple ask/voice endpoints for the web demo, admin API (RBAC), metrics."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request, Response, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from agri_assistant import admin
from agri_assistant.channel.store import Store
from agri_assistant.channel.whatsapp import (
    ChannelService,
    CloudClient,
    MockClient,
    WhatsAppClient,
    parse_webhook,
    verify_signature,
)
from agri_assistant.config import Settings
from agri_assistant.pipeline import Pipeline
from agri_assistant.speech.audio import ffmpeg_exe, to_wav16k


class AskIn(BaseModel):
    text: str
    state: str | None = None
    language: str = "hi"


class FeedbackIn(BaseModel):
    interaction_id: int
    value: int  # +1 / -1


class UploadIn(BaseModel):
    name: str
    content: str
    meta: dict[str, str]


class ApprovalIn(BaseModel):
    status: str


class ReviewIn(BaseModel):
    corrected_answer: str | None = None
    promote_expected_action: str | None = None  # ANSWER | REFUSE | ASK_TO_REPEAT


def create_app(settings: Settings | None = None, pipeline: Pipeline | None = None, client: WhatsAppClient | None = None) -> FastAPI:
    s = settings or Settings()
    pipe = pipeline or Pipeline(s)
    store: Store = pipe.store
    if client is None:
        if s.whatsapp_mode == "cloud":  # pragma: no cover
            client = CloudClient(os.environ["WHATSAPP_ACCESS_TOKEN"], os.environ["WHATSAPP_PHONE_NUMBER_ID"])
        else:
            client = MockClient()
    channel = ChannelService(s, pipe, store, client)
    tokens = admin.parse_tokens(s.admin_tokens)

    app = FastAPI(title="Voice-First Multilingual Agricultural Assistant", version="0.1.0")
    app.state.pipeline, app.state.channel, app.state.client = pipe, channel, client

    def role_for(permission: str):  # type: ignore[no-untyped-def]
        def dep(x_admin_token: str | None = Header(default=None)) -> str:
            role = tokens.get(x_admin_token or "")
            if role is None:
                raise HTTPException(401, "missing or invalid X-Admin-Token")
            if not admin.allowed(role, permission):
                raise HTTPException(403, f"role '{role}' lacks permission '{permission}'")
            return role

        return dep

    @app.get("/healthz")
    def healthz() -> dict[str, Any]:
        return {"ok": True, "chunks": len(pipe.vstore.chunks()), "allowed_approval": list(s.allowed_approval),
                "mock_components": {"asr": pipe.asr.name, "llm": pipe.llm.name, "tts": pipe.tts.name, "embedder": pipe.embedder.name}}

    # ---- WhatsApp ----
    @app.get("/webhook")
    def verify(request: Request) -> Response:
        q = request.query_params
        if q.get("hub.mode") == "subscribe" and q.get("hub.verify_token") == s.whatsapp_verify_token:
            return PlainTextResponse(q.get("hub.challenge", ""))
        raise HTTPException(403, "verification failed")

    @app.post("/webhook")
    async def webhook(request: Request, bg: BackgroundTasks, x_hub_signature_256: str | None = Header(default=None)) -> dict[str, str]:
        body = await request.body()
        if not verify_signature(body, x_hub_signature_256, s.whatsapp_app_secret):
            raise HTTPException(403, "bad signature")
        msgs, statuses = parse_webhook(json.loads(body))
        channel.handle_statuses(statuses)
        for m in msgs:
            bg.add_task(channel.process, m)  # reply asynchronously; ack WhatsApp immediately
        return {"status": "ok"}

    # ---- web demo / app ----
    @app.post("/api/ask")
    def ask(body: AskIn) -> dict[str, Any]:
        r = pipe.handle_text(body.text, session_lang=body.language, farmer_state=body.state, channel="web", synthesize=False)
        return {"action": r.decision.action.value, "reason": r.decision.reason, "answer": r.answer_text, "language": r.language,
                "sources": r.citations, "interaction_id": r.interaction_id, "timings_ms": r.timings_ms,
                "intent": r.understanding.intent.value if r.understanding else None}

    @app.post("/api/voice")
    async def voice(file: UploadFile, language: str = "hi") -> dict[str, Any]:
        with tempfile.TemporaryDirectory() as td:
            raw = Path(td) / "in.bin"
            raw.write_bytes(await file.read())
            wav = Path(td) / "in.wav"
            if ffmpeg_exe():
                to_wav16k(raw, wav)
            else:
                wav.write_bytes(raw.read_bytes())
            r = pipe.handle_audio(str(wav), session_lang=language, channel="web")
            return {"action": r.decision.action.value, "reason": r.decision.reason, "transcript": r.transcript.text if r.transcript else "",
                    "answer": r.answer_text, "audio_seconds": r.audio_seconds, "timings_ms": r.timings_ms}

    @app.post("/api/feedback")
    def feedback(body: FeedbackIn) -> dict[str, str]:
        if body.value not in (-1, 1):
            raise HTTPException(422, "value must be +1 or -1")
        store.set_feedback(body.interaction_id, body.value)
        return {"status": "ok"}

    # ---- admin (RBAC) ----
    @app.get("/admin/documents")
    def docs(_: str = Depends(role_for("docs:read"))) -> list[dict[str, Any]]:
        return admin.list_documents()

    @app.post("/admin/documents")
    def upload(body: UploadIn, _: str = Depends(role_for("docs:write"))) -> dict[str, str]:
        try:
            return {"file": admin.upload_document(body.name, body.content, body.meta), "approval_status": "pending"}
        except ValueError as e:
            raise HTTPException(422, str(e)) from e

    @app.post("/admin/documents/{name}/approval")
    def approval(name: str, body: ApprovalIn, _: str = Depends(role_for("docs:write"))) -> dict[str, str]:
        try:
            admin.set_approval(name, body.status)
        except (FileNotFoundError, ValueError) as e:
            raise HTTPException(404 if isinstance(e, FileNotFoundError) else 422, str(e)) from e
        pipe.reload_kb()  # only approved content becomes retrievable
        return {"file": name, "approval_status": body.status}

    @app.get("/admin/glossary")
    def glossary(_: str = Depends(role_for("docs:read"))) -> dict[str, Any]:
        return admin.get_glossary()

    @app.post("/admin/glossary")
    def glossary_add(term: dict[str, Any], _: str = Depends(role_for("glossary:write"))) -> dict[str, str]:
        try:
            admin.add_glossary_term(term)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        pipe.reload_glossary()
        return {"status": "ok"}

    @app.get("/admin/interactions")
    def interactions(review_status: str | None = None, _: str = Depends(role_for("metrics"))) -> list[dict[str, Any]]:
        return [{c.name: getattr(r, c.name) for c in r.__table__.columns} for r in store.list_interactions(review_status or None)]

    @app.post("/admin/interactions/{iid}/review")
    def review(iid: int, body: ReviewIn, _: str = Depends(role_for("review"))) -> dict[str, Any]:
        store.set_review(iid, body.corrected_answer)
        item = None
        if body.promote_expected_action:
            item = admin.promote_to_eval(store, iid, body.promote_expected_action, body.corrected_answer or "")
        return {"status": "reviewed", "promoted": item}

    @app.get("/admin/summary")
    def summary(_: str = Depends(role_for("metrics"))) -> dict[str, Any]:
        return admin.usage_summary(store)

    @app.get("/admin/eval-results")
    def eval_results(_: str = Depends(role_for("metrics"))) -> dict[str, Any]:
        f = admin.ROOT / "eval" / "results.json"
        if not f.exists():
            raise HTTPException(404, "no eval results yet: python -m agri_assistant.evaluation.run_eval")
        return json.loads(f.read_text(encoding="utf-8"))  # type: ignore[no-any-return]

    @app.delete("/admin/users/{phone_hash}")
    def delete_user(phone_hash: str, _: str = Depends(role_for("users:delete"))) -> dict[str, str]:
        store.delete_user(phone_hash)
        return {"status": "deleted"}

    @app.get("/metrics")
    def metrics() -> PlainTextResponse:
        return PlainTextResponse(admin.prometheus_text(store))

    return app


def app_factory() -> FastAPI:  # for `uvicorn agri_assistant.api.main:app_factory --factory`
    from agri_assistant.logging_conf import setup_logging

    setup_logging()
    return create_app()
