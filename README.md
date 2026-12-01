# Pudina Tamil Corpus

A local, text-only Tamil corpus for Pudina — an Android-first Tamil typing-learning application.

This repository contains the **reviewed corpus** with two independent language modes:

- **Modern Tamil** (பேச்சுத் தமிழ்) — spoken/conversational Tamil from AI4Bharat IndicVoices.
- **Traditional Tamil** (எழுத்துச் சொல்) — written Tamil from the curated [mozhi-ai Tamil Corpus](https://huggingface.co/datasets/mozhi-ai/tamil-corpus) (IndicCorpV2 news/web text, streamed and split into sentences).

No audio is included. No cloud uploads or automated extraction run from this repository.

## Corpus summary

| Mode | Sentences | Unique words | Data size |
|---|---:|---:|---:|
| Modern | 15,467 | 7,779 | 19.998 MB |
| Traditional | 17,924 | 10,100 | 19.998 MB |
| **Total** | **33,391** | **17,879** | **39.996 MB** |

Size limits (decimal MB, 1 MB = 1,000,000 bytes): 20 MB per mode, 40 MB combined. Only `sentences.jsonl`, `words.jsonl` and `manifest.json` count toward these limits.

## Folder structure

```
pudina-tamil-corpus/
├── data/
│   ├── modern/
│   │   ├── sentences.jsonl
│   │   ├── words.jsonl
│   │   └── manifest.json
│   ├── traditional/
│   │   ├── sentences.jsonl
│   │   ├── words.jsonl
│   │   └── manifest.json
│   └── shared/
│       └── source_registry.json
├── scripts/                 # extraction, validation and report tooling
├── tests/                   # pytest suite
├── reports/                 # quality, uniqueness, alphabet and transliteration reports
├── review_summary.json      # final review figures and validation results
├── review_details.json      # detailed review evidence
└── requirements.txt
```

## JSONL schemas

**Sentence record** (`sentences.jsonl`):
```json
{
  "id": "mod_...",
  "text": "தமிழ் உரை",
  "language_mode": "modern",
  "source_dataset": "...",
  "source_record_id": "...",
  "source_url": "...",
  "license": "...",
  "grapheme_count": 0,
  "review_status": "pending"
}
```

**Word record** (`words.jsonl`):
```json
{
  "id": "mod_w_...",
  "tamil_word": "தமிழ்",
  "transliteration": "...",
  "transliteration_status": "auto",
  "transliteration_model": "indic-transliteration/ISO-15919",
  "frequency": 0,
  "grapheme_count": 0,
  "language_mode": "modern",
  "source_sentence_ids": ["..."],
  "source_dataset": "...",
  "source_url": "...",
  "license": "...",
  "review_status": "pending"
}
```

## Setup

Python 3.14+ is recommended.

```powershell
pip install -r requirements.txt
```

## Validation

```powershell
python -m pytest tests/ -q
python scripts/check_file_limits.py --final --verify-no-audio
```

Expected: all tests pass, both modes ≤ 20 MB, combined ≤ 40 MB, and no audio files present.

## Reports

- `reports/corpus_quality_report.md` — sentence/word quality findings and removals
- `reports/word_uniqueness_report.md` — duplicate analysis and final counts
- `reports/tamil_alphabet_coverage_report.md` — 246-letter coverage per mode, missing letters, ஆய்த எழுத்து (ஃ)
- `reports/transliteration_review_report.md` — transliteration accuracy and manual-review queue
- `reports/license_report.md` — source licences and provenance

## Known limitations

- Tamil alphabet coverage is not complete; missing 246-letter combinations are documented per mode. No words were invented to fill gaps.
- Transliteration is generated with `indic-transliteration/ISO-15919` and is preserved as-is. Systematic mapping deviations are listed for a final manual/Tanglish review stage.
- The frequency cap removed lower-frequency unique words to satisfy the hard 20 MB per-mode limit.

## Contributing

See [CONTRIBUTION.md](CONTRIBUTION.md).

Keep everything local unless the change is intentionally pushed to this repository. Do not commit secrets, HF tokens, or audio data.
