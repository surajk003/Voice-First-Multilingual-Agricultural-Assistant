# Limitations and future scope

## Explicitly out of scope for version 1 (per the problem statement)

* Image-based crop disease diagnosis
* Financial transactions, loan processing, scheme application submission
* Fully offline operation
* IVR and feature-phone support

## Known limitations of this implementation

* **No real knowledge base.** Only placeholder `sample` documents; the system must not be used to advise farmers until real
  approved documents are ingested and expert-reviewed.
* **Real models not exercised.** Adapters for Whisper, BGE-M3, e5, bge-reranker, NLLB, IndicTrans2, Anthropic/OpenAI-compatible
  LLMs, edge-tts, data.gov.in, Open-Meteo, Qdrant and the WhatsApp Cloud API are written but were not run (no models, keys,
  network or Meta account in the build environment). Expect integration fixes.
* **Gate thresholds are provisional**: tuned on the mock lexical reranker and a tiny KB.
* **Evaluation set is developer-written (81 questions) and was used while tuning**; it needs expert and native-speaker review
  and a held-out part.
* **Faithfulness is a lexical proxy** (character-trigram support per sentence), not an LLM-judge or NLI check.
* **Intent and entity rules are keyword based** with a weak embedding fallback; glossary covers ~23 terms in 3 languages. Code-mixing
  works only for glossary terms and keyword prefixes. A fine-tuned encoder classifier is the planned upgrade.
* **Language ID** uses script plus marker words; short Hindi/Marathi utterances can be misclassified (ASR language is used as a hint).
* **No dialect handling** beyond what the ASR model provides.
* **Dosage rule is conservative but shallow:** it checks for an approved passage containing a quantity+unit, not that the
  quantity answers the question. Always require agronomist review of approved pesticide passages.
* **Single-turn only:** no multi-turn clarification memory beyond the remembered state/language (a follow-up such as "which state?"
  is answered by the next message being treated as a new question).
* **Weather tool covers four hard-coded places**; the mandi tool matches commodity names literally.
* **Admin console is Streamlit**, tokens are static, no audit trail of admin actions, not browser-tested.
* **Celery worker and Postgres/compose stack not run here;** no Alembic migrations; MinIO is provisioned but unused.
* **No load test** (concurrent voice notes) and no real latency measurement.

## Measured limitations (real-model run, 2026-12-02; details in [evaluation_report.md](evaluation_report.md))

* **Targets missed:** faithfulness 66.7% (LLM judge), correct refusal 70.8%, voice latency p50 28.4 s. Only retrieval Recall@5 (92.6%) met its target.
* **Marathi/Hindi ASR is the weakest link:** faster-whisper-small WER 0.40 (hi) / 0.82 (mr) even on clean *synthetic* speech; tiny/base emit romanised text. A garbled Marathi voice note produced an irrelevant answer (acceptance scenario 1, open defect).
* **Gate cannot detect missing facts** in topically related passages; lexical grounding gives false refusals on translated answers.
* **Cross-lingual coverage check is skipped**, so hi/mr answers rely on rerank score alone.
* **Guardrail regexes are brittle** (a Marathi inflection slipped through on the test split; fixed with a regression test, but similar gaps likely remain).
* **No Hindi/Marathi source documents** were usable; hi/mr answers are machine-translated from English passages.
* **Test set is small and builder-authored;** audio is synthetic; no expert, native-speaker or legal review; mandi prices are mock; IndicTrans2, Qdrant, Anthropic LLM and docker compose were not run.

## Future scope (from the problem statement)

* Photo-based crop disease detection with a vision-language model
* More languages and dialects; fine-tuned ASR for local speech
* IVR and missed-call access for feature phones
* Personalised reminders (sowing windows, scheme deadlines, weather alerts)
* Integration with soil health, insurance and input supply data
* Offline or edge deployment for areas with no connectivity
* Farmer community knowledge contributions with expert moderation

## Suggested engineering next steps

1. Ingest more (50-100) real approved documents incl. Hindi/Marathi; re-run the benchmarks in the README.
2. Benchmark Whisper sizes and an AI4Bharat model on consented field audio; set `asr_min_conf` from the WER/confidence curve.
3. Compare NLLB vs IndicTrans2 on `eval/translation_testset.jsonl` plus native-speaker review; decide `RETRIEVAL_MODE`.
4. Add an LLM-judge faithfulness check; red-team refusals with real farmers' phrasing.
5. Implement a Bhashini / AI4Bharat TTS adapter; add silero-vad; COMET for translation.
6. Add Alembic migrations, admin audit log, SSO instead of static tokens; React front end if desired.
