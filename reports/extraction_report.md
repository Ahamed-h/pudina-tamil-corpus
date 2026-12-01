# Extraction Report

Generated: 2026-12-01T05:28:52.166476+00:00

## Summary

| Mode | Sentences | Unique Words | Data Size (MB) | Omitted/Rejected |
|---|---:|---:|---:|---:|
| Modern Tamil | 15,467 | 45,423 | 40.282 MB | 603 |
| Traditional Tamil | 17,924 | 10,100 | 19.998 MB | 1,141 |

## Omission Breakdown

### Modern Tamil (603 logged)
```json
{
  "invalid:too_short_graphemes:1": 275,
  "invalid:too_short_graphemes:2": 308,
  "invalid:insufficient_tamil": 20
}
```

### Traditional Tamil (1,141 logged)
```json
{
  "invalid:too_short_for_traditional:5": 95,
  "invalid:mostly_symbols": 176,
  "invalid:too_short_for_traditional:4": 66,
  "invalid:navigation_phrase:பார்க்க": 517,
  "invalid:insufficient_tamil": 40,
  "invalid:too_many_digits": 61,
  "invalid:navigation_phrase:ஆதாரங்கள்": 16,
  "invalid:too_short_for_traditional:3": 78,
  "invalid:too_short_graphemes:2": 64,
  "invalid:navigation_phrase:குறிப்புகள்": 20,
  "invalid:corrupt_chars": 4,
  "invalid:navigation_phrase:இணைப்புகள்": 2,
  "adult_content": 2
}
```

## Audio Verification
- No audio files were downloaded, decoded, stored, or uploaded.
- IndicVoices extraction used column projection (`select_columns`) excluding all audio fields.