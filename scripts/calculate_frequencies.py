"""
calculate_frequencies.py — Compute corpus statistics, distributions, and quality metrics.

Reads data/<mode>/sentences.jsonl and data/<mode>/words.jsonl and writes
detailed metrics to logs/<mode>_stats.json for manifest & report generation.

Usage:
    python calculate_frequencies.py --mode all
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from collections import Counter
from pathlib import Path

CORPUS_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CORPUS_ROOT / "scripts"))

from validate_tamil import grapheme_count

LOG_DIR = CORPUS_ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
log = logging.getLogger(__name__)


def _sentence_bucket(gc: int) -> str:
    if gc < 10:
        return "<10"
    if gc < 30:
        return "10-29"
    if gc < 60:
        return "30-59"
    return "60+"


def _word_bucket(gc: int) -> str:
    if gc <= 3:
        return "1-3"
    if gc <= 6:
        return "4-6"
    if gc <= 10:
        return "7-10"
    return "11+"


def compute_mode_stats(mode: str) -> dict:
    data_dir = CORPUS_ROOT / "data" / mode
    sent_path = data_dir / "sentences.jsonl"
    word_path = data_dir / "words.jsonl"

    sent_count = 0
    sent_len_dist: Counter[str] = Counter()
    sources_counter: Counter[str] = Counter()
    licenses_counter: Counter[str] = Counter()
    scenarios_counter: Counter[str] = Counter()
    districts_counter: Counter[str] = Counter()
    speakers: set[str] = set()
    articles: set[str] = set()
    review_sent_counter: Counter[str] = Counter()

    if sent_path.exists():
        with open(sent_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                sent_count += 1
                gc = rec.get("grapheme_count") or grapheme_count(rec.get("text", ""))
                sent_len_dist[_sentence_bucket(gc)] += 1
                sources_counter[rec.get("source_dataset", "unknown")] += 1
                licenses_counter[rec.get("license", "unknown")] += 1
                review_sent_counter[rec.get("review_status", "pending")] += 1
                if rec.get("scenario"):
                    scenarios_counter[rec["scenario"]] += 1
                if rec.get("district"):
                    districts_counter[rec["district"]] += 1
                if rec.get("speaker_id"):
                    speakers.add(rec["speaker_id"])
                if rec.get("article_title"):
                    articles.add(rec["article_title"])

    unique_words = 0
    total_word_occ = 0
    word_len_dist: Counter[str] = Counter()
    top_words: list[dict] = []
    tx_status_counter: Counter[str] = Counter()

    if word_path.exists():
        with open(word_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                unique_words += 1
                freq = rec.get("frequency", 0)
                total_word_occ += freq
                gc = rec.get("grapheme_count") or grapheme_count(rec.get("tamil_word", ""))
                word_len_dist[_word_bucket(gc)] += 1
                tx_status_counter[rec.get("transliteration_status", "pending")] += 1
                if len(top_words) < 25:
                    top_words.append({
                        "word": rec.get("tamil_word"),
                        "frequency": freq,
                        "grapheme_count": gc,
                        "transliteration": (
                            rec.get("tanglish")
                            if rec.get("tanglish")
                            else rec.get("transliteration")
                        ),
                    })

    stats = {
        "mode": mode,
        "sentence_count": sent_count,
        "unique_word_count": unique_words,
        "total_word_occurrences": total_word_occ,
        "sentence_length_distribution": dict(sent_len_dist),
        "word_length_distribution": dict(word_len_dist),
        "sources": dict(sources_counter),
        "licenses": dict(licenses_counter),
        "review_status_counts": dict(review_sent_counter),
        "transliteration_status_counts": dict(tx_status_counter),
        "unique_speakers": len(speakers),
        "unique_articles": len(articles),
        "top_scenarios": dict(scenarios_counter.most_common(10)),
        "top_districts": dict(districts_counter.most_common(10)),
        "top_words": top_words,
    }

    out_path = LOG_DIR / f"{mode}_stats.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    log.info(f"[{mode}] Stats written to {out_path}")
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Calculate Pudina corpus statistics.")
    parser.add_argument("--mode", choices=["modern", "traditional", "all"], default="all")
    args = parser.parse_args()

    modes = ["modern", "traditional"] if args.mode == "all" else [args.mode]
    for m in modes:
        s = compute_mode_stats(m)
        print(f"\n=== Stats ({m}) ===")
        print(f"  Sentences: {s['sentence_count']}")
        print(f"  Unique words: {s['unique_word_count']}")
        print(f"  Total word occurrences: {s['total_word_occurrences']}")


if __name__ == "__main__":
    main()
