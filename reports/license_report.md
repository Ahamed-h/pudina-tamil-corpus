# License Report

Generated: 2026-12-01T05:28:52.167648+00:00

| Source | Mode | License | Attribution Requirements | Commercial Use | ShareAlike | Derivative Works | Status | Notes |
|---|---|---|---|---|---|---|---|---|
| AI4Bharat IndicVoices (Tamil) | Modern | CC-BY-4.0 | Credit AI4Bharat, IIT Madras, Bhashini, MeitY, Nilekani Philanthropies; link license | Yes | No | Allowed | **Included** | Gated HF repo; text-only column projection |
| mozhi-ai Tamil Corpus | Traditional | per-row: CC0-1.0 / CC-BY-SA-4.0 / Public Domain / ODC-BY | Preserve row-level `source`, `url`, `license` on every record | Yes | Conditional | Allowed | **Included (primary)** | Streamed, text-only, split into sentences; shipped slice is entirely CC0-1.0 |
| Tamil Wikisource (PD/CC0 pages) | Traditional | CC0-1.0 / Public Domain | Credit Tamil Wikisource / PD-TamilGov where applicable | Yes | No | Allowed | **Configured; not used in final run** | Only 3 PD-old pages exist |
| Project Madurai (PD classical texts) | Traditional | Public Domain | Preserve original Project Madurai attribution header | Yes | No | Allowed | **Configured; not used in final run** | PD verified via FAQ 3.3 + classical-title allowlist |
| Kalaisol Tamil-English Word Graph | Traditional (words) | CC-BY-SA-4.0 | Credit Kalaisol; link license; state changes | Yes | **Yes (SA)** | Allowed (under CC-BY-SA) | **Available; excluded from final data** | `--dictionary kalaisol`; frequency-0 headwords lose to size cap |
| Tamil Wikipedia | Traditional (Fallback) | CC-BY-SA-4.0 | Credit Wikipedia contributors; link license; state changes | Yes | **Yes (SA)** | Allowed (under CC-BY-SA) | **Fallback; not used** | ShareAlike applies if corpus is publicly redistributed |
| Tamil Wiktionary | Reference | CC-BY-SA-4.0 | Credit Wiktionary contributors | Yes | **Yes (SA)** | Allowed | **Not extracted** | Excluded to avoid unnecessary SA obligations |
| University of Madras Tamil Lexicon | N/A | Non-commercial / restricted | N/A | No | N/A | Restricted | **Excluded** | Incompatible with commercial redistribution |
| Lekhani (Udgam Labs) | Tooling | Apache-2.0 | Attribution | Yes | No | Allowed | **Evaluated; Not Used** | Supports Latin->Tamil only; Tamil->Latin not supported |

## Final Traditional Tamil data

18,000 sentences and 10,403 words, all derived from `mozhi-ai/tamil-corpus` rows whose per-row license is **CC0-1.0**. No CC BY-SA material is present in the shipped Traditional data, so there is no ShareAlike obligation. Every sentence record carries the original row's `source`, `url` and `license`.

## Evaluated and excluded

- Internet Archive `*_djvu.txt` Tamil texts — OCR-derived (excluded by direction)
- `nirmalpratheep/TamilTextCorpus` — OCR from Project Madurai PDFs
- `livinNector/tamil_news_dataset` — Tamil news but no license metadata
- `AnanthZeke/tamil_sentences_master_raw`, `oscar_tamil_clean` — no license metadata

## Content safety

All sentences and words passed `content_filter.contains_adult_content()`; rejected records are logged in `logs/traditional_omissions.jsonl` with `reason: "adult_content"`.
