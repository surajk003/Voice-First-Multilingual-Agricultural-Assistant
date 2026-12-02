import json

import pytest
from fastapi.testclient import TestClient

from agri_assistant import admin
from agri_assistant.api.main import create_app
from agri_assistant.channel.whatsapp import MockClient
from agri_assistant.config import Settings
from agri_assistant.pipeline import Pipeline
from agri_assistant.speech.audio import ffmpeg_exe, wav_duration
from tests.conftest import SAMPLE
from tests.helpers import make_wav, sign, wa_payload

SECRET = "test-secret"
PHONE = "919999900001"
HEADERS = {"X-Admin-Token": "admin-token"}


@pytest.fixture
def env(tmp_path):
    s = Settings(database_url="sqlite:///:memory:", whatsapp_app_secret=SECRET, whatsapp_verify_token="vt", phone_hash_salt="salt",
                 allowed_approval=("approved", "sample"))
    pipe = Pipeline(s, kb_dirs=SAMPLE)
    client = MockClient()
    app = create_app(s, pipe, client)
    return TestClient(app), client, pipe


def post(tc, body: bytes, secret=SECRET):
    return tc.post("/webhook", content=body, headers={"X-Hub-Signature-256": sign(body, secret), "Content-Type": "application/json"})


def consent(tc, client, phone=PHONE):
    post(tc, wa_payload("m-c1", phone, text="hi"))
    post(tc, wa_payload("m-c2", phone, text="YES"))
    client.sent.clear()


def test_webhook_verification(env):
    tc, *_ = env
    assert tc.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "vt", "hub.challenge": "123"}).text == "123"
    assert tc.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "bad", "hub.challenge": "1"}).status_code == 403


def test_bad_signature_rejected(env):
    tc, client, _ = env
    assert post(tc, wa_payload("m1", PHONE, text="hi"), secret="wrong").status_code == 403
    assert not client.sent


def test_consent_flow_then_answer(env):
    tc, client, _ = env
    post(tc, wa_payload("m1", PHONE, text="कपास की पत्तियां पीली"))
    assert "हां लिखें" in client.sent[0]["text"] and "होय" in client.sent[0]["text"]  # consent asked first, nothing answered
    post(tc, wa_payload("m2", PHONE, text="YES"))
    client.sent.clear()
    post(tc, wa_payload("m3", PHONE, text="मेरे कपास की पत्तियां पीली पड़ रही हैं क्यों?"))
    kinds = [m["kind"] for m in client.sent]
    assert "text" in kinds and "buttons" in kinds


def test_duplicate_message_processed_once(env):
    tc, client, _ = env
    consent(tc, client)
    body = wa_payload("dup-1", PHONE, text="Wheat price in Pune")
    post(tc, body)
    n = len(client.sent)
    post(tc, body)  # WhatsApp retry
    assert len(client.sent) == n and tc.app.state.channel.stats["duplicates"] == 1


def test_phone_number_not_stored_raw(env):
    tc, client, pipe = env
    consent(tc, client)
    post(tc, wa_payload("m9", PHONE, text="Wheat price in Pune"))
    rows = pipe.store.list_interactions()
    assert rows and all(PHONE not in r.phone_hash for r in rows)


@pytest.mark.skipif(not ffmpeg_exe(), reason="ffmpeg not available")
def test_voice_note_marathi_cotton_end_to_end(env, tmp_path):
    tc, client, _ = env
    consent(tc, client)
    wav = tmp_path / "v.wav"
    make_wav(wav, 3.0)
    client.media["media-1"] = wav.read_bytes()
    client.sidecars["media-1"] = {"text": "माझ्या कापसाची पाने पिवळी पडत आहेत, काय करावे?", "language": "mr", "confidence": 0.92}
    post(tc, wa_payload("v1", PHONE, media_id="media-1"))
    audio = [m for m in client.sent if m["kind"] == "audio"]
    text = [m for m in client.sent if m["kind"] == "text"]
    assert audio and audio[0]["path"].endswith(".ogg") and audio[0]["size"] > 0
    assert "स्रोत" in text[0]["text"] and "SAMPLE" in text[0]["text"]
    from agri_assistant.speech.audio import to_wav16k

    to_wav16k(audio[0]["path"], tmp_path / "reply.wav")
    assert wav_duration(tmp_path / "reply.wav") < 30  # reply under 30 s


@pytest.mark.skipif(not ffmpeg_exe(), reason="ffmpeg not available")
def test_low_asr_confidence_asks_to_repeat(env, tmp_path):
    tc, client, pipe = env
    consent(tc, client)
    wav = tmp_path / "n.wav"
    make_wav(wav, 2.0)
    client.media["m-noisy"] = wav.read_bytes()
    client.sidecars["m-noisy"] = {"text": "कपास", "language": "hi", "confidence": 0.2}
    post(tc, wa_payload("v2", PHONE, media_id="m-noisy"))
    assert pipe.store.list_interactions(limit=1)[0].reason == "LOW_ASR_CONFIDENCE"
    assert "दोबारा" in [m for m in client.sent if m["kind"] == "text"][0]["text"]


def test_feedback_button_recorded_and_flags_review(env):
    tc, client, pipe = env
    consent(tc, client)
    post(tc, wa_payload("q1", PHONE, text="मेरे कपास की पत्तियां पीली पड़ रही हैं क्यों?"))
    iid = pipe.store.list_interactions(limit=1)[0].id
    post(tc, wa_payload("b1", PHONE, button=f"fb_down:{iid}"))
    row = pipe.store.list_interactions(limit=1)[0]
    assert row.feedback == -1 and row.review_status == "needs_review"


def test_api_ask_and_healthz(env):
    tc, *_ = env
    r = tc.post("/api/ask", json={"text": "Wheat price in Pune mandi today"}).json()
    assert r["action"] == "ANSWER" and "Data as of" in r["answer"]
    assert tc.get("/healthz").json()["mock_components"]["llm"] == "mock-extractive"


def test_admin_rbac(env):
    tc, *_ = env
    assert tc.get("/admin/documents").status_code == 401
    assert tc.get("/admin/documents", headers={"X-Admin-Token": "analyst-token"}).status_code == 200
    assert tc.post("/admin/glossary", json={"type": "crop", "en": "x"}, headers={"X-Admin-Token": "analyst-token"}).status_code == 403
    assert tc.get("/admin/summary", headers=HEADERS).status_code == 200


def test_admin_upload_approve_makes_content_retrievable(env, tmp_path, monkeypatch):
    tc, _, pipe = env
    kb = tmp_path / "kb"
    monkeypatch.setattr(admin, "KB_DIR", kb)
    monkeypatch.setattr(admin, "SAMPLE_DIR", tmp_path / "none")
    pipe.kb_dirs = [kb]
    pipe.s.allowed_approval = ("approved",)
    pipe.reload_kb()
    meta = {"source": "TEST Soybean Bulletin", "publisher": "T", "crop": "soybean", "state": "Maharashtra", "language": "en",
            "season": "kharif", "publication_date": "2026-01-01", "version": "1", "licence": "test"}
    body = {"name": "soy.md", "content": "# Soy\n## Sowing\nTest soybean sowing guidance text for the demo.\n", "meta": meta}
    assert tc.post("/admin/documents", json=body, headers=HEADERS).json()["approval_status"] == "pending"
    q = {"text": "soybean sowing guidance"}
    assert tc.post("/api/ask", json=q).json()["action"] == "REFUSE"  # pending content is NOT retrievable
    assert tc.post("/admin/documents/soy.md/approval", json={"status": "approved"}, headers=HEADERS).status_code == 200
    assert tc.post("/api/ask", json=q).json()["action"] == "ANSWER"
    assert tc.post("/admin/documents/../evil/approval", json={"status": "approved"}, headers=HEADERS).status_code in (404, 405)


def test_review_promotes_to_eval_set(env, tmp_path, monkeypatch):
    tc, _, pipe = env
    monkeypatch.setattr(admin, "PROMOTED", tmp_path / "promoted.jsonl")
    iid = tc.post("/api/ask", json={"text": "सोयाबीन में खाद कब डालें?"}).json()["interaction_id"]
    r = tc.post(f"/admin/interactions/{iid}/review", json={"corrected_answer": "ask KVK", "promote_expected_action": "REFUSE"},
                headers={"X-Admin-Token": "reviewer-token"})
    assert r.status_code == 200
    item = json.loads((tmp_path / "promoted.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert item["expected_action"] == "REFUSE" and item["question"]


def test_metrics_endpoint(env):
    tc, *_ = env
    tc.post("/api/ask", json={"text": "Wheat price in Pune"})
    assert "agri_interactions_total 1" in tc.get("/metrics").text


@pytest.mark.skipif(not ffmpeg_exe(), reason="ffmpeg not available")
def test_silence_or_noise_only_never_reaches_asr(env, tmp_path):
    tc, client, pipe = env
    consent(tc, client)
    wav = tmp_path / "s.wav"
    make_wav(wav, 2.0, noise_only=True)
    client.media["m-silent"] = wav.read_bytes()
    client.sidecars["m-silent"] = {"text": "should not be used", "language": "hi", "confidence": 0.99}
    post(tc, wa_payload("v3", PHONE, media_id="m-silent"))
    assert pipe.store.list_interactions(limit=1)[0].reason == "EMPTY_TRANSCRIPT"
