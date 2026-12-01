"""
extract_words.py — Extract unique Tamil words from accepted sentences.jsonl.

Tokenizes accepted sentences, filters incomplete/non-lexical fragments,
deduplicates words per mode, tracks frequency and source_sentence_ids,
computes grapheme_count, and adds optional ISO-15919 transliteration.

Enforces remaining budget under the 20 MB per-mode limit.

Usage:
    python extract_words.py --mode modern
    python extract_words.py --mode traditional
    python extract_words.py --mode all
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import sys
from collections import defaultdict
from pathlib import Path

CORPUS_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CORPUS_ROOT / "scripts"))

from validate_tamil import (
    grapheme_count,
    is_valid_tamil_word,
    make_word_id,
    normalize_nfc,
    tokenize_tamil_words,
)
from check_file_limits import HARD_BYTES, MB, STOP_BYTES, measure_mode_bytes
from content_filter import contains_adult_content

LOG_DIR = CORPUS_ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_DIR / "extract_words.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)

# Cap source_sentence_ids stored per word to keep words.jsonl compact while retaining traceability
MAX_SOURCE_SENTENCE_IDS = 50


def _try_transliterator():
    """Return a Tamil->ISO-15919 transliteration function if indic_transliteration is available."""
    try:
        from indic_transliteration import sanscript
        from indic_transliteration.sanscript import transliterate

        def _tx(word: str) -> tuple[str | None, str, str | None]:
            try:
                out = transliterate(word, sanscript.TAMIL, sanscript.ISO)
                return out, "auto", "indic-transliteration/ISO-15919"
            except Exception:
                return None, "pending", None

        return _tx
    except ImportError:
        log.warning("indic-transliteration not available; transliteration will remain null/pending.")
        return lambda _w: (None, "pending", None)


def extract_words_for_mode(
    mode: str,
    skip_transliteration: bool = False,
    dictionary: str = "none",
    dictionary_limit: int = 5000,
) -> dict:
    """Extract words from data/<mode>/sentences.jsonl into data/<mode>/words.jsonl."""
    data_dir = CORPUS_ROOT / "data" / mode
    sentences_path = data_dir / "sentences.jsonl"
    words_path = data_dir / "words.jsonl"

    if not sentences_path.exists():
        log.error(f"Sentences file not found: {sentences_path}")
        return {"mode": mode, "error": "sentences_not_found"}

    tx_fn = (lambda _w: (None, "pending", None)) if skip_transliteration else _try_transliterator()

    word_agg: dict[str, dict] = {}
    total_tokens = 0
    rejected_tokens = 0
    sentences_read = 0

    with open(sentences_path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue

            sentences_read += 1
            sent_id = rec.get("id", "")
            text = normalize_nfc(rec.get("text", ""))
            src_ds = rec.get("source_dataset", "")
            src_url = rec.get("source_url", "")
            lic = rec.get("license", "")

            tokens = tokenize_tamil_words(text)
            for tok in tokens:
                tok = normalize_nfc(tok)
                if not is_valid_tamil_word(tok):
                    rejected_tokens += 1
                    continue
                total_tokens += 1

                entry = word_agg.get(tok)
                if entry is None:
                    word_agg[tok] = {
                        "word": tok,
                        "frequency": 1,
                        "source_sentence_ids": [sent_id] if sent_id else [],
                        "source_dataset": src_ds,
                        "source_url": src_url,
                        "license": lic,
                    }
                else:
                    entry["frequency"] += 1
                    if sent_id and len(entry["source_sentence_ids"]) < MAX_SOURCE_SENTENCE_IDS:
                        if sent_id not in entry["source_sentence_ids"]:
                            entry["source_sentence_ids"].append(sent_id)

    # Optional dictionary enrichment: Tamil headwords from the CC BY-SA
    # Kalaisol lexical resource. Capped and flagged; corpus-derived words keep
    # priority because they have frequency >= 1 and sort first.
    dictionary_words_added = 0
    if dictionary == "kalaisol":
        try:
            from datasets import load_dataset

            ds = load_dataset(
                "godisai-in/kalaisol-tamil-dataset", "words",
                split="train", streaming=True,
            )
            candidates: list[str] = []
            for row in ds:
                if row.get("lang") != "ta" or not row.get("headword"):
                    continue
                w = normalize_nfc((row.get("text") or "").strip())
                if not is_valid_tamil_word(w) or contains_adult_content(w):
                    continue
                candidates.append(w)
            candidates.sort(key=lambda w: hashlib.sha256(w.encode("utf-8")).hexdigest())
            for w in candidates[:dictionary_limit]:
                if w in word_agg:
                    continue
                word_agg[w] = {
                    "word": w,
                    "frequency": 0,
                    "source_sentence_ids": [],
                    "source_dataset": "Kalaisol-TamilDictionary",
                    "source_url": "https://huggingface.co/datasets/godisai-in/kalaisol-tamil-dataset",
                    "license": "CC-BY-SA-4.0",
                    "redistribution_note": "ShareAlike: CC BY-SA 4.0",
                }
                dictionary_words_added += 1
            log.info(f"Added {dictionary_words_added} dictionary headwords (cap {dictionary_limit}).")
        except Exception as e:
            log.warning(f"Dictionary enrichment unavailable: {e}")

    # Sort deterministically: highest frequency first, then word codepoint order
    sorted_words = sorted(
        word_agg.values(),
        key=lambda e: (-e["frequency"], e["word"]),
    )

    # Measure remaining budget for words.jsonl.
    # Modern is complete-corpus policy; Traditional retains the 20 MB per-mode limit.
    sent_bytes = sentences_path.stat().st_size
    reserve_bytes = 500_000 if mode == "traditional" else 0
    max_words_bytes = (
        max(0, HARD_BYTES - sent_bytes - reserve_bytes)
        if mode == "traditional"
        else None
    )

    written_words = 0
    omitted_words = 0
    bytes_written = 0
    tmp_path = words_path.with_suffix(".tmp")

    with open(tmp_path, "w", encoding="utf-8", newline="\n") as out_f:
        for entry in sorted_words:
            w = entry["word"]
            tx_val, tx_status, tx_model = tx_fn(w)
            record = {
                "id": make_word_id(mode, w),
                "tamil_word": w,
                "transliteration": tx_val,
                "transliteration_status": tx_status,
                "transliteration_model": tx_model,
                "frequency": entry["frequency"],
                "grapheme_count": grapheme_count(w),
                "language_mode": mode,
                "source_sentence_ids": entry["source_sentence_ids"],
                "source_dataset": entry["source_dataset"],
                "source_url": entry["source_url"],
                "license": entry["license"],
                "review_status": "pending",
            }
            if entry.get("redistribution_note"):
                record["redistribution_note"] = entry["redistribution_note"]
            line_bytes = (json.dumps(record, ensure_ascii=False) + "\n").encode("utf-8")
            if max_words_bytes is not None and bytes_written + len(line_bytes) > max_words_bytes:
                omitted_words += 1
                continue
            out_f.write(line_bytes.decode("utf-8"))
            bytes_written += len(line_bytes)
            written_words += 1

    if words_path.exists():
        words_path.unlink()
    tmp_path.rename(words_path)

    stats = {
        "mode": mode,
        "sentences_read": sentences_read,
        "total_word_occurrences": total_tokens,
        "rejected_tokens": rejected_tokens,
        "unique_words_found": len(sorted_words),
        "dictionary_words_added": dictionary_words_added,
        "unique_words_written": written_words,
        "words_omitted_size_limit": omitted_words,
        "words_file_bytes": bytes_written,
        "words_file_mb": round(bytes_written / MB, 3),
    }
    log.info(f"[{mode}] Word extraction complete: {stats}")
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract Tamil words from accepted sentences.")
    parser.add_argument("--mode", choices=["modern", "traditional", "all"], default="all")
    parser.add_argument("--skip-transliteration", action="store_true")
    parser.add_argument("--dictionary", choices=["kalaisol", "none"], default="none")
    parser.add_argument("--dictionary-limit", type=int, default=5000)
    args = parser.parse_args()

    modes = ["modern", "traditional"] if args.mode == "all" else [args.mode]
    for m in modes:
        stats = extract_words_for_mode(
            m,
            skip_transliteration=args.skip_transliteration,
            dictionary=args.dictionary if m == "traditional" else "none",
            dictionary_limit=args.dictionary_limit,
        )
        print(f"\n=== Word Extraction ({m}) ===")
        for k, v in stats.items():
            print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
