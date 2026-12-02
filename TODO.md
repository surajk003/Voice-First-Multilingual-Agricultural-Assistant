# Checklist (mapped to Technical Checklist 6.1 - 6.7)

Legend: `[x]` done **and tested/verified here** · `[~]` implemented but only with mock components or not run against the real
service · `[ ]` not done / needs your input.

## 6.1 Planning and data
- [x] Finalize target languages: Hindi, Marathi (+ English); crops/regions: cotton, Maharashtra for the demo
- [~] List/prioritise knowledge sources and record licence/terms: register created, licences marked TO VERIFY ([docs/data_source_register.md](docs/data_source_register.md))
- [~] Real documents: 24 public PDFs (16 approved, 7 pending, 1 rejected) ingested = 2917 chunks; target of 50-100 **not met**; no usable Hindi/Marathi source (corrupted text layers); licences TO VERIFY
- [~] Glossary of crop, pest, chemical, scheme terms per language: 23-term starter in `data/glossary.json`, needs native-speaker review and chemicals
- [ ] Record/collect consented real field voice samples
- [~] Evaluation question set: 114 questions on the real KB (tuning/test split by topic group), developer-written, needs expert review; 40-pair translation set, synthetic audio set

## 6.2 Speech and language
- [x] Benchmark Whisper variants: tiny/base/small run on synthetic audio ([report §5](docs/evaluation_report.md)); AI4Bharat models **not tried**; field audio not available
- [~] WER per language and noise condition: measured on SYNTHETIC audio only (clean/noise/speed); no real recordings, no dialects
- [x] Voice activity detection and audio normalisation (energy VAD gate + ffmpeg 16 kHz mono; tested)
- [~] NLLB measured (chrF, ±glossary, 40 pairs); IndicTrans2 **NOT RUN** (gated HF repos, 401)
- [x] Integrate glossary into translation (placeholder protection, tested with a hostile MT stub)
- [~] Handle code-mixed input (glossary terms + keyword prefixes across hi/mr/en; tested on a few cases)
- [~] TTS: edge-tts ran (hi/mr/en); no listening test

## 6.3 Knowledge and retrieval
- [x] Ingestion pipeline run on 24 real PDFs (PyMuPDF text path; OCR path not exercised); near-dup index added
- [x] Duplicate detection and document versioning (hash + near-duplicate + auto-supersede; tested)
- [x] Benchmarked bge-m3, multilingual-e5-base and hash baseline (Recall@5/MRR, tuning vs test)
- [x] Translate-first vs direct measured and decision recorded ([report §4](docs/evaluation_report.md)); difference within noise at n=27
- [~] Vector store with metadata filters (in-memory tested; Qdrant adapter wired, **not run**)
- [x] BM25 + RRF + bge-reranker-v2-m3 run and measured (hybrid vs dense vs BM25, ± rerank)
- [~] Thresholds (rerank/coverage/faithfulness) tuned on tuning split only; chunk size / top-k not tuned

## 6.4 Tools and generation
- [~] Mandi price source with caching and date stamps (mock fixture tested; data.gov.in client **not run**; cache/rate limiter tested)
- [~] Weather: Open-Meteo client ran live; IMD agromet not implemented
- [~] Grounded answer prompt run with qwen2.5:7b (Ollama); faithfulness 66.7% by LLM judge, below the 90% target
- [x] Intent routing between retrieval and tools (tested in 3 languages)
- [x] Citation output in the spoken and text reply (source line; tool "data as of")

## 6.5 Safety and fallback
- [x] Confidence gate combining ASR, retrieval, coverage, grounding, scope (reason codes; tested)
- [x] Refusal messages and referral paths (hi/mr/en; Kisan Call Centre + KVK)
- [x] Strict rules and safety notes for chemical/dosage answers (tested with an approved test document)
- [x] Test refusal on out-of-scope and adversarial questions (41 should-not-answer cases in the eval set + unit tests)
- [x] Consent flow, data retention and deletion process (code + tests; policy values are placeholders)
- [ ] Legal and privacy review before pilot ([docs/privacy_and_compliance.md](docs/privacy_and_compliance.md) lists what to review)

## 6.6 Channel and platform
- [ ] Set up WhatsApp Business API access and message templates (needs your Meta account; `CloudClient` written, **not run**)
- [x] Webhook reliability: signature check, retries with backoff (client), duplicate-message idempotency (tested)
- [x] Optimise audio size and reply length (OGG/Opus 16 kbps mono, <30 s fit; tested with real ffmpeg encode)
- [~] Logging, tracing, cost and latency tracking: JSON logs, per-stage timings, `/metrics`, cost estimate; no distributed tracing
- [~] Containerise and CI: Dockerfile, compose, GitHub Actions written; CI/compose **not run** here
- [ ] Load test with concurrent voice notes

## 6.7 Evaluation and pilot
- [x] Automated evaluation harness (retrieval, e2e, ASR, translation, voice latency, report renderer); real-model numbers in [docs/evaluation_report.md](docs/evaluation_report.md); several targets NOT met
- [ ] Review a sample of answers with an agriculture expert
- [ ] Test with native speakers for clarity and tone
- [ ] Run a small field pilot with real farmers or extension officers
- [ ] Analyse failures, update KB and glossary, re-test (the admin review -> promote-to-eval loop exists and is tested)

## Modules 1-14 status
1 Channel [~] · 2 ASR [~] · 3 Understanding [x] · 4 Translation [~] · 5 Ingestion [~] · 6 Embeddings/store [~] · 7 Retrieval [~] ·
8 Live tools [~] · 9 Generation [~] · 10 Gate [x] · 11 TTS/delivery [~] · 12 Safety/privacy [~] · 13 Evaluation [~] · 14 Admin [~]


See the report for targets that were missed (faithfulness, refusal, latency) and the open defect in the Marathi voice scenario. Docker build/up: NOT RUN (daemon off).
