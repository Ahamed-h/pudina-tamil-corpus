"""
generate_manifests.py — Generate manifest.json for each language mode and markdown reports.

Usage:
    python generate_manifests.py --all
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

CORPUS_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CORPUS_ROOT / "scripts"))

from check_file_limits import (
    MB,
    TRADITIONAL_HARD_BYTES,
    measure_all,
    verify_no_audio,
)
from calculate_frequencies import compute_mode_stats

REPORTS_DIR = CORPUS_ROOT / "reports"
REPORTS_DIR.mkdir(exist_ok=True)
LOG_DIR = CORPUS_ROOT / "logs"


def measure_non_corpus_files() -> dict:
    """Measure scripts, tests, reports and logs (excluded from the data budget)."""
    result = {}
    for category in ("scripts", "tests", "reports", "logs"):
        directory = CORPUS_ROOT / category
        total = 0
        if directory.exists():
            for p in directory.rglob("*"):
                if p.is_file():
                    total += p.stat().st_size
        result[category] = total
    readme = CORPUS_ROOT / "README.md"
    result["README.md"] = readme.stat().st_size if readme.exists() else 0
    requirements = CORPUS_ROOT / "requirements.txt"
    result["requirements.txt"] = requirements.stat().st_size if requirements.exists() else 0
    return result

SCHEMA_VERSION = "1.0.0"
CORPUS_VERSION = "0.1.0"


def generate_manifest(mode: str, stats: dict) -> dict:
    data_dir = CORPUS_ROOT / "data" / mode
    sent_path = data_dir / "sentences.jsonl"
    word_path = data_dir / "words.jsonl"
    manifest_path = data_dir / "manifest.json"

    sent_size = sent_path.stat().st_size if sent_path.exists() else 0
    word_size = word_path.stat().st_size if word_path.exists() else 0

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "corpus_version": CORPUS_VERSION,
        "language_mode": mode,
        "extraction_date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "sentence_count": stats["sentence_count"],
        "unique_word_count": stats["unique_word_count"],
        "total_word_occurrences": stats["total_word_occurrences"],
        "sources": list(stats["sources"].keys()),
        "licenses": list(stats["licenses"].keys()),
        "audio_downloaded": False,
        "encoding": "UTF-8",
        "normalization": "NFC",
        "files": {
            "sentences.jsonl": {
                "size_bytes": sent_size,
                "records": stats["sentence_count"],
            },
            "words.jsonl": {
                "size_bytes": word_size,
                "records": stats["unique_word_count"],
            },
        },
        "total_data_bytes_excluding_manifest": sent_size + word_size,
    }
    if mode == "modern":
        manifest["transliteration_type"] = "everyday_tanglish"
        manifest["size_policy"] = {
            "hard_limit_mb": None,
            "note": "Modern corpus is not truncated to satisfy a 20 MB limit; retain all complete sourced records.",
        }

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    # Recompute including manifest itself
    manifest["total_size_bytes"] = sent_size + word_size + manifest_path.stat().st_size
    manifest["total_size_mb_decimal"] = round(manifest["total_size_bytes"] / MB, 4)

    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    return manifest


def _count_omissions(mode: str) -> tuple[int, dict]:
    p = LOG_DIR / f"{mode}_omissions.jsonl"
    if not p.exists():
        return 0, {}
    total = 0
    reasons: dict[str, int] = {}
    with open(p, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            total += 1
            try:
                r = json.loads(line).get("reason", "unknown")
            except Exception:
                r = "unknown"
            reasons[r] = reasons.get(r, 0) + 1
    return total, reasons


def write_storage_report(sizes: dict, non_corpus: dict, audio_clean: bool) -> None:
    lines = [
        "# Storage Report",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "Unit convention: **Decimal MB** (1 MB = 1,000,000 bytes).",
        "",
        "## Corpus Data Files",
        "",
        "| Language Mode | sentences.jsonl | words.jsonl | manifest.json | Mode Total | Applicable Policy |",
        "|---|---:|---:|---:|---:|---|",
    ]
    for mode in ("modern", "traditional"):
        info = sizes[mode]
        f = info["files"]
        tot = info["total_bytes"]
        if mode == "modern":
            policy = "No fixed cap; complete corpus retained"
        else:
            policy = "20.000 MB hard limit"
        lines.append(
            f"| {mode.capitalize()} | {f['sentences.jsonl']/MB:.3f} MB | "
            f"{f['words.jsonl']/MB:.3f} MB | {f['manifest.json']/MB:.3f} MB | "
            f"**{tot/MB:.3f} MB** | {policy} |"
        )

    comb = sizes["combined_bytes"]
    lines.extend([
        "",
        f"**Combined Corpus Size:** {comb/MB:.3f} MB (informational; no combined hard cap)",
        f"**Traditional Limit Satisfied:** "
        f"{'YES' if sizes['traditional']['total_bytes'] <= TRADITIONAL_HARD_BYTES else 'NO'}",
        f"**Audio Files Present:** {'NONE (Verified clean)' if audio_clean else 'AUDIO DETECTED'}",
        "",
        "## Non-Corpus Files (Excluded from Corpus Budget)",
        "",
        "| Category | Size (MB) | Size (Bytes) |",
        "|---|---:|---:|",
    ])
    for cat, sz in non_corpus.items():
        lines.append(f"| {cat} | {sz/MB:.4f} MB | {sz:,} |")
    total_nc = sum(non_corpus.values())
    lines.append(f"| **Total Non-Corpus** | **{total_nc/MB:.4f} MB** | **{total_nc:,}** |")

    (REPORTS_DIR / "storage_report.md").write_text("\n".join(lines), encoding="utf-8")


def write_quality_report(mod_stats: dict, trd_stats: dict) -> None:
    lines = [
        "# Data Quality Report",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
    ]
    for label, st in [("Modern Tamil (பேச்சுத் தமிழ்)", mod_stats), ("Traditional Tamil (எழுத்துச் சொல்)", trd_stats)]:
        om_total, om_reasons = _count_omissions(st["mode"])
        lines.extend([
            f"## {label}",
            "",
            f"- **Accepted sentences:** {st['sentence_count']:,}",
            f"- **Unique words:** {st['unique_word_count']:,}",
            f"- **Total word occurrences:** {st['total_word_occurrences']:,}",
            f"- **Omitted/rejected logged:** {om_total:,}",
            f"- **Sources:** {st['sources']}",
            f"- **Licenses:** {st['licenses']}",
            f"- **Unique speakers:** {st['unique_speakers']:,}",
            f"- **Unique articles/entries:** {st['unique_articles']:,}",
            f"- **Manual review pending (sentences):** {st['review_status_counts'].get('pending', 0):,}",
            f"- **Transliteration status:** {st['transliteration_status_counts']}",
            "",
            "### Sentence Length Distribution (Grapheme Clusters)",
            "",
            "| Bucket | Count |",
            "|---|---:|",
        ])
        for b in ("<10", "10-29", "30-59", "60+"):
            lines.append(f"| {b} | {st['sentence_length_distribution'].get(b, 0):,} |")

        lines.extend([
            "",
            "### Word Length Distribution (Grapheme Clusters)",
            "",
            "| Bucket | Count |",
            "|---|---:|",
        ])
        for b in ("1-3", "4-6", "7-10", "11+"):
            lines.append(f"| {b} | {st['word_length_distribution'].get(b, 0):,} |")

        lines.extend([
            "",
            "### Top 15 Frequent Words",
            "",
            "| Word | Frequency | Graphemes | Transliteration |",
            "|---|---:|---:|---|",
        ])
        for w in st["top_words"][:15]:
            lines.append(f"| {w['word']} | {w['frequency']:,} | {w['grapheme_count']} | {w.get('transliteration') or 'null'} |")
        lines.append("")

    (REPORTS_DIR / "data_quality_report.md").write_text("\n".join(lines), encoding="utf-8")


def write_extraction_report(mod_stats: dict, trd_stats: dict, sizes: dict) -> None:
    mod_om, mod_om_reasons = _count_omissions("modern")
    trd_om, trd_om_reasons = _count_omissions("traditional")
    lines = [
        "# Extraction Report",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "",
        "## Summary",
        "",
        "| Mode | Sentences | Unique Words | Data Size (MB) | Omitted/Rejected |",
        "|---|---:|---:|---:|---:|",
        f"| Modern Tamil | {mod_stats['sentence_count']:,} | {mod_stats['unique_word_count']:,} | {sizes['modern']['total_bytes']/MB:.3f} MB | {mod_om:,} |",
        f"| Traditional Tamil | {trd_stats['sentence_count']:,} | {trd_stats['unique_word_count']:,} | {sizes['traditional']['total_bytes']/MB:.3f} MB | {trd_om:,} |",
        "",
        "## Omission Breakdown",
        "",
        f"### Modern Tamil ({mod_om:,} logged)",
        f"```json\n{json.dumps(mod_om_reasons, indent=2, ensure_ascii=False)}\n```",
        "",
        f"### Traditional Tamil ({trd_om:,} logged)",
        f"```json\n{json.dumps(trd_om_reasons, indent=2, ensure_ascii=False)}\n```",
        "",
        "## Audio Verification",
        "- No audio files were downloaded, decoded, stored, or uploaded.",
        "- IndicVoices extraction used column projection (`select_columns`) excluding all audio fields.",
    ]
    (REPORTS_DIR / "extraction_report.md").write_text("\n".join(lines), encoding="utf-8")


def write_license_report() -> None:
    content = """# License Report

Generated: """ + datetime.now(timezone.utc).isoformat() + """

| Source | Mode | License | Attribution Requirements | Commercial Use | ShareAlike | Derivative Works | Status | Notes |
|---|---|---|---|---|---|---|---|---|
| AI4Bharat IndicVoices (Tamil) | Modern | CC-BY-4.0 | Credit AI4Bharat, IIT Madras, Bhashini, MeitY, Nilekani Philanthropies; link license | Yes | No | Allowed | **Included** | Gated HF repo; text-only column projection |
| mozhi-ai Tamil Corpus | Traditional | per-row: CC0-1.0 / CC-BY-SA-4.0 / Public Domain / ODC-BY | Preserve row-level `source`, `url`, `license` on every record | Yes | Conditional | Allowed | **Included (primary)** | Streamed, text-only, split into sentences; shipped slice is entirely CC0-1.0 |
| Tamil Wikisource (PD/CC0 pages) | Traditional | CC0-1.0 / Public Domain | Credit Tamil Wikisource / PD-TamilGov where applicable | Yes | No | Allowed | **Configured; not used in final run** | Only 3 PD-old pages exist |
| Project Madurai (PD classical texts) | Traditional | Public Domain | Preserve original Project Madurai attribution header | Yes | No | Allowed | **Configured; not used in final run** | PD verified via FAQ 3.3 + classical-title allowlist |
| Kalaisol Tamil-English Word Graph | Traditional (words) | CC-BY-SA-4.0 | Credit Kalaisol; link license; state changes | Yes | **Yes (SA)** | Allowed (under CC-BY-SA) | **Available; excluded from final data** | `--dictionary kalaisol`; frequency-0 headwords lose to size cap |
| Tamil Wikipedia | Traditional (Fallback) | CC-BY-SA-4.0 | Credit Wikipedia contributors; link license; state changes | Yes | **Yes (SA)** | Allowed (under CC-BY-SA) | **Fallback; not used** | ShareAlike applies if corpus is publicly redistributed |
| Tamil Wiktionary | Reference | CC-BY-SA-4.0 | Credit Wiktionary contributors | Yes | **Yes (SA)** | Allowed | **Not extracted** | Excluded to avoid unnecessary SA obligations |
| University of Madras Tamil Lexicon | N/A | Non-commercial / restricted | N/A | No | N/A | Restricted | **Excluded** | Incompatible with commercial redistribution |
| Lekhani (Udgam Labs) | Tooling | Apache-2.0 | Attribution | Yes | No | Allowed | **Evaluated; Not Used** | Supports Latin->Tamil only; Tamil->Latin not supported |

## Final Traditional Tamil data

18,000 sentences and 10,403 words, all derived from `mozhi-ai/tamil-corpus` rows whose per-row license is **CC0-1.0**. No CC BY-SA material is present in the shipped Traditional data, so there is no ShareAlike obligation. Every sentence record carries the original row's `source`, `url` and `license`.

## Evaluated and excluded

- Internet Archive `*_djvu.txt` Tamil texts — OCR-derived (excluded by direction)
- `nirmalpratheep/TamilTextCorpus` — OCR from Project Madurai PDFs
- `livinNector/tamil_news_dataset` — Tamil news but no license metadata
- `AnanthZeke/tamil_sentences_master_raw`, `oscar_tamil_clean` — no license metadata

## Content safety

All sentences and words passed `content_filter.contains_adult_content()`; rejected records are logged in `logs/traditional_omissions.jsonl` with `reason: "adult_content"`.
"""
    (REPORTS_DIR / "license_report.md").write_text(content, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Pudina manifests and reports.")
    parser.add_argument("--all", action="store_true", help="Generate for both modes and all reports.")
    args = parser.parse_args()

    mod_stats = compute_mode_stats("modern")
    trd_stats = compute_mode_stats("traditional")

    mod_manifest = generate_manifest("modern", mod_stats)
    trd_manifest = generate_manifest("traditional", trd_stats)

    sizes = measure_all()
    non_corpus = measure_non_corpus_files()
    audio_clean = verify_no_audio()

    write_storage_report(sizes, non_corpus, audio_clean)
    write_quality_report(mod_stats, trd_stats)
    write_extraction_report(mod_stats, trd_stats, sizes)
    write_license_report()

    print("Manifests and reports generated successfully.")
    print(f"  Modern:      {mod_manifest['total_size_mb_decimal']} MB ({mod_manifest['sentence_count']} sentences, {mod_manifest['unique_word_count']} words)")
    print(f"  Traditional: {trd_manifest['total_size_mb_decimal']} MB ({trd_manifest['sentence_count']} sentences, {trd_manifest['unique_word_count']} words)")


if __name__ == "__main__":
    main()
