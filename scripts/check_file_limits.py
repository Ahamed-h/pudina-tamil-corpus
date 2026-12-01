"""
check_file_limits.py — Size reporting and policy enforcement for Pudina.

Size policy (decimal MB: 1 MB = 1,000,000 bytes):
  Modern:       no fixed per-mode hard cap; preserve the complete corpus.
  Traditional:  20 MB hard limit.
  Combined:     informational only; no combined hard cap.

What counts: sentences.jsonl + words.jsonl + manifest.json per mode.
What does NOT count: scripts, tests, reports, logs, temp files.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Literal

MB = 1_000_000
HARD_BYTES = 20 * MB
TRADITIONAL_HARD_BYTES = 20 * MB
WARN_BYTES = 16 * MB
STOP_BYTES = 18 * MB

COUNTED_FILES = {"sentences.jsonl", "words.jsonl", "manifest.json"}
AUDIO_EXTS = {".wav", ".mp3", ".flac", ".ogg", ".opus", ".m4a", ".webm", ".aac"}
CORPUS_ROOT = Path(__file__).resolve().parent.parent


def data_dir(mode: Literal["modern", "traditional"]) -> Path:
    return CORPUS_ROOT / "data" / mode


def measure_mode_bytes(mode: Literal["modern", "traditional"]) -> dict:
    d = data_dir(mode)
    result = {"files": {}, "total_bytes": 0}
    for fname in COUNTED_FILES:
        fp = d / fname
        size = fp.stat().st_size if fp.exists() else 0
        result["files"][fname] = size
        result["total_bytes"] += size
    return result


def measure_all() -> dict:
    modern = measure_mode_bytes("modern")
    traditional = measure_mode_bytes("traditional")
    return {
        "modern": modern,
        "traditional": traditional,
        "combined_bytes": modern["total_bytes"] + traditional["total_bytes"],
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
    """Check a proposed batch; Modern has no fixed size cap."""
    current = measure_mode_bytes(mode)["total_bytes"]
    projected = current + batch_bytes

    if mode == "modern":
        return CheckResult.OK

    if projected > TRADITIONAL_HARD_BYTES:
        return CheckResult.HARD_LIMIT
    if current >= STOP_BYTES:
        return CheckResult.STOP
    if current >= WARN_BYTES:
        return CheckResult.WARN
    return CheckResult.OK


def should_stop_extraction(mode: Literal["modern", "traditional"]) -> bool:
    """Stop only Traditional extraction at its stop threshold."""
    if mode == "modern":
        return False
    return measure_mode_bytes("traditional")["total_bytes"] >= STOP_BYTES


def _fmt_mb(b: int) -> str:
    return f"{b / MB:.3f} MB"


def print_report(sizes: dict | None = None) -> None:
    if sizes is None:
        sizes = measure_all()

    print("=" * 72)
    print("PUDINA CORPUS SIZE REPORT (decimal MB)")
    print("=" * 72)

    for mode in ("modern", "traditional"):
        info = sizes[mode]
        total = info["total_bytes"]
        print(f"\\n  {mode.upper()} Tamil")
        for fname in sorted(COUNTED_FILES):
            print(f"  {fname:<20} {_fmt_mb(info['files'].get(fname, 0)):>12}")
        if mode == "modern":
            print(f"  {'TOTAL':<20} {_fmt_mb(total):>12}  (no fixed size cap)")
            print("  Complete Modern corpus is retained regardless of size.")
        else:
            print(f"  {'TOTAL':<20} {_fmt_mb(total):>12}  (20 MB Traditional limit)")
            if total > TRADITIONAL_HARD_BYTES:
                print("  HARD LIMIT EXCEEDED")
            else:
                print(f"  {_fmt_mb(TRADITIONAL_HARD_BYTES - total)} remaining")

    print(f"\\n  COMBINED TOTAL: {_fmt_mb(sizes['combined_bytes'])} (informational; no hard cap)")
    print("=" * 72)


def verify_no_audio() -> bool:
    found = [
        p for p in CORPUS_ROOT.rglob("*")
        if p.is_file() and p.suffix.lower() in AUDIO_EXTS
    ]
    if found:
        print("AUDIO FILES FOUND:")
        for path in found:
            print(f"  {path}")
        return False
    print("Audio verification: no audio files found.")
    return True


def enforce_hard_limits(sizes: dict | None = None) -> bool:
    """Enforce only the Traditional per-mode cap."""
    if sizes is None:
        sizes = measure_all()
    total = sizes["traditional"]["total_bytes"]
    if total > TRADITIONAL_HARD_BYTES:
        print(
            "Traditional Tamil exceeds hard limit: "
            f"{_fmt_mb(total)} > {_fmt_mb(TRADITIONAL_HARD_BYTES)}"
        )
        return False
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Check Pudina corpus sizes.")
    parser.add_argument("--final", action="store_true",
                        help="Enforce the Traditional 20 MB hard limit.")
    parser.add_argument("--verify-no-audio", action="store_true",
                        help="Verify no audio files are present.")
    args = parser.parse_args()

    sizes = measure_all()
    print_report(sizes)

    if args.verify_no_audio and not verify_no_audio():
        sys.exit(1)

    if args.final:
        if not enforce_hard_limits(sizes):
            sys.exit(1)
        print("\\nAll applicable size limits satisfied.")


if __name__ == "__main__":
    main()
