# Architecture

```mermaid
flowchart TD
    F([Farmer on WhatsApp]) -->|voice note / text| W[Webhook<br/>signature check, idempotency]
    W --> C{Consent?}
    C -- no --> CQ[Consent message hi+mr] --> F
    C -- yes --> A[ffmpeg OGG/Opus to 16k WAV] --> V{VAD: speech?}
    V -- no --> R2[ASK_TO_REPEAT]
    V -- yes --> ASR[ASR: transcript, language, confidence]
    ASR --> G0[Input guardrails<br/>injection / harmful]
    G0 --> U[Language ID, intent, entities, dosage flag]
    U -->|market_price / weather| T[Live tool<br/>mandi price / weather<br/>cache + rate limit]
    U -->|crop / pest / scheme| TR[Optional translate to retrieval language]
    TR --> H[Hybrid retrieval: dense + BM25 -> RRF<br/>filters: approved, state, crop]
    H --> RR[Cross-encoder rerank]
    T --> GATE
    RR --> GATE{Confidence gate pre}
    GATE -- REFUSE / ASK --> MSG[Localized refusal + referral<br/>Kisan Call Centre / KVK]
    GATE -- ANSWER --> LLM[LLM: evidence-only answer]
    LLM --> POST{Grounding check}
    POST -- ungrounded --> MSG
    POST -- ok --> XL[Translate glossary-protected<br/>+ source line + safety note<br/>+ fit under 30 s]
    T -.->|fixed template, no LLM| XL
    XL --> TTS[TTS to WAV to OGG/Opus]
    MSG --> TTS
    TTS --> OUT[Audio reply + text copy + thumbs buttons] --> F
    OUT --> LOG[(PostgreSQL log<br/>hashed phone id)]
    LOG --> ADM[Admin console: review queue,<br/>document approval, eval dashboard]
    ADM -->|approve docs| KB[(Knowledge base<br/>approved only)]
    ADM -->|promote reviewed items| EV[(Eval set)]
    KB --> H
```

## Layers (from the blueprint)

| Layer | Code | Purpose |
|---|---|---|
| Channel | `channel/whatsapp.py`, `channel/store.py`, `api/main.py` | Cloud API webhook, signature, media I/O, retries, duplicate detection, sessions, consent, feedback buttons |
| Speech | `speech/asr.py`, `speech/tts.py`, `speech/audio.py` | ASR providers, VAD, ffmpeg conversion, TTS, reply-length fitting |
| Language | `language/understanding.py`, `translation/` | Language ID, intent, entities, dosage detection, translation + glossary |
| Knowledge | `knowledge/ingest.py` | Parse, OCR fallback, structure-aware chunking, metadata, dedupe, versioning, approval status |
| Retrieval and tools | `retrieval/`, `tools/live.py` | Embeddings, vector store, BM25, RRF, rerank, expansion; mandi and weather tools |
| Generation | `generation/llm.py`, `gate/confidence.py` | Grounded prompt, providers, confidence gate, grounding score |
| Platform | `pipeline.py`, `api/`, `worker.py`, `logging_conf.py`, `docker-compose.yml` | Orchestration, API, Celery, logs, metrics, containers |
| Evaluation | `evaluation/`, `eval/`, `admin/app.py` | Metrics, question set, report, dashboard, expert-review loop |

## Key design decisions

* **Custom pipeline over LangGraph.** One linear flow with a single KB-vs-tool branch; a graph runtime would add dependencies and
  no capability. Each stage is a plain method, so porting to LangGraph later is mechanical.
* **Refuse by default.** `ConfidenceGate.pre` runs before generation (ASR confidence, scope, tool availability, reranker score,
  evidence coverage, dosage rule, missing location). `ConfidenceGate.post` runs after generation (claim-level grounding). Every
  non-answer carries a reason code that is logged.
* **Reason codes:** `EMPTY_TRANSCRIPT`, `LOW_ASR_CONFIDENCE`, `OUT_OF_SCOPE`, `NEED_COMMODITY`, `NEED_LOCATION`, `TOOL_NO_DATA`,
  `NO_EVIDENCE`, `LOW_RETRIEVAL_SCORE`, `LOW_COVERAGE`, `DOSAGE_NO_APPROVED_SOURCE`, `UNGROUNDED_ANSWER`, `EMPTY_ANSWER`,
  `GUARDRAIL_PROMPT_INJECTION`, `GUARDRAIL_HARMFUL`, `OK`, `OK_TOOL`.
* **Approval is enforced at retrieval time**, not ingestion time: a chunk is retrievable only if its `approval_status` is in
  `ALLOWED_APPROVAL` (production: `approved`). `pending`, `rejected`, `superseded` and `sample` are invisible. Uploads start `pending`.
* **Dosage strictness.** A dosage/chemical question is answered only if one of the top-3 passages is `approved` (not `sample`)
  *and* contains a quantity with a unit; a safety note is appended to every pest/chemical answer.
* **Live data never enters the vector index.** Tool results are structured, dated (`data as of`), and formatted by fixed
  templates, so a model cannot alter a number. Mock fixtures say so in the reply.
* **Answer language.** The LLM answers in the evidence language; if that differs from the farmer's language the answer is
  translated with glossary placeholders protecting crop/pest/scheme/org names. Fixed safety wording is human-written in
  `i18n.py` and never machine-translated.
* **Retrieval language mode is a switch** (`RETRIEVAL_MODE=direct|translate_first`), to be decided by measured results.
* **Privacy by construction.** Raw phone numbers live in memory while a message is processed; storage uses a salted hash; logs
  carry no transcripts; audio files are purged by age; interactions can be anonymised or erased per user.
* **Embedding versioning.** Stores refuse to mix vectors from different embedders; Qdrant collections are named per embedder.
