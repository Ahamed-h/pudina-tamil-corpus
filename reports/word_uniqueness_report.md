# Word Uniqueness Report

Words were rebuilt from the retained sentences using NFC normalization. Every distinct word appears exactly once; no word-count limit was applied.

## Modern Tamil

- Original word records: 10,488
- Original distinct NFC words: 10,488
- Duplicate groups in original: 0
- Extra duplicate records in original: 0
- Reviewed unique words: 45,423
- New words added from sentences: 34,935
- IDs unchanged for previously present words: 10,488
- IDs changed: 0
- Total word occurrences recalculated: 255,890
- Distinct words after NFC dedup: 45,423

Example duplicate groups from the original:

- none found

Uniqueness validation: PASS

## Traditional Tamil

- Original word records: 10,403
- Original distinct NFC words: 10,403
- Duplicate groups in original: 0
- Extra duplicate records in original: 0
- Reviewed unique words: 60,488
- New words added from sentences: 50,086
- IDs unchanged for previously present words: 10,402
- IDs changed: 0
- Total word occurrences recalculated: 196,281
- Distinct words after NFC dedup: 60,488

Example duplicate groups from the original:

- none found

Uniqueness validation: PASS

## Final state after user-approved frequency cap

### Modern Tamil

- Words before cap: 45,423
- Words retained after cap: 7,779
- Words removed by cap: 37,644
- Lowest frequency retained: 3
- Mode size: 19.998 MB (OK 20 MB)
- Validation re-run after cap: sentence_ids_unique=True, word_ids_unique=True, word_records_unique_nfc=True, all_source_refs_exist=True, frequencies_match_sentences=True, transliteration_complete=True, all_sentences_valid=True, no_adult_content=True, encoding_and_nfc=True

### Traditional Tamil

- Words before cap: 60,488
- Words retained after cap: 10,100
- Words removed by cap: 50,388
- Lowest frequency retained: 3
- Mode size: 19.998 MB (OK 20 MB)
- Validation re-run after cap: sentence_ids_unique=True, word_ids_unique=True, word_records_unique_nfc=True, all_source_refs_exist=True, frequencies_match_sentences=True, transliteration_complete=True, all_sentences_valid=True, no_adult_content=True, encoding_and_nfc=True

- Combined size: 39.996 MB (OK 40 MB)

Prior to the cap, retaining every valid unique word required 38.598 MB and 46.256 MB per mode; the cap was applied only after explicit user approval.
