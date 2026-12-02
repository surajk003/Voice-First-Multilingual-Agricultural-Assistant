# Data source register

Every document and API must be listed here **before** ingestion, with its licence/terms checked. No real source has been
ingested yet: the development environment had no document downloads, so the only content in the repo is the placeholder set in
`data/sample/` (`approval_status: sample`, publisher "Placeholder (not a real publisher)", licence "Project placeholder").
Licence and terms cells below are **TO VERIFY**; they were deliberately not guessed.

## Ingested (placeholders, not verified agricultural content)

| Source | Publisher | URL | Licence / terms | Date accessed | Status |
|---|---|---|---|---|---|
| SAMPLE Placeholder - Cotton Leaf Yellowing Note (en/hi/mr) | none (written for the demo) | - | Project placeholder | n/a | `sample` |
| SAMPLE Placeholder - PM-KISAN Overview (en/hi/mr) | none | - | Project placeholder | n/a | `sample` |
| SAMPLE Placeholder - Pink Bollworm Monitoring Note (en/hi/mr) | none | - | Project placeholder | n/a | `sample` |

## Real sources you need to add (not yet ingested)

| Needed content | Candidate publisher / URL | Licence / terms | Date accessed | Status |
|---|---|---|---|---|
| Crop guides (cotton, soybean, wheat, onion, ...) for Maharashtra | ICAR institutes (https://icar.org.in), state agricultural universities (e.g. MPKV Rahuri, PDKV Akola, VNMKV Parbhani, Dr PDKV), KVK portal (https://kvk.icar.gov.in) | TO VERIFY per document | - | not ingested |
| Pest and disease advisories (highest safety sensitivity) | State agricultural university advisories; CIB&RC / Plant Protection advisories | TO VERIFY; **expert sign-off required before `approved`** | - | not ingested |
| PM-KISAN scheme rules, eligibility, FAQs | https://pmkisan.gov.in | TO VERIFY (Government Open Data Licence - India applies to some portals, confirm per page) | - | not ingested |
| PMFBY (crop insurance) rules | https://pmfby.gov.in | TO VERIFY | - | not ingested |
| State scheme circulars (Maharashtra) | State agriculture department portal | TO VERIFY | - | not ingested |

Prefer documents that already exist in Hindi/Marathi; otherwise add human-reviewed translations as separate `language: mr` /
`language: hi` files with the same `topic`.

## Live data APIs (fetched by tools, never indexed)

| Data | Provider | URL | Terms | Key needed | Status |
|---|---|---|---|---|---|
| Mandi prices | Agmarknet via data.gov.in | https://data.gov.in (verify the resource id in `tools/live.py`), https://agmarknet.gov.in | TO VERIFY (API key + rate limits) | `DATAGOV_API_KEY` | client written, **not run**; mock fixture in use |
| Mandi prices (alt.) | e-NAM | https://enam.gov.in | TO VERIFY | - | not implemented |
| Weather | Open-Meteo | https://open-meteo.com | TO VERIFY (free tier is intended for non-commercial use; attribution required) | none | client written, **not run**; mock fixture in use |
| Agromet advisories | IMD | https://mausam.imd.gov.in | TO VERIFY | - | not implemented |

## Models (licences must be checked before use)

Whisper (MIT code/weights, verify), BGE-M3, multilingual-e5, bge-reranker-v2-m3, NLLB-200 (CC-BY-NC: **non-commercial**, verify),
IndicTrans2 (verify), edge-tts voices (online Microsoft service: terms apply). Record the decision for each model here when chosen.

## Per-document metadata (required by the ingester)

`source, publisher, crop, state, language, season, publication_date, version, licence, approval_status` (+ optional `topic`).
Status values: `pending` -> `approved` | `rejected`; `superseded` is set automatically when a higher `version` of near-identical
content is ingested; `sample` marks placeholders.
