# Risks and mitigations

Risks come from the problem statement (section 8). "Implemented" lists what exists in code and is covered by tests unless
marked otherwise; "Still needed" lists what only real data, models, people or a pilot can close.

| Risk | Mitigation in the blueprint | Implemented | Still needed |
|---|---|---|---|
| ASR errors from dialect and noise | Test on field audio; ask to repeat on low confidence | VAD gate (no speech -> `EMPTY_TRANSCRIPT`); `asr_min_conf` gate -> `ASK_TO_REPEAT` (tested); WER harness (`--asr`) | Real field recordings with consent; WER per dialect/noise; tune `asr_min_conf` |
| Mistranslation of agricultural terms | Glossary, native-speaker review, domain test set | Glossary placeholder protection around any MT (tested with a deliberately bad MT); chrF harness + 8-pair test set; fixed safety messages are not machine translated | Larger glossary reviewed by native speakers; real NLLB/IndicTrans2 comparison; COMET |
| Incorrect or unsafe chemical advice | Approved sources only, strict gate, safety notes, expert review | Dosage rule: only `approved` content with a quantity+unit; safety note on every pest/chemical answer (tested); sample content can never satisfy it | Agronomist review of every approved pesticide passage; regional label/regulatory check |
| Hallucinated answers | Grounding checks, citations, confidence gate | Evidence-only prompt; claim-level grounding check after generation -> `UNGROUNDED_ANSWER`; source always named; prompt-injection guard | LLM-judge faithfulness on a real LLM; red-teaming |
| Outdated knowledge | Document dates, versioning, scheduled review | `publication_date`/`version` metadata; near-duplicate detection auto-supersedes older versions (tested); tools return "data as of" | Review schedule/owner; expiry dates for scheme documents |
| Region-specific advice applied wrongly | Region/crop filters; ask for location | State and crop filters; `NEED_LOCATION` when top passages span several states and the farmer's state is unknown; state remembered per session | Real multi-state KB to exercise this; district-level handling |
| Source licence problems | Check terms before ingestion; source register | `docs/data_source_register.md`; `licence` is a required metadata field (ingest rejects documents without it) | Actually verifying each licence (cells say TO VERIFY) |
| Privacy of voice and phone data | Consent, minimal retention, access control | Consent gate before any processing; salted phone hash; no raw numbers or transcripts in logs; audio purge job; transcript anonymisation; per-user erasure; RBAC on admin | Legal review under DPDP Act; DPA with processors (ASR/LLM/TTS vendors); breach process |
| WhatsApp policy and cost constraints | Review policy early; track per-message cost | Signature check, idempotency, retries with backoff, free-form replies (valid inside WhatsApp's 24 h customer-service window); cost estimate field | Meta business verification; message-template approval; real per-conversation cost data |
| High latency on weak networks | Short replies, compressed audio, async processing | Replies fitted under 30 s; OGG/Opus 16 kbps mono; text copy always sent; webhook acked immediately, work in background / Celery; per-stage timings | Real end-to-end latency with real models; load test with concurrent voice notes |

## Additional risks found while building

| Risk | Handling |
|---|---|
| Gate thresholds tuned against mock components do not transfer to neural rerankers | Documented in `docs/deployment.md`; re-tune on the real KB before pilot |
| Placeholder content mistaken for verified advice | `sample` status excluded when `ALLOWED_APPROVAL=approved`; every sample source name starts with "SAMPLE Placeholder"; mock tool replies say "demo data" |
| Substring entity matching ('rice' inside 'price') | Found by the eval set, fixed with word boundaries for Latin terms, regression test added |
| Eval set tuned on the same questions it scores | Stated in the report; hold out a fresh set from real farmer questions in the pilot |
