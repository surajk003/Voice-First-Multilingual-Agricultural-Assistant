# Deployment guide

## 1. Local (laptop, CPU, no keys)

```bash
pip install -e ".[dev]" imageio-ffmpeg
cp .env.example .env            # defaults = all mock
uvicorn agri_assistant.api.main:app_factory --factory --port 8000
streamlit run admin/app.py      # needs: pip install streamlit pandas httpx
```

Test the WhatsApp path without Meta: `tests/test_channel_api.py` posts signed webhook payloads at the app with a recording client.

## 2. Docker Compose (single VM)

```bash
cp .env.example .env     # set secrets: WHATSAPP_APP_SECRET, WHATSAPP_VERIFY_TOKEN, PHONE_HASH_SALT, ADMIN_TOKENS
docker compose up --build
```

Services: `api` (:8000), `worker` (Celery + beat for retention purge), `redis`, `postgres`, `qdrant` (:6333), `minio`
(:9000/:9001; **not yet used by the code**), `admin-ui` (:8501). The image installs ffmpeg. Heavy models are an opt-in build arg:
`docker compose build --build-arg EXTRAS=models api`. Not verified in this repo's development environment: run it once and
check `GET /healthz`.

## 3. Switching from mock to real components

1. **Documents.** Put approved files in `data/kb/` (front-matter metadata, see `data/sample/*.md`) or upload via the admin
   console, then approve. Set `ALLOWED_APPROVAL=approved` so placeholders are invisible.
2. **ASR.** `ASR_PROVIDER=whisper:small` (try `medium`/`large-v3` if you have a GPU). Compute confidence is derived from
   segment log-probabilities and no-speech probability; tune `Settings.asr_min_conf` on your own field recordings.
3. **Embeddings / reranker.** `EMBEDDER=bge-m3` (or `e5`), `RERANKER=bge-reranker`. Changing the embedder re-indexes on start.
   Re-tune `rerank_min` and `coverage_min` in `config.py`: they were set against the mock lexical reranker and **will not
   transfer** to a neural reranker.
4. **Translation.** `TRANSLATOR=nllb` or `indictrans2`. IndicTrans2 additionally needs `IndicTransToolkit` and
   `trust_remote_code`; verify the model licence terms.
5. **LLM.** `LLM_PROVIDER=anthropic` with `ANTHROPIC_API_KEY` (and `ANTHROPIC_MODEL`), or `openai_compat` pointing at Ollama /
   vLLM (`OPENAI_COMPAT_BASE_URL`, `OPENAI_COMPAT_MODEL`). Set `COST_PER_MTOK_IN/OUT` to get a cost estimate in the logs/report.
6. **TTS.** `TTS_PROVIDER=edge` for demos (online). For production implement a Bhashini / AI4Bharat Indic-TTS adapter behind
   `TTSProvider` and check the licence.
7. **Live data.** `PRICE_TOOL=datagov` with `DATAGOV_API_KEY` (verify the resource id in `tools/live.py`), `WEATHER_TOOL=openmeteo`.
   Extend `COORDS` for more locations.
8. **WhatsApp.** In Meta developer console create a Business app, add the WhatsApp product, set the webhook URL
   `https://<host>/webhook` with `WHATSAPP_VERIFY_TOKEN`, set `WHATSAPP_APP_SECRET`, `WHATSAPP_ACCESS_TOKEN`,
   `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_MODE=cloud`. Expose over HTTPS (reverse proxy / tunnel). Review WhatsApp Business
   policy and per-conversation pricing first. Voice replies must be OGG/Opus (the code produces 16 kbps mono).
9. **Qdrant.** `VECTOR_STORE=qdrant` + `QDRANT_URL` make `Pipeline.reload_kb` build a `QdrantStore` (one collection per embedder
   name, rebuilt from approved files on each reload). Written against the `qdrant-client` API but **not run against a live server**;
   BM25 stays in-process. Metadata filters are applied client-side after the vector search.

## 4. GPU notes (self-hosted models)

* Whisper large-v3 and BGE-M3 + bge-reranker-v2-m3 + a 7B LLM: plan for a 24 GB GPU (e.g. L4/A10/RTX 4090). `faster-whisper` with
  `compute_type=int8_float16` lowers memory. Serve the LLM with vLLM/Ollama and talk to it via `openai_compat`.
* Run ASR, embedding/reranker and LLM as separate processes if one GPU is shared, and cap concurrency to keep p95 latency
  inside the 15 s target. Warm models at start-up; first-request latency is much higher.
* Latency budget (target < 15 s): download + ffmpeg ~0.5 s, ASR 1-4 s, retrieval + rerank <1 s, LLM 2-6 s, translation ~1 s,
  TTS 1-3 s, upload ~1 s. **These are planning numbers, not measurements.**

## 5. Operations

* Metrics: scrape `GET /metrics`. Logs are JSON lines on stdout with no transcripts or phone numbers.
* Retention: the Celery beat task `purge_retention` deletes reply audio older than `RETENTION_AUDIO_HOURS` and blanks
  transcripts older than `RETENTION_TRANSCRIPT_DAYS` (default 30). Erasure on request: `DELETE /admin/users/{phone_hash}`.
* Change the default admin tokens, salt and secrets; terminate TLS in front of the API; restrict `/admin/*` and `/metrics`
  at the proxy.
