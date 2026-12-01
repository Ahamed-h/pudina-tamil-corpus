# Pudina Tamil Corpus

A local, text-only Tamil corpus for Pudina — an Android-first Tamil typing-learning application.

This repository contains two independent language modes:

- **Modern Tamil** (பேச்சுத் தமிழ்) — spoken/conversational Tamil from AI4Bharat IndicVoices, with everyday Tanglish support.
- **Traditional Tamil** (எழுத்துச் சொல்) — written Tamil from the curated [mozhi-ai Tamil Corpus](https://huggingface.co/datasets/mozhi-ai/tamil-corpus) (IndicCorpV2 news/web text).

No audio is included.

## Corpus summary

| Mode | Sentences | Unique words | Data size |
|---|---:|---:|---:|
| Modern | 15,467 | 45,423 | 40.282 MB |
| Traditional | 17,924 | 10,100 | 19.998 MB |
| **Total** | **33,391** | **mode-specific** | **60.280 MB** |

Sizes use decimal MB (1 MB = 1,000,000 bytes) and include each mode's `sentences.jsonl`, `words.jsonl`, and `manifest.json`.

### Size policy

- **Modern:** no fixed 20 MB cap. Keep the complete sourced corpus; do not truncate records solely to meet a size target.
- **Traditional:** retain the 20 MB per-mode limit unless the project policy is deliberately changed.
- **Combined size:** informational only; there is no 40 MB combined hard cap.
- Size checks must not block a complete Modern corpus because it exceeds 20 MB.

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
├── reports/                 # quality and provenance reports
└── requirements.txt
```

## JSONL schemas

**Sentence records** contain a stable ID, Tamil sentence text, language mode, source/provenance metadata, grapheme count, and review status. Modern records may also carry a Tanglish rendering.

**Word records** contain a stable ID, Tamil word, its Modern Tanglish aid where applicable, frequency, grapheme count, language mode, source sentence references, provenance metadata, and review status.

Tanglish is an everyday pronunciation aid (for example, `eppadi irukka`), not ISO-15919 transliteration. Traditional Tamil remains a separate mode and does not require Tanglish.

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

The final size check permits Modern to exceed 20 MB, checks Traditional against its 20 MB limit, and reports the combined size without enforcing a combined cap.

## Known limitations

- Tamil alphabet coverage and review status should be interpreted from the generated reports; no words should be invented solely to fill coverage gaps.
- Tanglish quality requires linguistic review. Automated matching statistics are not proof that every rendering is natural or correct.
- Source attribution and license metadata must be retained with corpus records.

## Contributing

See [CONTRIBUTION.md](CONTRIBUTION.md).

Keep corpus changes traceable. Do not commit secrets, access tokens, or audio data.
