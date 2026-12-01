"""Apply and log high-confidence Pudina corpus corrections."""
from __future__ import annotations

import json
import sys
from pathlib import Path

CORPUS_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CORPUS_ROOT / "scripts"))

from validate_tamil import grapheme_count, normalize_nfc, normalize_whitespace

MODERN_WORD_CORRECTIONS = {
    "போறதனால": "porathanaala",
    "வளையங்கள்": "valaiyangal",
    "என்பது": "enpadhu",
}

MODERN_SENTENCE_OLD_MAPPINGS = {
    "poorathanaala": "porathanaala",
    "poradhanaala": "porathanaala",
    "valaiyangkal": "valaiyangal",
    "enbathu": "enpadhu",
}

TRADITIONAL_SENTENCE_CORRECTIONS = {
    "அந்திம காலத்தை நெருங்கிக் கொண்டிருப்பவர்களை இந்த மண்டபத்துக்குக் கொண்டு வந்து, வலப் புறமாக ஒருக்களித்துப் படுக்கச் செய்தால், பின்னர் அவர்களின் உயிர் பிரியும்போது, உடல் தானாகவே திரும்பி, உயிர் வலக் காது வழியா கப் பிரியும் என்றும் ஆன்மா முக்தி அடையும் என்றும் நம்பிக்கை நிலவுகிறது.": (
        "அந்திம காலத்தை நெருங்கிக் கொண்டிருப்பவர்களை இந்த மண்டபத்துக்குக் கொண்டு வந்து, வலப் புறமாக ஒருக்களித்துப் படுக்கச் செய்தால், பின்னர் அவர்களின் உயிர் பிரியும்போது, உடல் தானாகவே திரும்பி, உயிர் வலக்காது வழியாகப் பிரியும் என்றும் ஆன்மா முக்தி அடையும் என்றும் நம்பிக்கை நிலவுகிறது."
    ),
    "இதை நிறையக் குடும் பங்கள் செய்து வருகின்றன.": (
        "இதை நிறையக் குடும்பங்கள் செய்து வருகின்றன."
    ),
}


def write_jsonl(path: Path, records: list[dict]) -> None:
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    if path.exists():
        path.unlink()
    tmp.rename(path)


def replace_word_in_tanglish(text: str, old: str, new: str) -> str:
    words = text.split()
    punctuation_stripped = words
    return " ".join(new if word.strip(".,!?;:") == old else word for word in punctuation_stripped)


def main() -> None:
    logs = []
    modern_words_path = CORPUS_ROOT / "data" / "modern" / "words.jsonl"
    modern_words = [json.loads(line) for line in modern_words_path.read_text(
        encoding="utf-8"
    ).splitlines() if line.strip()]
    for record in modern_words:
        tamil = record["tamil_word"]
        if tamil in MODERN_WORD_CORRECTIONS:
            old = record.get("tanglish")
            new = MODERN_WORD_CORRECTIONS[tamil]
            record["tanglish"] = new
            record["tanglish_status"] = "canonical_candidate"
            record["tanglish_source"] = "pudina-canonical-review"
            record["review_status"] = "pending_manual"
            logs.append({
                "dataset": "modern/words.jsonl",
                "record_id": record["id"],
                "field": "tanglish",
                "old": old,
                "new": new,
                "status": "corrected",
            })
    write_jsonl(modern_words_path, modern_words)

    modern_sentences_path = CORPUS_ROOT / "data" / "modern" / "sentences.jsonl"
    modern_sentences = [json.loads(line) for line in modern_sentences_path.read_text(
        encoding="utf-8"
    ).splitlines() if line.strip()]
    for record in modern_sentences:
        old = record.get("tanglish", "")
        new = old
        for old, corrected in MODERN_SENTENCE_OLD_MAPPINGS.items():
            new = replace_word_in_tanglish(new, old, corrected)
        if new != old:
            record["tanglish"] = new
            logs.append({
                "dataset": "modern/sentences.jsonl",
                "record_id": record["id"],
                "field": "tanglish",
                "old": old,
                "new": new,
                "status": "word_mapping_refined",
            })
    write_jsonl(modern_sentences_path, modern_sentences)

    traditional_path = CORPUS_ROOT / "data" / "traditional" / "sentences.jsonl"
    traditional = [json.loads(line) for line in traditional_path.read_text(
        encoding="utf-8"
    ).splitlines() if line.strip()]
    for record in traditional:
        old = record["text"]
        new = TRADITIONAL_SENTENCE_CORRECTIONS.get(old)
        if new:
            record["text"] = normalize_nfc(normalize_whitespace(new))
            record["grapheme_count"] = grapheme_count(record["text"])
            record["review_status"] = "reviewed"
            logs.append({
                "dataset": "traditional/sentences.jsonl",
                "record_id": record["id"],
                "field": "text",
                "old": old,
                "new": record["text"],
                "status": "corrected",
            })
    write_jsonl(traditional_path, traditional)

    partial_path = CORPUS_ROOT / "data" / "modern" / "partial_tanglish.jsonl"
    partial_records = [
        json.loads(line)
        for line in partial_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    for record in partial_records:
        if record.get("record_type") == "partial_word":
            tamil = record.get("tamil_word")
            if tamil in MODERN_WORD_CORRECTIONS:
                record["tanglish"] = MODERN_WORD_CORRECTIONS[tamil]
                record["tanglish_status"] = "canonical_candidate"
        elif record.get("record_type") == "partial_sentence":
            for old, corrected in MODERN_SENTENCE_OLD_MAPPINGS.items():
                record["tanglish_text"] = replace_word_in_tanglish(
                    record.get("tanglish_text", ""), old, corrected
                )
    write_jsonl(partial_path, partial_records)

    log_path = CORPUS_ROOT / "logs" / "correction_log.jsonl"
    with log_path.open("w", encoding="utf-8", newline="\n") as f:
        for entry in logs:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    print(f"Applied {len(logs)} correction records.")


if __name__ == "__main__":
    main()
