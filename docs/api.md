# API guide

Interactive OpenAPI docs: `GET /docs` (Swagger) and `GET /openapi.json` once the server is running:
`uvicorn agri_assistant.api.main:app_factory --factory`.

## Public endpoints

| Method / path | Purpose |
|---|---|
| `GET /healthz` | Liveness, KB size, active approval statuses, which providers are mocked |
| `GET /webhook` | WhatsApp verification handshake (`hub.mode=subscribe`, `hub.verify_token`, `hub.challenge`) |
| `POST /webhook` | WhatsApp events. Requires a valid `X-Hub-Signature-256` (HMAC-SHA256 of the raw body with `WHATSAPP_APP_SECRET`); otherwise 403. Acks immediately; processing runs in the background. Duplicate message ids are processed once. |
| `POST /api/ask` | Text question for the web demo: `{"text": "...", "state": "Maharashtra", "language": "hi"}` -> `{action, reason, answer, language, sources, interaction_id, intent, timings_ms}` |
| `POST /api/voice` | Multipart audio upload (`file`, optional `language`) -> transcript + answer. Needs a real ASR provider; with the mock ASR it returns `EMPTY_TRANSCRIPT`. |
| `POST /api/feedback` | `{"interaction_id": 12, "value": 1}` (+1 / -1); thumbs-down queues the conversation for expert review |
| `GET /metrics` | Prometheus text: interactions, by action, fallback rate, latency p50/p95, feedback, cost |

## Admin endpoints (header `X-Admin-Token`)

Tokens map to roles via `ADMIN_TOKENS="role:token,..."`. 401 = missing/invalid token, 403 = role lacks the permission.

| Endpoint | admin | reviewer | analyst |
|---|---|---|---|
| `GET /admin/documents`, `GET /admin/glossary` | yes | yes | yes |
| `POST /admin/documents` (upload as `pending`) | yes | - | - |
| `POST /admin/documents/{name}/approval` `{"status": "approved|rejected|pending"}` (reloads the index) | yes | - | - |
| `POST /admin/glossary` | yes | - | - |
| `GET /admin/interactions?review_status=needs_review`, `GET /admin/summary`, `GET /admin/eval-results` | yes | yes | yes |
| `POST /admin/interactions/{id}/review` `{"corrected_answer": "...", "promote_expected_action": "REFUSE"}` | yes | yes | - |
| `DELETE /admin/users/{phone_hash}` (erasure) | yes | - | - |

Promoted items are appended to `eval/promoted.jsonl` and are picked up by the next `run_eval`.

## Example

```bash
curl -s localhost:8000/api/ask -H 'content-type: application/json' \
  -d '{"text":"माझ्या कापसाची पाने पिवळी पडत आहेत, काय करावे?"}'
# {"action":"ANSWER","reason":"OK","language":"mr","sources":["SAMPLE Placeholder - ..."], ...}
```

## Reply contract

Every reply is one of: `ANSWER` (source named in the text; "data as of" for tools; safety note for chemical topics),
`ASK_TO_REPEAT` (noisy audio, missing commodity/location), or `REFUSE` (with the Kisan Call Centre / KVK referral).
