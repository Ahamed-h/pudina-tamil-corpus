"""
check_file_limits.py — Size enforcement for Pudina corpus pipeline.

Size limits (decimal MB: 1 MB = 1,000,000 bytes):
  Per-mode data files:  warn=16 MB, stop=18 MB, hard=20 MB
  Combined total:       hard=40 MB

What counts: sentences.jsonl + words.jsonl + manifest.json per mode.
What does NOT count: scripts, tests, reports, logs, temp files.

Usage:
  python check_file_limits.py                 # print current sizes
  python check_file_limits.py --final         # enforce hard limits, exit non-zero if exceeded
  python check_file_limits.py --verify-no-audio  # check no audio files in corpus
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Literal

# ---------------------------------------------------------------------------
# Constants — decimal MB throughout
# ---------------------------------------------------------------------------
MB = 1_000_000  # 1 MB = 1,000,000 bytes (decimal)

WARN_BYTES = 16 * MB    # 16 MB
STOP_BYTES = 18 * MB    # 18 MB — stop new batches
HARD_BYTES = 20 * MB    # 20 MB — absolute per-mode limit
COMBINED_BYTES = 40 * MB  # 40 MB — absolute combined limit

# Data files that count toward the corpus budget
COUNTED_FILES = {"sentences.jsonl", "words.jsonl", "manifest.json"}

# Audio extensions to check for
AUDIO_EXTS = {".wav", ".mp3", ".flac", ".ogg", ".opus", ".m4a", ".webm", ".aac"}

# Project root (the pudina-tamil-corpus directory)
CORPUS_ROOT = Path(__file__).resolve().parent.parent


def data_dir(mode: Literal["modern", "traditional"]) -> Path:
    return CORPUS_ROOT / "data" / mode


def measure_mode_bytes(mode: Literal["modern", "traditional"]) -> dict:
    """
    Measure byte sizes of all counted data files for a language mode.
    Returns dict with per-file and total sizes.
    """
    d = data_dir(mode)
    result = {"files": {}, "total_bytes": 0}
    for fname in COUNTED_FILES:
        fp = d / fname
        if fp.exists():
            size = fp.stat().st_size
            result["files"][fname] = size
            result["total_bytes"] += size
        else:
            result["files"][fname] = 0
    return result


def measure_all() -> dict:
    """Measure sizes for both modes and combined total."""
    modern = measure_mode_bytes("modern")
    traditional = measure_mode_bytes("traditional")
    combined = modern["total_bytes"] + traditional["total_bytes"]
    return {
        "modern": modern,
        "traditional": traditional,
        "combined_bytes": combined,
    }


class CheckResult:
    OK = "OK"
    WARN = "WARN"
    STOP = "STOP"
    HARD_LIMIT = "HARD_LIMIT"


def check_before_write(
    mode: Literal["modern", "traditional"],
    batch_bytes: int,
) -> str:
    """
    Check whether a new batch can be written without violating limits.

    Returns one of CheckResult.OK / WARN / STOP / HARD_LIMIT.
    Call this BEFORE writing the batch. Do not write if HARD_LIMIT.
    """
    sizes = measure_mode_bytes(mode)
    current = sizes["total_bytes"]
    projected = current + batch_bytes

    if projected > HARD_BYTES:
        return CheckResult.HARD_LIMIT
    if current >= STOP_BYTES:
        return CheckResult.STOP
    if current >= WARN_BYTES:
        return CheckResult.WARN
    return CheckResult.OK


def should_stop_extraction(mode: Literal["modern", "traditional"]) -> bool:
    """
    Return True if no more extraction batches should be written.
    Checks both per-mode and combined limits.
    """
    sizes = measure_all()
    mode_bytes = sizes[mode]["total_bytes"]
    combined = sizes["combined_bytes"]
    return mode_bytes >= STOP_BYTES or combined >= COMBINED_BYTES


def _fmt_mb(b: int) -> str:
    return f"{b / MB:.3f} MB"


def _pct(b: int, limit: int) -> str:
    return f"{100.0 * b / limit:.1f}%"


def print_report(sizes: dict | None = None) -> None:
    """Print a human-readable size report."""
    if sizes is None:
        sizes = measure_all()

    print("=" * 72)
    print("PUDINA CORPUS SIZE REPORT  (1 MB = 1,000,000 bytes, decimal)")
    print("=" * 72)

    for mode in ("modern", "traditional"):
        info = sizes[mode]
        total = info["total_bytes"]
        print(f"\n  {mode.upper()} Tamil")
        print(f"  {'File':<20} {'Size':>12}")
        print(f"  {'-'*35}")
        for fname in COUNTED_FILES:
            sz = info["files"].get(fname, 0)
            print(f"  {fname:<20} {_fmt_mb(sz):>12}")
        print(f"  {'TOTAL':<20} {_fmt_mb(total):>12}  ({_pct(total, HARD_BYTES)} of 20 MB limit)")
        # Status indicator
        if total >= HARD_BYTES:
            print(f"  ⛔ HARD LIMIT EXCEEDED (>{_fmt_mb(HARD_BYTES)})")
        elif total >= STOP_BYTES:
            print(f"  🛑 STOP threshold reached ({_fmt_mb(STOP_BYTES)}). No new batches.")
        elif total >= WARN_BYTES:
            print(f"  ⚠️  WARNING threshold reached ({_fmt_mb(WARN_BYTES)}).")
        else:
            remaining = HARD_BYTES - total
            print(f"  ✅ OK  — {_fmt_mb(remaining)} remaining under hard limit")

    combined = sizes["combined_bytes"]
    print(f"\n  COMBINED TOTAL:  {_fmt_mb(combined)}  ({_pct(combined, COMBINED_BYTES)} of 40 MB limit)")
    if combined >= COMBINED_BYTES:
        print(f"  ⛔ COMBINED HARD LIMIT EXCEEDED")
    else:
        print(f"  ✅ Under combined limit  — {_fmt_mb(COMBINED_BYTES - combined)} remaining")
    print("=" * 72)


def verify_no_audio() -> bool:
    """
    Verify that no audio files exist anywhere inside the corpus folder.
    Returns True if clean (no audio found).
    """
    found = []
    for p in CORPUS_ROOT.rglob("*"):
        if p.is_file() and p.suffix.lower() in AUDIO_EXTS:
            found.append(p)

    if found:
        print("⛔ AUDIO FILES FOUND IN CORPUS:")
        for f in found:
            print(f"   {f}")
        return False
    else:
        print("✅ Audio verification: No audio files found in corpus.")
        return True


def enforce_hard_limits(sizes: dict | None = None) -> bool:
    """
    Enforce hard limits. Returns True if all limits OK.
    Prints violations.
    """
    if sizes is None:
        sizes = measure_all()

    ok = True
    for mode in ("modern", "traditional"):
        total = sizes[mode]["total_bytes"]
        if total > HARD_BYTES:
            print(f"⛔ {mode.upper()} Tamil exceeds hard limit: {_fmt_mb(total)} > {_fmt_mb(HARD_BYTES)}")
            ok = False

    if sizes["combined_bytes"] > COMBINED_BYTES:
        print(f"⛔ Combined corpus exceeds hard limit: {_fmt_mb(sizes['combined_bytes'])} > {_fmt_mb(COMBINED_BYTES)}")
        ok = False

    return ok


def measure_non_corpus_files() -> dict:
    """
    Measure sizes of scripts, tests, reports, logs (not counted in corpus budget).
    """
    result = {}
    for category in ("scripts", "tests", "reports", "logs"):
        d = CORPUS_ROOT / category
        total = 0
        if d.exists():
            for p in d.rglob("*"):
                if p.is_file():
                    total += p.stat().st_size
        result[category] = total

    readme = CORPUS_ROOT / "README.md"
    result["README.md"] = readme.stat().st_size if readme.exists() else 0
    req = CORPUS_ROOT / "requirements.txt"
    result["requirements.txt"] = req.stat().st_size if req.exists() else 0
    return result


def print_non_corpus_report() -> None:
    """Print sizes of non-corpus files separately."""
    nc = measure_non_corpus_files()
    total_nc = sum(nc.values())
    print("\nNon-corpus files (do NOT count toward corpus budget):")
    print(f"  {'Category':<20} {'Size':>12}")
    print(f"  {'-'*35}")
    for cat, sz in nc.items():
        print(f"  {cat:<20} {_fmt_mb(sz):>12}")
    print(f"  {'TOTAL':<20} {_fmt_mb(total_nc):>12}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Check Pudina corpus file size limits.")
    parser.add_argument("--final", action="store_true",
                        help="Enforce hard limits; exit non-zero if exceeded.")
    parser.add_argument("--verify-no-audio", action="store_true",
                        help="Verify no audio files in corpus.")
    parser.add_argument("--non-corpus", action="store_true",
                        help="Also report non-corpus file sizes.")
    args = parser.parse_args()

    sizes = measure_all()
    print_report(sizes)

    if args.non_corpus:
        print_non_corpus_report()

    if args.verify_no_audio:
        audio_ok = verify_no_audio()
        if not audio_ok:
            sys.exit(1)

    if args.final:
        ok = enforce_hard_limits(sizes)
        if not ok:
            sys.exit(1)
        print("\n✅ All hard limits satisfied.")


if __name__ == "__main__":
    main()
