# Checklist (mapped to Technical Checklist 6.1 - 6.7)

Legend: `[x]` done **and tested/verified here** · `[~]` implemented but only with mock components or not run against the real
service · `[ ]` not done / needs your input.

## 6.1 Planning and data
- [x] Finalize target languages: Hindi, Marathi (+ English); crops/regions: cotton, Maharashtra for the demo
- [~] List/prioritise knowledge sources and record licence/terms: register created, licences marked TO VERIFY ([docs/data_source_register.md](docs/data_source_register.md))
- [ ] Collect 50-100 verified documents (only 9 **placeholder** files exist; you must supply real ICAR/SAU/KVK/scheme documents)
- [~] Glossary of crop, pest, chemical, scheme terms per language: 23-term starter in `data/glossary.json`, needs native-speaker review and chemicals
- [ ] Record/collect consented real field voice samples
- [~] Evaluation question set (answerable, unanswerable, ambiguous, adversarial): 81 questions in `eval/questions.jsonl`, developer-written, needs expert review

## 6.2 Speech and language
- [ ] Benchmark Whisper variants against Indic ASR models on field audio (harness `run_eval --asr ...` exists; **not run**)
- [ ] Measure WER per language, dialect and noise condition (needs audio; `scripts/make_synthetic_audio.py` for a smoke set)
- [x] Voice activity detection and audio normalisation (energy VAD gate + ffmpeg 16 kHz mono; tested)
- [ ] Compare IndicTrans2 and NLLB on an agriculture test set (harness + 8-pair set exist; **not run**)
- [x] Integrate glossary into translation (placeholder protection, tested with a hostile MT stub)
- [~] Handle code-mixed input (glossary terms + keyword prefixes across hi/mr/en; tested on a few cases)
- [ ] Choose and test a TTS model for naturalness (edge-tts adapter written; mock used; no listening test)

## 6.3 Knowledge and retrieval
- [~] Ingestion pipeline (parse, clean, OCR, chunk, metadata): markdown/text path tested; PyMuPDF + Tesseract path written, **not run on real PDFs**
- [x] Duplicate detection and document versioning (hash + near-duplicate + auto-supersede; tested)
- [ ] Benchmark at least two multilingual embedding models (BGE-M3, e5 adapters exist; **not run**)
- [ ] Decide translate-then-retrieve vs direct from measured results (switch + harness exist; mock numbers are not a verdict)
- [~] Vector store with metadata filters (in-memory tested; Qdrant adapter wired, **not run**)
- [~] BM25 + RRF + cross-encoder reranker (BM25/RRF tested; reranker is a lexical mock, bge-reranker adapter **not run**)
- [ ] Tune chunk size, top-k and reranker thresholds (needs real KB and models)

## 6.4 Tools and generation
- [~] Mandi price source with caching and date stamps (mock fixture tested; data.gov.in client **not run**; cache/rate limiter tested)
- [~] Weather and agromet advisories (mock fixture tested; Open-Meteo client **not run**; IMD agromet not implemented)
- [~] Grounded answer prompt (short, simple, cited, no guessing): prompt + providers written; only the extractive mock was run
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
- [x] Automated evaluation harness for retrieval, end-to-end behaviour, faithfulness proxy, latency (mock numbers in [docs/evaluation_report.md](docs/evaluation_report.md)); ASR/translation parts **not run**
- [ ] Review a sample of answers with an agriculture expert
- [ ] Test with native speakers for clarity and tone
- [ ] Run a small field pilot with real farmers or extension officers
- [ ] Analyse failures, update KB and glossary, re-test (the admin review -> promote-to-eval loop exists and is tested)

## Modules 1-14 status
1 Channel [~] · 2 ASR [~] · 3 Understanding [x] · 4 Translation [~] · 5 Ingestion [~] · 6 Embeddings/store [~] · 7 Retrieval [~] ·
8 Live tools [~] · 9 Generation [~] · 10 Gate [x] · 11 TTS/delivery [~] · 12 Safety/privacy [~] · 13 Evaluation [~] · 14 Admin [~]
