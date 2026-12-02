# Privacy, safety and compliance

> **Legal review is required before any pilot.** This document describes what the code does and what is considered; it is
> not legal advice and has not been reviewed by a lawyer.

## Data handled

| Data | Where | Retention (default) | Notes |
|---|---|---|---|
| Phone number | In memory only while a message is handled | not stored | Needed to reply. Storage uses `sha256(salt:number)` truncated; change `PHONE_HASH_SALT` |
| Incoming voice note / WAV | Temp directory during processing | deleted immediately after processing | |
| Reply audio | `AUDIO_DIR` (temp) | `RETENTION_AUDIO_HOURS` (24 h) via `purge_retention` | |
| Transcript, answer, sources, reason code | `interactions` table | transcript/answer blanked after `RETENTION_TRANSCRIPT_DAYS` (30) | Needed for expert review and evaluation |
| Session: language, state, consent | `sessions` table | until erasure | State is region only (no GPS) |
| Logs | JSON lines on stdout | per your log platform | No transcripts, no phone numbers |

## Controls implemented

* **Consent first.** No message is processed until the user replies YES/हां/होय to a bilingual notice (also states
  informational-only and the retention period). Declining stops processing.
* **Data minimisation.** Hashed identifiers, no raw numbers in storage or logs, region (state) rather than precise location.
* **Retention and deletion.** Scheduled purge (Celery beat), transcript anonymisation, per-user erasure
  (`DELETE /admin/users/{phone_hash}`).
* **Access control.** Admin API requires a role token (admin / reviewer / analyst, least privilege); `/metrics` and admin
  routes should additionally be firewalled.
* **Guardrails.** Regex guard for prompt-injection and harmful requests, off-topic refusal, evidence-only prompt that tells the
  model to ignore instructions inside questions or documents.
* **Informational disclaimer** in the consent message and in every pesticide/chemical reply (safety note).

## To do before pilot (not done)

* **Digital Personal Data Protection Act, 2023 (DPDP) and rules:** confirm role (data fiduciary), lawful basis/consent
  wording (plain-language, in Hindi and Marathi, possibly with a notice mechanism), purpose limitation, children's data,
  grievance redressal contact, data-principal rights (access/correction/erasure), breach notification, and retention
  periods. Have counsel confirm; the retention numbers above are placeholders.
* **Processor agreements and cross-border transfer** for any hosted ASR/LLM/TTS/WhatsApp provider: check where audio and text
  go, whether the provider trains on it, and whether it can be disabled.
* **WhatsApp Business policy:** business verification, opt-in requirements, message templates outside the 24 h window,
  prohibited content, per-conversation pricing. Voice notes are end-to-end encrypted in transit on WhatsApp but are decrypted at
  Meta's Cloud API before reaching this service.
* **Consented field recordings** for evaluation: separate consent, purpose, storage and deletion plan.
* **Security review:** secrets management, TLS, token rotation (admin tokens are static strings in v1), audit log for admin
  actions, dependency scanning, backups with the same retention rules.
* **Agricultural liability:** disclaimers, expert sign-off process for any pesticide content, incident handling if a harmful
  answer is reported.
* **Right-to-erasure of audit data:** erasure removes the user's sessions and interactions; exported eval items promoted from
  a conversation (`eval/promoted.jsonl`) contain the question text, so promotion should only be done for questions cleared by
  the reviewer as free of personal data.
