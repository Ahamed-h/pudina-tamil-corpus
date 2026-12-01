# Tanglish Mapping Report

Generated: 2026-12-01
Repository: `Ahamed-h/pudina-tamil-corpus`
Base commit reviewed: `b07bdfe92aa30ec87f532697cce049c8b50ad0cf`
Author: `Ahamed-h <ahamedh2003@gmail.com>`
Commit date: 2026-12-01T10:18:27+05:30
Commit subject: `Map modern Tamil words and sentences to user-supplied Tanglish`

This report documents the Tanglish mapping commit, fetched from `origin/main`,
and validation performed against the current repository state. Later commits on
`main` updated the Modern manifest and size policy; this report reflects those
updates. No data was regenerated or re-extracted for this report.

## Commit contents

`git show --stat b07bdfe`:

| File | Change |
|---|---:|
| `data/modern/sentences.jsonl` | 30,934 lines changed |
| `data/modern/words.jsonl` | 15,558 lines changed |
| `tanglish_mapping_stats.json` | 18 lines added |

Total: 3 files changed, 23,264 insertions, 23,246 deletions.

The commit replaced the modern corpus's literal ISO-15919 transliteration with
user-supplied Tanglish from `C:\Users\AhamedH\Downloads\modern_tanglish.jsonl`.
Traditional Tamil was not changed.

## Mapping results

| Metric | Value |
|---|---:|
| Modern word records with Tanglish | 7,779 |
| Modern sentence records with Tanglish | 15,467 |
| Sentences fully mapped (`tanglish_status: full`) | 2,193 |
| Sentences partially mapped (`tanglish_status: partial`) | 13,274 |
| Tamil tokens replaced with Tanglish | 207,441 |
| Tamil tokens left unchanged (no mapping supplied) | 48,449 |
| Empty Tanglish values | 0 |
| Duplicate sentence IDs | 0 |
| Duplicate word IDs | 0 |
| Bad source-sentence references | 0 |
| Word frequency mismatches | 0 |
| Encoding / JSON problems | 0 |

All 7,779 words in `data/modern/words.jsonl` matched a Tanglish entry exactly.
Unmapped sentence tokens were left as Tamil, and each sentence was marked
`full` or `partial` via `tanglish_status`.

## Validation

| Check | Command | Result |
|---|---|---|
| Test suite | `python -m pytest tests/ -q --tb=short` | 20 passed, exit 0 |
| Size policy and audio | `python scripts/check_file_limits.py --final --verify-no-audio` | exit 0 |

Audio verification passed: no audio files in the corpus.

### Storage

| Mode | Sentences file | Words file | Manifest | Total | Applicable policy |
|---|---:|---:|---:|---:|---|
| Modern | 16.204 MB | 7.221 MB | 0.001 MB | **23.426 MB** | No fixed cap; complete corpus retained |
| Traditional | 12.008 MB | 7.989 MB | 0.001 MB | **19.998 MB** | 20 MB hard limit satisfied |
| **Combined** | — | — | — | **43.424 MB** | Informational; no hard cap |

Modern exceeds 20 MB because the Tanglish fields were added and the project
policy was deliberately updated to keep the complete Modern corpus instead of
truncating it. The current size check passes all applicable limits.

## Conclusion

The Tanglish mapping is complete and internally consistent: every modern word
has Tanglish, all sentence references and frequencies are valid, and all tests
pass. The larger Modern corpus is now an accepted policy decision, documented in
`README.md` and the Modern manifest.

## Re-verification against `words.jsonl` as source of truth

Rebuilt every modern sentence's `tanglish` field using `data/modern/words.jsonl`
as the sole mapping source (7,779 word records). Result: **0 sentence records
changed** — the existing mappings were already consistent with the word corpus.

| Metric | Value |
|---|---:|
| Sentences checked | 15,467 |
| Sentences changed | 0 |
| Tokens mapped from word corpus | 207,441 |
| Tokens without a word-corpus match (left as Tamil) | 48,449 |
| Fully mapped sentences | 2,193 |
| Partially mapped sentences | 13,274 |
| Duplicate sentence IDs | 0 |
| Bad source references | 0 |
| Frequency mismatches | 0 |
| Encoding problems | 0 |

Evidence: `tanglish_sentence_mapping_stats.json`.
