"""Print structural integrity summary for Pudina JSONL data."""
from __future__ import annotations

import json
import unicodedata
from collections import Counter
from pathlib import Path

CORPUS_ROOT = Path(__file__).resolve().parent.parent


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def main() -> int:
    failed = False
    for mode in ("modern", "traditional"):
        data_dir = CORPUS_ROOT / "data" / mode
        sentences = read_jsonl(data_dir / "sentences.jsonl")
        words = read_jsonl(data_dir / "words.jsonl")
        sentence_ids = [record["id"] for record in sentences]
        word_ids = [record["id"] for record in words]
        sentence_texts = [record["text"] for record in sentences]
        word_texts = [record["tamil_word"] for record in words]

        if len(sentence_ids) != len(set(sentence_ids)):
            failed = True
        if len(word_ids) != len(set(word_ids)):
            failed = True
        if len(sentence_texts) != len(set(sentence_texts)):
            failed = True
        if len(word_texts) != len(set(word_texts)):
            failed = True
        if any(
            unicodedata.normalize("NFC", text) != text
            for text in sentence_texts + word_texts
        ):
            failed = True

        sentence_ids_set = set(sentence_ids)
        bad_refs = sum(
            reference not in sentence_ids_set
            for record in words
            for reference in record.get("source_sentence_ids", [])
        )
        if bad_refs:
            failed = True
        if mode == "modern":
            if any(not record.get("tanglish") for record in sentences):
                failed = True
            if any(not record.get("tanglish") for record in words):
                failed = True

        print(
            f"{mode}: sentences={len(sentences)}, words={len(words)}, "
            f"bad_refs={bad_refs}, "
            f"sentence_licenses={dict(Counter(r.get('license') for r in sentences))}, "
            f"word_licenses={dict(Counter(r.get('license') for r in words))}"
        )

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
