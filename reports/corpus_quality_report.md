# Pudina Tamil Corpus — Quality Review

Reviewed on the working copy; the original corpus remains untouched and backed up.
No fresh extraction was performed. All figures come from the existing JSONL data.

## Modern Tamil

- Sentences before review: 15,500
- Sentences retained: 15,467
- Sentences removed (clear quality issues): 33
- Unique words after rebuilding from retained sentences: 45,423
- Data-file size: 38.598 MB (OVER 20 MB mode limit)

### Removal reasons

| Reason | Count |
|---|---:|
| latin_heavy | 33 |

### Observations retained (not removed)

- No terminal punctuation: 15,500 (valid conversational/ASR style is preserved)
- Very long sentences (>400 graphemes): 0

Examples of removed records:

- `latin_heavy` — mod_374d33977786149b: ஆ <unintelligible> சேரிண்ணா சாத்துக்குடி எவ்ளோண்ணா
- `latin_heavy` — mod_2111ef7ba295009f: ஆம் சொல்லுங்கள் மேடம் என்ன மேம் என்ன <unintelligible>
- `latin_heavy` — mod_4120462e60357daa: ஓகே <unintelligible> தேங்க்யூ

### Validation

| Check | Result |
|---|---|
| sentence_ids_unique | True |
| word_ids_unique | True |
| word_records_unique_nfc | True |
| all_source_refs_exist | True |
| bad_source_ref_count | 0 |
| frequencies_match_sentences | True |
| frequency_mismatch_count | 0 |
| transliteration_complete | True |
| all_sentences_valid | True |
| no_adult_content | True |
| encoding_and_nfc | True |
| encoding_problems | [] |

## Traditional Tamil

- Sentences before review: 18,000
- Sentences retained: 17,924
- Sentences removed (clear quality issues): 76
- Unique words after rebuilding from retained sentences: 60,488
- Data-file size: 46.256 MB (OVER 20 MB mode limit)

### Removal reasons

| Reason | Count |
|---|---:|
| latin_heavy | 66 |
| url_or_email | 15 |

### Observations retained (not removed)

- No terminal punctuation: 666 (valid conversational/ASR style is preserved)
- Very long sentences (>400 graphemes): 18

Examples of removed records:

- `latin_heavy` — trd_bf36559dac6b64e8: [[படிமம்ஃKipling swastika.svg|right|framed|இடதுபுறம் திரும்பியிருக்கும் ஸ்வஸ்த்திக்கா]]
- `latin_heavy` — trd_b9d999af6181c704: சிறுக்கி சீனி கட்டி சிணுங்கி சிங்காரி பாடல் வரிகள் தமிழ் மொழியில்.In Tamil, Siriki Song mu
- `latin_heavy` — trd_7b617b1dacea6f06: | UngalKural: Tamil News | News in tamil | Tamil News Live | Breaking News Headlines, Late
- `url_or_email` — trd_7796cf753ed6f986: எனவே https://tnepass.tnega.org /#/user/pass என்ற இணையதளம் மூலம் இ - பாஸ் பெறலாம்.இவ்வாறு த
- `url_or_email` — trd_c3db99adb45e5ee6: மட்டக்களப்பின் கடலோர பகுதியில் வாழும் ஆதிக்குடி சமூகத்தினர் வறுமையில் வாடுவதுடன் ஊட்டச்சத்
- `url_or_email` — trd_a851c5383ec4e18a: "https://ta.wikipedia.org/w/index.php?title=மொழிமுதல்_குற்றியலுகரம்&oldid=2746348" இருந்து

### Validation

| Check | Result |
|---|---|
| sentence_ids_unique | True |
| word_ids_unique | True |
| word_records_unique_nfc | True |
| all_source_refs_exist | True |
| bad_source_ref_count | 0 |
| frequencies_match_sentences | True |
| frequency_mismatch_count | 0 |
| transliteration_complete | True |
| all_sentences_valid | True |
| no_adult_content | True |
| encoding_and_nfc | True |
| encoding_problems | [] |

## Storage

- Combined reviewed data: 84.855 MB (limit 40 MB: EXCEEDED)
- Both word files were rebuilt with no count cap, so retaining every valid unique word pushes both modes and the combined corpus over the existing size limits. This is reported, not silently fixed; the original corpus remains within limits.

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
