# Data source register

All documents below were downloaded on 2026-12-02 from their publishers' own sites with `scripts/fetch_data.py` (four pmkisan.gov.in
PDFs were fetched with `curl` because the server sends an incomplete TLS chain; certificate verification was **not** disabled).
Raw PDFs are git-ignored; `python scripts/fetch_data.py && python scripts/build_kb.py` rebuilds `data/kb/`. The manifest is
[`data/sources.json`](../data/sources.json).

**Licence status for every row is TO VERIFY.** These are Government of India / ICAR public extension documents on official domains;
none states a reuse licence inside the file, and none has been reviewed by counsel. "approved" below means *technically and editorially
usable for retrieval in this prototype* (readable text, official publisher), **not** legally cleared or agronomist-reviewed.
Pesticide content needs expert sign-off before any real use. Only `approved` documents are retrievable (`ALLOWED_APPROVAL=approved`).
The placeholder sample set (`data/sample/`, status `sample`) is excluded from the default index.

Totals: 24 listed = 16 approved, 7 pending, 1 rejected. Download failures: none (all 24 fetched). Pending/rejected items were
ingested into the store as `pending`/`rejected` only if built into `data/kb`; they are never returned by retrieval.

| File | Source | Publisher | URL | Crop | Lang | Status | Licence / terms | Note |
|---|---|---|---|---|---|---|---|---|
| niphm_cotton.pdf | NIPHM IPM Package: Cotton | National Institute of Plant Health Management (Govt. of India) | https://niphm.gov.in/IPMPackages/Cotton.pdf | cotton | en | `approved` | TO VERIFY | Official Govt. of India / ICAR publication on its own domain. Formal licence not stated in the file: treated as public extension material; confirm terms of reuse. |
| niphm_rice.pdf | NIPHM IPM Package: Rice | National Institute of Plant Health Management (Govt. of India) | https://niphm.gov.in/IPMPackages/Rice.pdf | rice | en | `approved` | TO VERIFY | Official Govt. of India / ICAR publication on its own domain. Formal licence not stated in the file: treated as public extension material; confirm terms of reuse. |
| niphm_wheat.pdf | NIPHM IPM Package: Wheat | National Institute of Plant Health Management (Govt. of India) | https://niphm.gov.in/IPMPackages/Wheat.pdf | wheat | en | `approved` | TO VERIFY | Official Govt. of India / ICAR publication on its own domain. Formal licence not stated in the file: treated as public extension material; confirm terms of reuse. |
| niphm_onion.pdf | NIPHM IPM Package: Onion | National Institute of Plant Health Management (Govt. of India) | https://niphm.gov.in/IPMPackages/Onion.pdf | onion | en | `approved` | TO VERIFY | Official Govt. of India / ICAR publication on its own domain. Formal licence not stated in the file: treated as public extension material; confirm terms of reuse. |
| niphm_tomato.pdf | NIPHM IPM Package: Tomato | National Institute of Plant Health Management (Govt. of India) | https://niphm.gov.in/IPMPackages/Tomato.pdf | tomato | en | `approved` | TO VERIFY | Official Govt. of India / ICAR publication on its own domain. Formal licence not stated in the file: treated as public extension material; confirm terms of reuse. |
| niphm_sugarcane.pdf | NIPHM IPM Package: Sugarcane | National Institute of Plant Health Management (Govt. of India) | https://niphm.gov.in/IPMPackages/Sugarcane.pdf | sugarcane | en | `approved` | TO VERIFY | Official Govt. of India / ICAR publication on its own domain. Formal licence not stated in the file: treated as public extension material; confirm terms of reuse. |
| niphm_redgram.pdf | NIPHM IPM Package: Redgram (Tur) | National Institute of Plant Health Management (Govt. of India) | https://niphm.gov.in/IPMPackages/Redgram.pdf | tur | en | `approved` | TO VERIFY | Official Govt. of India / ICAR publication on its own domain. Formal licence not stated in the file: treated as public extension material; confirm terms of reuse. |
| niphm_maize.pdf | NIPHM IPM Package: Maize | National Institute of Plant Health Management (Govt. of India) | https://niphm.gov.in/IPMPackages/Maize.pdf | maize | en | `approved` | TO VERIFY | Official Govt. of India / ICAR publication on its own domain. Formal licence not stated in the file: treated as public extension material; confirm terms of reuse. |
| pmkisan_guidelines_en.pdf | PM-KISAN Revised Operational Guidelines (English) | Ministry of Agriculture & Farmers Welfare, Govt. of India (pmkisan.gov.in) | https://pmkisan.gov.in/Documents/RevisedPM-KISANOperationalGuidelines(English).pdf | none | en | `approved` | TO VERIFY | Official Govt. of India / ICAR publication on its own domain. Formal licence not stated in the file: treated as public extension material; confirm terms of reuse. |
| pmkisan_faq_revised.pdf | PM-KISAN Revised FAQ | Ministry of Agriculture & Farmers Welfare, Govt. of India (pmkisan.gov.in) | https://pmkisan.gov.in/Documents/RevisedFAQ.pdf | none | en | `approved` | TO VERIFY | Official Govt. of India / ICAR publication on its own domain. Formal licence not stated in the file: treated as public extension material; confirm terms of reuse. |
| pmkisan_faq.pdf | PM-KISAN FAQ | Ministry of Agriculture & Farmers Welfare, Govt. of India (pmkisan.gov.in) | https://pmkisan.gov.in/Documents/FAQPMKISAN.PDF | none | en | `approved` | TO VERIFY | Official Govt. of India / ICAR publication on its own domain. Formal licence not stated in the file: treated as public extension material; confirm terms of reuse. |
| pmkisan_nidhi.pdf | PM-KISAN Samman Nidhi scheme document | Ministry of Agriculture & Farmers Welfare, Govt. of India (pmkisan.gov.in) | https://pmkisan.gov.in/Documents/PMKisanSamanNidhi.PDF | none | en | `approved` | TO VERIFY | Official Govt. of India / ICAR publication on its own domain. Formal licence not stated in the file: treated as public extension material; confirm terms of reuse. |
| pmkisan_hi.pdf | प्रधानमंत्री किसान सम्मान निधि (PM-KISAN, Hindi) | Ministry of Agriculture & Farmers Welfare, Govt. of India (pmkisan.gov.in) | https://pmkisan.gov.in/Documents/प्रधानमंत्री किसान सम्मान निधि.pdf | none | hi | `rejected` | TO VERIFY | Legacy-font PDF: extracted text is unreadable garbage; excluded. |
| icar_field_crops.pdf | ICAR Field Crops | Indian Council of Agricultural Research (icar.org.in) | https://icar.org.in/sites/default/files/Circulars/Field-Crops.pdf | none | en | `approved` | TO VERIFY | Official Govt. of India / ICAR publication on its own domain. Formal licence not stated in the file: treated as public extension material; confirm terms of reuse. |
| pib_pmfby_688.pdf | PIB document 688 (PMFBY related) | Press Information Bureau, Govt. of India | https://static.pib.gov.in/WriteReadData/userfiles/688.pdf | none | en | `approved` | TO VERIFY | 2-page PIB note; limited PMFBY content, verify it is current. |
| cicr_mr_adv_1.pdf | CICR Marathi Weekly Advisory for Cotton, 30 Jul-5 Aug 2026 | ICAR-Central Institute for Cotton Research, Nagpur | https://cicr.org.in/wp-content/uploads/2026/07/Marathi-Eightth-Weekly-Advisory-for-Cotton-30th-July-to-5th-Aug-2026.pdf | cotton | mr | `pending` | TO VERIFY | Official ICAR source, but the PDF text layer is systematically corrupted (e.g. 'ननयममत' for 'नियमित'); needs OCR or manual cleanup before approval. |
| cicr_mr_adv_2.pdf | CICR Marathi Weekly Advisory for Cotton, 23-29 Jul 2026 | ICAR-Central Institute for Cotton Research, Nagpur | https://aiccip.cicr.org.in/wp-content/uploads/2026/07/Marathi-Seventh-Weekly-Advisory-for-Cotton-23th-to-29nd-July-2026.pdf | cotton | mr | `pending` | TO VERIFY | Official ICAR source, but the PDF text layer is systematically corrupted (e.g. 'ननयममत' for 'नियमित'); needs OCR or manual cleanup before approval. |
| cicr_mr_adv_3.pdf | CICR Marathi Weekly Advisory for Cotton, 2-8 Jul 2026 | ICAR-Central Institute for Cotton Research, Nagpur | https://cicr.org.in/wp-content/uploads/2026/07/Marathi_-Fourth-Weekly-Advisory-2nd-to-8th-July-2026.pdf | cotton | mr | `pending` | TO VERIFY | Official ICAR source, but the PDF text layer is systematically corrupted (e.g. 'ननयममत' for 'नियमित'); needs OCR or manual cleanup before approval. |
| cicr_mr_adv_4.pdf | CICR Marathi Weekly Advisory for Cotton, 9-15 Jul 2026 | ICAR-Central Institute for Cotton Research, Nagpur | https://cicr.org.in/wp-content/uploads/2026/07/Marathi-Fifth-Weekly-Advisory-for-Cotton-9th-to-15th-July-2026.pdf | cotton | mr | `pending` | TO VERIFY | Official ICAR source, but the PDF text layer is systematically corrupted (e.g. 'ननयममत' for 'नियमित'); needs OCR or manual cleanup before approval. |
| cicr_mr_adv_5.pdf | CICR Marathi Weekly Advisory for Cotton, 13-19 Aug 2026 | ICAR-Central Institute for Cotton Research, Nagpur | https://cicr.org.in/wp-content/uploads/2026/08/Marathi-10th-Weekly-Advisory-for-Cotton-13th-to-19th-Aug2026-1.pdf | cotton | mr | `pending` | TO VERIFY | Official ICAR source, but the PDF text layer is systematically corrupted (e.g. 'ननयममत' for 'नियमित'); needs OCR or manual cleanup before approval. |
| cicr_guide.pdf | CICR Illustrative guide for integrated management of Cotton Pests, Diseases and Nematodes | ICAR-Central Institute for Cotton Research, Nagpur | https://cicr.org.in/wp-content/uploads/2026/08/CICR_Illustrative-guide-for-integrated-management-for-Cotton-Pests-Diseases-and-Nematodes.pdf | cotton | en | `approved` | TO VERIFY | Official Govt. of India / ICAR publication on its own domain. Formal licence not stated in the file: treated as public extension material; confirm terms of reuse. |
| wheat_iiwbr_nitiforstates.pdf | Wheat Cultivation in India (ICAR-IIWBR Extension Bulletin, hosted by NITI Aayog) | ICAR-IIWBR via NITI Aayog | https://www.nitiforstates.gov.in/public-assets/Best_Practices/compendiums_all/WheatCultivationinIndiaPDF.pdf | wheat | en | `approved` | TO VERIFY | ICAR-IIWBR bulletin hosted by NITI Aayog; extraction includes a ResearchGate-style cover page. |
| mirror_vikaspedia_mh_cotton.pdf | Vikaspedia: Approved Package of Practices for Cotton, Maharashtra (mirror) | Vikaspedia (originating body not stated) | https://static.vikaspedia.in/media/files_en/agriculture/crop-production/package-of-practices/practices-for-maharastra.pdf | cotton | en | `pending` | TO VERIFY | Third-party mirror; originating body and licence unclear. |
| mirror_vikaspedia_ipm_cotton.pdf | Vikaspedia: IPM in Cotton (mirror) | Vikaspedia (originating body not stated) | https://static.vikaspedia.in/media/files_en/agriculture/crop-production/package-of-practices/ipm-in-cotton.pdf | cotton | en | `pending` | TO VERIFY | Third-party mirror; originating body and licence unclear. |

## Live data APIs (fetched by tools, never indexed)

| Data | Provider | Terms | Key | Status |
|---|---|---|---|---|
| Mandi prices | Agmarknet via data.gov.in | TO VERIFY | `DATAGOV_API_KEY` not available | **not run**; labelled MOCK fixture used |
| Weather | Open-Meteo (https://open-meteo.com) | TO VERIFY (free tier is for non-commercial use; attribution) | none | client **ran** against the live API during evaluation |

## Models actually used (licences TO VERIFY before any commercial use)

BAAI/bge-m3, BAAI/bge-reranker-v2-m3, intfloat/multilingual-e5-base, facebook/nllb-200-distilled-600M (**CC-BY-NC: non-commercial**),
faster-whisper tiny/base/small (Systran conversions of OpenAI Whisper), Qwen2.5-7B via Ollama, edge-tts (online Microsoft service, terms apply).
IndicTrans2: **not downloaded** (gated Hugging Face repos, HTTP 401 without accepted licence/token).

## Per-document metadata

`source, publisher, crop, state, language, season, publication_date, version, licence, approval_status` (+ `topic`, `url`). Status:
`pending` -> `approved` | `rejected`; `superseded` set automatically for higher `version` of near-identical content; `sample` = placeholder.
