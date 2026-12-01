"""Build complete word inventories separately from runtime word subsets."""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
import sys

CORPUS_ROOT = Path(__file__).resolve().parent.parent
DATA_ROOT = CORPUS_ROOT / "data"
TAMIL_TOKEN = re.compile(r"[\u0B80-\u0BFF]+")
sys.path.insert(0, str(CORPUS_ROOT / "scripts"))
from validate_tamil import grapheme_count, is_valid_tamil_word, normalize_nfc


def make_word_id(mode: str, word: str) -> str:
    import hashlib
    prefix = "mod" if mode == "modern" else "trd"
    digest = hashlib.sha256(f"{mode}:{word}".encode("utf-8")).hexdigest()
    return f"{prefix}_w_{digest[:12]}"


def build_inventory(mode: str) -> tuple[int, int]:
    data_dir = DATA_ROOT / mode
    sentence_path = data_dir / "sentences.jsonl"
    sentences = [
        json.loads(line)
        for line in sentence_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    aggregate: dict[str, dict] = {}
    for sentence in sentences:
        sent_id = sentence["id"]
        for raw_word in TAMIL_TOKEN.findall(sentence["text"]):
            word = normalize_nfc(raw_word)
            if not is_valid_tamil_word(word):
                continue
            entry = aggregate.setdefault(word, {
                "frequency": 0,
                "source_sentence_ids": [],
                "source_dataset": sentence["source_dataset"],
                "source_url": sentence["source_url"],
                "license": sentence["license"],
            })
            entry["frequency"] += 1
            if sent_id not in entry["source_sentence_ids"] and len(entry["source_sentence_ids"]) < 50:
                entry["source_sentence_ids"].append(sent_id)

    out_path = data_dir / "complete_words.jsonl"
    tmp_path = data_dir / "complete_words.tmp"
    ordered = sorted(aggregate.items(), key=lambda item: (-item[1]["frequency"], item[0]))
    with tmp_path.open("w", encoding="utf-8", newline="\n") as f:
        for word, entry in ordered:
            record = {
                "id": make_word_id(mode, word),
                "tamil_word": word,
                "frequency": entry["frequency"],
                "grapheme_count": grapheme_count(word),
                "language_mode": mode,
                "source_sentence_ids": entry["source_sentence_ids"],
                "source_dataset": entry["source_dataset"],
                "source_url": entry["source_url"],
                "license": entry["license"],
                "review_status": "pending",
                "dataset_role": "complete_source_inventory",
            }
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    if out_path.exists():
        out_path.unlink()
    tmp_path.rename(out_path)
    return len(ordered), sum(entry["frequency"] for _, entry in ordered)


def main() -> None:
    for mode in ("modern", "traditional"):
        unique, occurrences = build_inventory(mode)
        print(f"{mode}: complete inventory {unique:,} unique words, {occurrences:,} occurrences")


if __name__ == "__main__":
    main()
