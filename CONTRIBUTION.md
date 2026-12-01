# Contributing to Pudina Tamil Corpus

Thanks for helping improve the corpus. Please keep changes small, verifiable and local-first.

## Ground rules

- Do not add audio, video or binary media to this repository.
- Do not commit secrets (HF tokens, API keys, credentials).
- Keep `modern` and `traditional` modes strictly separate.
- Preserve the Modern complete-corpus policy and the Traditional **20 MB per-mode limit**.
- Combined corpus size is informational and has no hard cap.
- Only `sentences.jsonl`, `words.jsonl` and `manifest.json` count toward applicable per-mode limits.
- Preserve UTF-8 encoding without BOM, LF line endings and NFC normalization for all data files.
- Never overwrite a correct record to "fit" a size limit — report the issue instead.

## Reporting an issue

Open a GitHub issue with:

- The file and record ID (e.g. `mod_...`, `trd_w_...`)
- The exact text/word in question
- The problem category: duplicate word, invalid Tamil, wrong transliteration, adult content, broken source reference, licence concern, or size-limit concern
- A suggested correction, if you have one

## Proposed changes

1. Fork or branch from `main`.
2. Make changes on a working copy. Keep the original data intact until validation passes.
3. Run the checks below.
4. Commit with a short descriptive message and open a pull request.

## Validation checklist

Run from the repository root:

```powershell
python -m pytest tests/ -q
python scripts/check_file_limits.py --final --verify-no-audio
```

Also verify manually where relevant:

- Every distinct word appears exactly once in its `words.jsonl` (NFC-normalized comparison).
- Word frequencies equal the number of occurrences in accepted sentences.
- All `source_sentence_ids` exist in the matching `sentences.jsonl`.
- Every word has non-empty `transliteration`, `transliteration_status` and `transliteration_model`.
- Sentence and word records use consistent schemas and licences.

## Data conventions

- Word IDs and sentence IDs are deterministic hashes; do not change them unless the underlying word/text changes.
- Keep provenance fields (`source_dataset`, `source_record_id`, `source_url`, `license`) intact.
- If a source carries ShareAlike obligations, keep `redistribution_note` on the record and update `reports/license_report.md`.
- Transliteration currently uses `indic-transliteration/ISO-15919`. Do not claim another model unless it is verified and the records are updated accordingly.

## Transliteration stage

Transliteration refinement is intentionally deferred to the final stage, after Tanglish alternatives are supplied. Please do not bulk-rewrite transliterations without coordinating an update to `transliteration_status`/`transliteration_model` and the transliteration review report.

## Style

- Python: follow existing script style; keep scripts standalone where practical.
- Markdown: concise, tables for metrics, no fabricated results.
- Reports: state the measurement method and the exact numbers observed.
