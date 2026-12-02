# Voice-First Multilingual Agricultural Assistant

A voice-first assistant for Indian farmers: speak a question in **Hindi or Marathi** (English also works), get a short,
**source-cited** spoken answer in the same language, and a safe **"I don't know"** with a referral (Kisan Call Centre
1800-180-1551 / local KVK) whenever evidence or confidence is weak. Primary channel: **WhatsApp voice notes**.

Based on *Voice-First Multilingual Agricultural Assistant: Problem Statement and Technical Blueprint* (Sagveek
Technologies Pvt. Ltd.). MDM Gen-AI internal assessment project.

> **Status, honestly.** The pipeline and all 14 modules run end to end. The knowledge base is now **real** (24 public
> ICAR/NIPHM/PM-KISAN/PIB PDFs, 2917 chunks, licences TO VERIFY) and the main models are **real and measured** (bge-m3, bge-reranker-v2-m3,
> NLLB-600M, faster-whisper, Qwen2.5-7B via Ollama, edge-tts). Held-out results **miss three of four targets** (faithfulness 66.7%,
> correct refusal 70.8%, voice latency p50 28 s; Recall@5 92.6% met), Marathi ASR is poor, and nothing has had expert or native-speaker
> review. See [docs/evaluation_report.md](docs/evaluation_report.md) and [What is mock vs real](#what-is-mock-vs-real).

## Quick start

```bash
# 1. Offline demo on a laptop (Python 3.11+; no GPU, no API keys)
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]" imageio-ffmpeg                    # imageio-ffmpeg bundles ffmpeg if you don't have it
python scripts/demo.py                                    # runs the 5 acceptance scenarios
pytest -q                                                 # 67 tests, incl. voice-note -> OGG/Opus reply
python -m agri_assistant.evaluation.run_eval --out /tmp/mock_smoke.md   # mock-mode smoke only; real numbers: docs/evaluation_report.md

# 2. API
uvicorn agri_assistant.api.main:app_factory --factory --reload     # http://localhost:8000/docs
curl -s localhost:8000/api/ask -H 'content-type: application/json' -d '{"text":"Wheat price in Pune mandi today"}'

# 3. Everything in containers (api, worker, redis, postgres, qdrant, minio, admin UI)
cp .env.example .env && docker compose up --build         # API :8000, admin UI :8501
```

Admin console: open http://localhost:8501 and use a token from `ADMIN_TOKENS` (defaults in `.env.example`: change them).

## Pipeline

`WhatsApp voice note -> ffmpeg (OGG/Opus -> 16 kHz WAV) -> VAD gate -> ASR -> language ID + intent + entities -> (translate) ->
route: KB (hybrid dense+BM25 -> RRF -> cross-encoder rerank) | live tool (mandi price / weather) -> confidence gate ->
grounded LLM answer -> grounding check -> translate (glossary-protected) -> safety note -> length fit (<30 s) -> TTS ->
OGG/Opus -> WhatsApp reply (+ text copy, thumbs buttons) -> log`

Details: [docs/architecture.md](docs/architecture.md).

## Layout

| Path | Module |
|---|---|
| `agri_assistant/channel/` | 1 WhatsApp webhook, media, retries, idempotency, sessions, consent; DB store |
| `agri_assistant/speech/` | 2 ASR (mock, faster-whisper, Bhashini stub), VAD, 11 TTS (mock, edge-tts), ffmpeg helpers |
| `agri_assistant/language/` | 3 language ID, intent, entities, dosage detection, query rewrite hook |
| `agri_assistant/translation/` | 4 translators (mock, NLLB, IndicTrans2) + glossary protection |
| `agri_assistant/knowledge/` | 5 ingestion: parse, OCR fallback, chunk, metadata, dedupe, versioning |
| `agri_assistant/retrieval/` | 6 embedders + stores (in-memory, Qdrant), 7 hybrid retrieval, RRF, rerank, expansion |
| `agri_assistant/tools/` | 8 mandi price + weather tools, cache, rate limiter |
| `agri_assistant/generation/` | 9 grounded prompt, LLM providers (mock, Anthropic, OpenAI-compatible/Ollama/vLLM) |
| `agri_assistant/gate/` | 10 confidence gate (ANSWER / ASK_TO_REPEAT / REFUSE + reason codes) |
| `agri_assistant/safety/`, `i18n.py` | 12 guardrails, privacy helpers, localized fixed messages |
| `agri_assistant/evaluation/`, `eval/` | 13 metrics, 81-question eval set, report generator |
| `agri_assistant/admin.py`, `admin/app.py` | 14 admin backend (RBAC) + Streamlit console |
| `agri_assistant/pipeline.py`, `api/`, `worker.py` | orchestration, FastAPI, Celery |

## Configuration reference (`.env.example`)

Every provider is chosen by an environment variable and sits behind an interface in `agri_assistant/types.py`
(`ASRProvider`, `Translator`, `Embedder`, `Reranker`, `LLMClient`, `TTSProvider`, `PriceTool`, `WeatherTool`).

| Variable | Values (default first) | Notes |
|---|---|---|
| `ASR_PROVIDER` | `mock` / `whisper[:size]` / `bhashini` | `whisper:small` etc. need `.[models]`; Bhashini is a stub |
| `TRANSLATOR` | `mock` / `nllb` / `indictrans2` | always wrapped by the glossary |
| `EMBEDDER` | `hash` / `bge-m3` / `e5` | `hash` is a non-semantic offline baseline |
| `RERANKER` | `lexical` / `bge-reranker` | |
| `LLM_PROVIDER` | `mock` / `anthropic` / `openai_compat` | `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`; or `OPENAI_COMPAT_BASE_URL/MODEL` (Ollama/vLLM) |
| `TTS_PROVIDER` | `mock` / `edge` | mock writes tones, not speech |
| `PRICE_TOOL` / `WEATHER_TOOL` | `mock` / `datagov` / `openmeteo` | `DATAGOV_API_KEY` for prices |
| `RETRIEVAL_MODE` | `direct` / `translate_first` | benchmark both with `run_eval` |
| `ALLOWED_APPROVAL` | `approved,sample` | **production must be `approved`** |
| `VECTOR_STORE` | `memory` / `qdrant` | Qdrant adapter exists, untested against a live server |
| `WHATSAPP_MODE` | `mock` / `cloud` | plus `WHATSAPP_*` token, secret, phone-number id |
| `DATABASE_URL` | SQLite / PostgreSQL | |
| `PHONE_HASH_SALT`, `RETENTION_AUDIO_HOURS`, `ADMIN_TOKENS` | | change before any deployment |

Install real models: `pip install -e ".[models]"`.

## What is mock vs real

| Component | State | Detail |
|---|---|---|
| Knowledge base | **real** | 24 PDFs, 16 approved / 7 pending / 1 rejected; no usable Hindi/Marathi docs; sample set excluded from default index |
| ASR | **real** (weak) | faster-whisper tiny/base/small run; Hindi/Marathi WER high, tiny/base output romanised text; AI4Bharat not tried |
| Embeddings / reranker | **real** | bge-m3, multilingual-e5-base, bge-reranker-v2-m3 (GPU) |
| Translation | **real** (NLLB) | IndicTrans2 not run (gated weights) |
| LLM | **real, local** | Ollama qwen2.5:7b; no Anthropic key available (adapter untested) |
| TTS | **real** | edge-tts online service; no listening test |
| Weather | **real** | Open-Meteo live |
| Mandi prices | mock | no data.gov.in key; fixture labelled MOCK |
| WhatsApp | mock/tested | signed fake webhooks only; `CloudClient` not run against Meta |
| Vector DB | numpy in-memory | Qdrant adapter not run (Docker daemon off); docker compose not built |
| Evaluation | real, small | n=57 held-out items, synthetic audio only |

Real-model setup: `pip install -e ".[models]"`, `python scripts/fetch_data.py && python scripts/build_kb.py`,
`python scripts/download_models.py bge-m3 reranker nllb whisper-small`, `ollama pull qwen2.5:7b`.
Reproduce: `python -m agri_assistant.evaluation.bench_retrieval`, `bench_e2e collect --split tuning`, `tune`, `bench_e2e final --split test`,
`bench_asr`, `bench_translation`, `bench_voice`, `python scripts/acceptance_real.py`, then `python -m agri_assistant.evaluation.report`.

## Documentation

[architecture](docs/architecture.md) · [API](docs/api.md) · [deployment](docs/deployment.md) ·
[data source register](docs/data_source_register.md) · [risks & mitigations](docs/risks_and_mitigations.md) ·
[user guide](docs/user_guide.md) · [privacy & compliance](docs/privacy_and_compliance.md) ·
[evaluation report](docs/evaluation_report.md) · [limitations & future scope](docs/limitations_and_future_scope.md) ·
[TODO / checklist](TODO.md)

## Deviations from the brief

* **Custom pipeline, not LangGraph** — linear flow with one branch; fewer dependencies ([pipeline.py](agri_assistant/pipeline.py)).
* **Streamlit admin console** instead of React/Next.js (allowed as a v1 fallback); the API is UI-agnostic.
* **No Alembic migrations**; tables are created with `create_all`. Add Alembic before a production schema change.
* **Tool answers use fixed templates**, not an LLM, so prices/weather numbers can never be altered by a model.
* **Docling, PaddleOCR, silero-vad, COMET, Langfuse, FAISS, MinIO usage**: not integrated (PyMuPDF + pytesseract fallback,
  energy VAD, chrF only, Prometheus-text metrics endpoint). MinIO is in compose but unused by the code.
* **IndicConformer/IndicWhisper ASR and Bhashini ASR/TTS** are not implemented.
