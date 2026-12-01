"""
clean_sentences.py — Sentence cleaning and deduplication for Pudina corpus.

Can be used standalone or imported as a module.

Standalone usage:
    python clean_sentences.py --mode modern
    python clean_sentences.py --mode traditional
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import tempfile
from pathlib import Path
from typing import Generator

CORPUS_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CORPUS_ROOT / "scripts"))
from validate_tamil import (
    clean_text,
    has_tamil_content,
    is_valid_sentence,
    sentence_hash,
)

LOG_DIR = CORPUS_ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_DIR / "clean_sentences.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)


def iter_jsonl(path: Path) -> Generator[dict, None, None]:
    """Iterate records from a JSONL file."""
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as e:
                log.warning(f"Skipping bad JSON line: {e}")


def clean_jsonl_inplace(
    path: Path,
    language_mode: str,
    seen_hashes: set[str] | None = None,
) -> dict:
    """
    Clean and deduplicate a sentences.jsonl file in-place (atomic replace).

    Returns statistics dict.
    """
    if not path.exists():
        log.info(f"No file at {path}, nothing to clean.")
        return {}

    if seen_hashes is None:
        seen_hashes = set()

    stats = {
        "input_records": 0,
        "output_records": 0,
        "rejected_empty": 0,
        "rejected_invalid": 0,
        "rejected_duplicate": 0,
        "cleaned_whitespace": 0,
    }

    cleaned_lines = []

    for record in iter_jsonl(path):
        stats["input_records"] += 1
        text = record.get("text", "")

        if not text or not text.strip():
            stats["rejected_empty"] += 1
            continue

        # Apply full cleaning pipeline
        cleaned = clean_text(text)
        if not cleaned:
            stats["rejected_empty"] += 1
            continue

        # Validate
        valid, reason = is_valid_sentence(cleaned, language_mode=language_mode)
        if not valid:
            stats["rejected_invalid"] += 1
            log.debug(f"Rejected ({reason}): {cleaned[:60]!r}")
            continue

        # Deduplication
        h = sentence_hash(cleaned)
        if h in seen_hashes:
            stats["rejected_duplicate"] += 1
            continue
        seen_hashes.add(h)

        # Update cleaned text
        if cleaned != text:
            record["text"] = cleaned
            stats["cleaned_whitespace"] += 1

        cleaned_lines.append(json.dumps(record, ensure_ascii=False))

    stats["output_records"] = len(cleaned_lines)

    # Atomic write
    _atomic_write_lines(path, cleaned_lines)

    log.info(
        f"Cleaned {path.name}: {stats['input_records']} in → "
        f"{stats['output_records']} out "
        f"(dup={stats['rejected_duplicate']}, "
        f"invalid={stats['rejected_invalid']})"
    )
    return stats


def _atomic_write_lines(path: Path, lines: list[str]) -> None:
    """Write lines atomically: write to temp, then rename."""
    tmp_path = path.with_suffix(".tmp")
    with open(tmp_path, "w", encoding="utf-8", newline="\n") as f:
        for line in lines:
            f.write(line + "\n")
    # On Windows, replace target if it exists
    if path.exists():
        path.unlink()
    tmp_path.rename(path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean Pudina Tamil sentences.")
    parser.add_argument("--mode", choices=["modern", "traditional"], required=True)
    args = parser.parse_args()

    path = CORPUS_ROOT / "data" / args.mode / "sentences.jsonl"
    if not path.exists():
        print(f"File not found: {path}")
        sys.exit(1)

    stats = clean_jsonl_inplace(path, language_mode=args.mode)
    print(f"\nCleaning summary: {stats}")


if __name__ == "__main__":
    main()
