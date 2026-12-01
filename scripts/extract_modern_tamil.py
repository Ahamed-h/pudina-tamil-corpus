"""
extract_modern_tamil.py — Extract Modern Tamil sentences from AI4Bharat IndicVoices.

Streams the Tamil config using text-only column projection (no audio ever fetched).
Writes sentences.jsonl in batches. Enforces the 20 MB per-mode hard limit.
Supports resuming from checkpoint.

Usage:
    python extract_modern_tamil.py [--resume] [--batch-size 200] [--max-sentences 35000]

Environment:
    HF_TOKEN — HuggingFace access token (required, gated dataset)
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator

CORPUS_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CORPUS_ROOT / "scripts"))

from validate_tamil import (
    clean_text,
    grapheme_count,
    is_valid_sentence,
    make_sentence_id,
    sentence_hash,
)
from check_file_limits import (
    CheckResult,
    MB,
    HARD_BYTES,
    STOP_BYTES,
    WARN_BYTES,
    check_before_write,
    measure_mode_bytes,
    should_stop_extraction,
)

LOG_DIR = CORPUS_ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)
DATA_DIR = CORPUS_ROOT / "data" / "modern"
DATA_DIR.mkdir(parents=True, exist_ok=True)

SENTENCES_PATH = DATA_DIR / "sentences.jsonl"
CHECKPOINT_DIR = Path(os.environ.get("TEMP", "/tmp")) / "pudina-cache" / "checkpoints"
CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
CHECKPOINT_PATH = CHECKPOINT_DIR / "modern_checkpoint.json"

OMISSION_LOG = LOG_DIR / "modern_omissions.jsonl"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_DIR / "extract_modern.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)

SOURCE_ID = "IndicVoices-Tamil"
SOURCE_URL = "https://huggingface.co/datasets/ai4bharat/IndicVoices"
LICENSE = "CC-BY-4.0"
LANGUAGE_MODE = "modern"

# Text columns to fetch (audio excluded)
SELECT_COLS = [
    "normalized", "speaker_id", "gender", "age_group",
    "district", "state", "scenario", "task_name", "duration",
]

# Sentences.jsonl target: stop batches at 12 MB to leave headroom for words.jsonl
SENTENCE_FILE_STOP_BYTES = 12 * MB  # stop adding sentences when file hits 12 MB
SENTENCE_FILE_HARD_BYTES = 14 * MB  # never exceed 14 MB for sentences.jsonl alone

# Diversity buckets: (scenario, district) → count
# We round-robin across buckets to ensure variety.
_bucket_counts: dict[str, int] = defaultdict(int)


def load_checkpoint() -> dict:
    """Load extraction checkpoint, or return empty default."""
    if CHECKPOINT_PATH.exists():
        try:
            with open(CHECKPOINT_PATH, encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            log.warning(f"Could not read checkpoint: {e}")
    return {
        "mode": LANGUAGE_MODE,
        "records_seen": 0,
        "records_written": 0,
        "seen_hashes": [],
        "sentence_file_bytes": 0,
        "completed": False,
        "timestamp": None,
    }


def save_checkpoint(cp: dict) -> None:
    """Save checkpoint atomically."""
    tmp = CHECKPOINT_PATH.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cp, f, ensure_ascii=False, indent=2)
    if CHECKPOINT_PATH.exists():
        CHECKPOINT_PATH.unlink()
    tmp.rename(CHECKPOINT_PATH)


def log_omission(record_id: str, text: str, reason: str) -> None:
    """Append an omission record to the omissions log."""
    entry = {
        "source_record_id": record_id,
        "text_preview": text[:80] if text else "",
        "reason": reason,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    with open(OMISSION_LOG, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _bucket_key(record: dict) -> str:
    """Generate diversity bucket key from record metadata."""
    scenario = str(record.get("scenario") or "unknown").lower().replace(" ", "_")
    district = str(record.get("district") or "unknown").lower().replace(" ", "_")
    return f"{scenario}|{district}"


def _select_cols_from_record(record: dict) -> list[str]:
    """Get available text columns from a record."""
    return [c for c in SELECT_COLS if c in record]


def stream_records(token: str) -> Generator[dict, None, None]:
    """Stream IndicVoices Tamil records with text-only column projection."""
    from datasets import load_dataset

    log.info("Opening IndicVoices Tamil stream (text columns only)...")
    ds = load_dataset(
        "ai4bharat/IndicVoices",
        "tamil",
        split="train",
        streaming=True,
        token=token,
        trust_remote_code=False,
    )

    # Discover available columns from features WITHOUT iterating/decoding audio
    available = list(ds.features.keys()) if ds.features else []
    log.info(f"Dataset columns: {available}")

    # Audio columns – confirmed never selected
    audio_cols = [c for c in available if "audio" in c.lower()]
    log.info(f"Audio columns (NOT selected, never fetched): {audio_cols}")

    actual_select = [c for c in SELECT_COLS if c in available]
    log.info(f"Projecting to: {actual_select}")

    ds = ds.select_columns(actual_select)
    yield from ds


def build_sentence_record(record: dict, raw_text: str, cleaned_text: str) -> dict:
    """Build a sentence JSONL record from a stream record."""
    spk = str(record.get("speaker_id") or "")
    task = str(record.get("task_name") or "")
    # Deterministic source record ID
    source_record_id = f"iv_{spk}_{task}"

    return {
        "id": make_sentence_id(LANGUAGE_MODE, source_record_id, cleaned_text),
        "text": cleaned_text,
        "language_mode": LANGUAGE_MODE,
        "source_dataset": SOURCE_ID,
        "source_record_id": source_record_id,
        "source_url": SOURCE_URL,
        "license": LICENSE,
        "speaker_id": spk or None,
        "scenario": str(record.get("scenario") or "") or None,
        "district": str(record.get("district") or "") or None,
        "state": str(record.get("state") or "") or None,
        "grapheme_count": grapheme_count(cleaned_text),
        "review_status": "pending",
    }


def atomic_append_lines(path: Path, lines: list[str]) -> None:
    """Append lines to a JSONL file (Windows-safe)."""
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        for line in lines:
            f.write(line + "\n")


def extract(token: str, resume: bool, batch_size: int, max_sentences: int) -> dict:
    """Main extraction loop."""
    cp = load_checkpoint() if resume else {
        "mode": LANGUAGE_MODE,
        "records_seen": 0,
        "records_written": 0,
        "seen_hashes": [],
        "sentence_file_bytes": 0,
        "completed": False,
        "timestamp": None,
    }

    if cp.get("completed"):
        log.info("Checkpoint says extraction already completed. Use --resume to continue from checkpoint or delete checkpoint to restart.")
        return cp

    seen_hashes: set[str] = set(cp.get("seen_hashes", []))
    records_seen: int = cp["records_seen"]
    records_written: int = cp["records_written"]

    # If not resuming, clear the sentences file
    if not resume and SENTENCES_PATH.exists():
        log.info("Clearing existing sentences.jsonl for fresh extraction.")
        SENTENCES_PATH.unlink()

    stats = {
        "records_inspected": 0,
        "rejected_empty": 0,
        "rejected_invalid": 0,
        "rejected_duplicate": 0,
        "rejected_size_limit": 0,
        "accepted": 0,
        "batches_written": 0,
        "stop_reason": None,
    }

    batch: list[str] = []
    batch_num = 0
    start_time = time.time()

    log.info(f"Starting extraction. resume={resume}, batch_size={batch_size}")
    log.info(f"Sentences file stop at: {SENTENCE_FILE_STOP_BYTES / MB:.1f} MB")

    try:
        for raw_record in stream_records(token):
            stats["records_inspected"] += 1
            records_seen += 1

            # Skip already-processed records if resuming
            if resume and records_seen <= cp.get("records_seen", 0):
                continue

            # Get the normalized text field
            normalized = raw_record.get("normalized") or raw_record.get("text") or ""
            normalized = str(normalized).strip()

            if not normalized:
                stats["rejected_empty"] += 1
                continue

            # Clean
            cleaned = clean_text(normalized)
            if not cleaned:
                stats["rejected_empty"] += 1
                continue

            # Validate
            valid, reason = is_valid_sentence(cleaned, language_mode=LANGUAGE_MODE)
            if not valid:
                stats["rejected_invalid"] += 1
                log_omission(str(records_seen), cleaned, f"invalid:{reason}")
                continue

            # Deduplication
            h = sentence_hash(cleaned)
            if h in seen_hashes:
                stats["rejected_duplicate"] += 1
                continue
            seen_hashes.add(h)

            # Build record
            sr = build_sentence_record(raw_record, normalized, cleaned)
            batch.append(json.dumps(sr, ensure_ascii=False))

            # Diversity tracking
            bk = _bucket_key(raw_record)
            _bucket_counts[bk] += 1

            # Write batch when full
            if len(batch) >= batch_size:
                batch_num += 1
                batch_bytes = sum(len((l + "\n").encode("utf-8")) for l in batch)

                # Check sentence file size limit (not full mode size yet)
                current_sf_size = SENTENCES_PATH.stat().st_size if SENTENCES_PATH.exists() else 0
                if current_sf_size + batch_bytes > SENTENCE_FILE_HARD_BYTES:
                    stats["rejected_size_limit"] += len(batch)
                    for line in batch:
                        try:
                            rec = json.loads(line)
                            log_omission(rec.get("id", ""), rec.get("text", ""), "sentence_file_limit")
                        except Exception:
                            pass
                    stats["stop_reason"] = "sentence_file_hard_limit"
                    batch = []
                    break

                atomic_append_lines(SENTENCES_PATH, batch)
                stats["accepted"] += len(batch)
                records_written += len(batch)
                stats["batches_written"] += 1
                batch = []

                current_sf_size = SENTENCES_PATH.stat().st_size if SENTENCES_PATH.exists() else 0
                elapsed = time.time() - start_time
                log.info(
                    f"Batch {batch_num}: {records_written} sentences written, "
                    f"sentences.jsonl={current_sf_size/MB:.2f} MB, "
                    f"seen={records_seen}, elapsed={elapsed:.0f}s"
                )

                # Save checkpoint every 10 batches
                if batch_num % 10 == 0:
                    cp.update({
                        "records_seen": records_seen,
                        "records_written": records_written,
                        "seen_hashes": list(seen_hashes)[:50000],  # cap to avoid huge file
                        "sentence_file_bytes": current_sf_size,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    })
                    save_checkpoint(cp)

                # Stop at soft limit
                if current_sf_size >= SENTENCE_FILE_STOP_BYTES:
                    stats["stop_reason"] = "sentence_file_soft_limit"
                    log.info(f"Sentences.jsonl reached {current_sf_size/MB:.2f} MB stop threshold. Stopping extraction.")
                    break

                # Hard guard on max_sentences
                if records_written >= max_sentences:
                    stats["stop_reason"] = "max_sentences_reached"
                    log.info(f"Reached max_sentences={max_sentences}. Stopping.")
                    break

        # Write remaining partial batch
        if batch:
            current_sf_size = SENTENCES_PATH.stat().st_size if SENTENCES_PATH.exists() else 0
            batch_bytes = sum(len((l + "\n").encode("utf-8")) for l in batch)
            if current_sf_size + batch_bytes <= SENTENCE_FILE_HARD_BYTES:
                atomic_append_lines(SENTENCES_PATH, batch)
                stats["accepted"] += len(batch)
                records_written += len(batch)
                log.info(f"Flushed final partial batch: {len(batch)} sentences")
            else:
                stats["rejected_size_limit"] += len(batch)
                log.info(f"Final batch dropped: would exceed sentence file limit.")

    except KeyboardInterrupt:
        log.info("Extraction interrupted by user.")
        stats["stop_reason"] = "interrupted"

    # Final checkpoint
    final_sf_size = SENTENCES_PATH.stat().st_size if SENTENCES_PATH.exists() else 0
    cp.update({
        "records_seen": records_seen,
        "records_written": records_written,
        "seen_hashes": list(seen_hashes)[:50000],
        "sentence_file_bytes": final_sf_size,
        "completed": stats["stop_reason"] in (
            "sentence_file_soft_limit", "sentence_file_hard_limit", "max_sentences_reached"
        ),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
    save_checkpoint(cp)

    stats["records_written_total"] = records_written
    stats["sentence_file_size_mb"] = final_sf_size / MB

    log.info(f"Extraction complete: {stats}")
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract Modern Tamil from IndicVoices.")
    parser.add_argument("--resume", action="store_true", help="Resume from checkpoint.")
    parser.add_argument("--batch-size", type=int, default=200, help="Records per batch write.")
    parser.add_argument("--max-sentences", type=int, default=35000, help="Max sentences to extract.")
    args = parser.parse_args()

    token = os.environ.get("HF_TOKEN", "").strip()
    if not token:
        print("ERROR: HF_TOKEN environment variable not set.")
        sys.exit(1)

    stats = extract(
        token=token,
        resume=args.resume,
        batch_size=args.batch_size,
        max_sentences=args.max_sentences,
    )

    print(f"\n=== Modern Tamil Extraction Summary ===")
    for k, v in stats.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
