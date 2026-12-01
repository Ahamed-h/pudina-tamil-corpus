"""
inspect_indicvoices.py — Inspect AI4Bharat IndicVoices Tamil dataset schema.

Reads HF_TOKEN from environment. Streams first 10 records (text only).
Writes inspection report to logs/indicvoices_inspection.txt.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

CORPUS_ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = CORPUS_ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)

REPORT_PATH = LOG_DIR / "indicvoices_inspection.txt"


def inspect(token: str) -> dict:
    try:
        from datasets import load_dataset
    except ImportError:
        print("ERROR: 'datasets' library not installed. Run: pip install datasets huggingface_hub")
        sys.exit(1)

    print("Loading IndicVoices Tamil dataset (streaming, text columns only)...")

    ds = load_dataset(
        "ai4bharat/IndicVoices",
        "tamil",
        split="train",
        streaming=True,
        token=token,
        trust_remote_code=False,
    )

    # Project to text + metadata columns only — audio never fetched
    TEXT_COLS = [
        "normalized", "verbatim", "text",
        "speaker_id", "gender", "age_group",
        "district", "state", "scenario", "task_name",
        "duration", "lang",
    ]

    # Get column names from dataset features WITHOUT iterating/decoding audio
    available_cols = list(ds.features.keys()) if ds.features else []
    print(f"Available columns ({len(available_cols)}): {available_cols}")

    # Build the select list (only columns that actually exist)
    select_cols = [c for c in TEXT_COLS if c in available_cols]
    print(f"Selected text columns: {select_cols}")

    # Project to text columns BEFORE iterating — audio is never decoded or fetched
    ds = ds.select_columns(select_cols)

    samples = []
    for i, record in enumerate(ds):
        if i >= 10:
            break
        samples.append(record)

    return {
        "available_columns": available_cols,
        "selected_columns": select_cols,
        "audio_columns_present": [c for c in available_cols if "audio" in c.lower()],
        "normalized_present": "normalized" in available_cols,
        "samples": samples,
    }


def write_report(info: dict) -> None:
    lines = [
        "=" * 72,
        "IndicVoices Tamil Dataset — Inspection Report",
        f"Generated: {datetime.now(timezone.utc).isoformat()}",
        "=" * 72,
        "",
        f"All columns ({len(info['available_columns'])}):",
        "  " + ", ".join(info["available_columns"]),
        "",
        f"Selected text-only columns ({len(info['selected_columns'])}):",
        "  " + ", ".join(info["selected_columns"]),
        "",
        f"Audio columns present (not selected, never fetched): {info['audio_columns_present']}",
        f"'normalized' field present: {info['normalized_present']}",
        "",
        "AUDIO VERIFICATION: Audio columns exist in schema but were NEVER selected,",
        "decoded, stored, or transferred during this inspection.",
        "",
        "-" * 72,
        "Sample records (first 10, text columns only):",
        "-" * 72,
    ]

    for i, s in enumerate(info["samples"]):
        lines.append(f"\n--- Record {i+1} ---")
        for col in info["selected_columns"]:
            val = s.get(col, "N/A")
            if isinstance(val, str) and len(val) > 120:
                val = val[:120] + "..."
            lines.append(f"  {col}: {val!r}")

    report = "\n".join(lines)
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(f"\nInspection report written to: {REPORT_PATH}")
    print(report)


def main() -> None:
    token = os.environ.get("HF_TOKEN", "").strip()
    if not token:
        print("ERROR: HF_TOKEN environment variable not set.")
        print("Set it with: $env:HF_TOKEN = 'hf_...'")
        sys.exit(1)

    print(f"HF_TOKEN: {'*' * (len(token) - 4)}{token[-4:]} (redacted)")

    info = inspect(token)

    if not info["normalized_present"]:
        print("\nWARNING: 'normalized' field not found in dataset!")
        print(f"Available fields: {info['available_columns']}")

    write_report(info)


if __name__ == "__main__":
    main()
