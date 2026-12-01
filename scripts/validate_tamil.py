"""
validate_tamil.py — Tamil Unicode utilities for Pudina corpus pipeline.

Provides:
- Tamil script detection and validation
- NFC normalization
- Grapheme cluster counting (Unicode-aware)
- Tamil word validity checks
- Corrupt text detection
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from typing import Optional

import grapheme
import regex

# ---------------------------------------------------------------------------
# Tamil Unicode ranges
# ---------------------------------------------------------------------------
TAMIL_BLOCK_START = 0x0B80
TAMIL_BLOCK_END = 0x0BFF

# Independent vowels: U+0B85–U+0B95 (but 0B8B–0B8D, 0B91 unassigned)
# Consonants: U+0B95–U+0BB9 (some unassigned)
# Dependent vowel signs: U+0BBE–U+0BCC
# Pulli (virama): U+0BCD
# Aaytham: U+0B83
TAMIL_LETTERS = frozenset(
    list(range(0x0B85, 0x0B8A + 1))   # independent vowels a–au
    + list(range(0x0B8E, 0x0B91 + 1))
    + [0x0B92, 0x0B93, 0x0B94]
    + list(range(0x0B95, 0x0BB9 + 1))  # consonants
    + [0x0B83]                          # aaytham
)

# Combining marks (not standalone valid words)
TAMIL_COMBINING = frozenset(
    list(range(0x0BBE, 0x0BCD + 1))  # vowel signs + virama
    + [0x0BD7]                        # au length mark
)

# Zero-width and invisible characters to strip
ZERO_WIDTH_CHARS = re.compile(
    r"[\u200b\u200c\u200d\u200e\u200f\ufeff\u00ad]"
)

# Replacement character / corrupt indicator
REPLACEMENT_CHAR = "\ufffd"

# Pattern for detecting predominantly punctuation/symbol strings
MOSTLY_SYMBOL_PATTERN = regex.compile(
    r"^[\s\p{P}\p{S}\p{N}]+$", regex.UNICODE
)

# Tamil sentence boundary (simple heuristic)
SENTENCE_END = re.compile(r"[.!?।॥\u0964\u0965]+")

# Navigation/boilerplate phrases to reject (Traditional Tamil)
TRAD_REJECT_PHRASES = [
    "மேலும் காண்க",
    "ஆதாரங்கள்",
    "வெளி இணைப்புகள்",
    "குறிப்புகள்",
    "மேற்கோள்கள்",
    "இணைப்புகள்",
    "பார்க்க",
    "தொடர்புடைய கட்டுரைகள்",
]


# ---------------------------------------------------------------------------
# Core checks
# ---------------------------------------------------------------------------

def is_tamil_char(ch: str) -> bool:
    """Return True if character is in the Tamil Unicode block."""
    cp = ord(ch)
    return TAMIL_BLOCK_START <= cp <= TAMIL_BLOCK_END


def is_tamil_base_letter(ch: str) -> bool:
    """Return True if character is an independent Tamil letter (not combining mark)."""
    return ord(ch) in TAMIL_LETTERS


def normalize_nfc(text: str) -> str:
    """Apply Unicode NFC normalization."""
    return unicodedata.normalize("NFC", text)


def strip_zero_width(text: str) -> str:
    """Remove zero-width and invisible Unicode characters."""
    return ZERO_WIDTH_CHARS.sub("", text)


def normalize_whitespace(text: str) -> str:
    """Strip leading/trailing whitespace; collapse internal runs to single space."""
    return re.sub(r"\s+", " ", text).strip()


def clean_text(text: str) -> str:
    """Full cleaning pipeline: NFC → strip zero-width → normalize whitespace."""
    text = normalize_nfc(text)
    text = strip_zero_width(text)
    text = normalize_whitespace(text)
    return text


def grapheme_count(text: str) -> int:
    """Count Unicode grapheme clusters (not code points, not UTF-16 units)."""
    return grapheme.length(text)


def has_corrupt_chars(text: str) -> bool:
    """Return True if text contains Unicode replacement characters."""
    return REPLACEMENT_CHAR in text


def tamil_char_ratio(text: str) -> float:
    """Return ratio of Tamil script characters to total non-whitespace characters."""
    non_ws = [c for c in text if not c.isspace()]
    if not non_ws:
        return 0.0
    tamil = sum(1 for c in non_ws if is_tamil_char(c))
    return tamil / len(non_ws)


def has_tamil_content(text: str, min_ratio: float = 0.25) -> bool:
    """Return True if text contains sufficient Tamil script content."""
    return tamil_char_ratio(text) >= min_ratio


def digit_ratio(text: str) -> float:
    """Return ratio of digit characters to total non-whitespace characters."""
    non_ws = [c for c in text if not c.isspace()]
    if not non_ws:
        return 0.0
    digits = sum(1 for c in non_ws if c.isdigit())
    return digits / len(non_ws)


def is_mostly_symbols(text: str) -> bool:
    """Return True if text is entirely punctuation/symbols/numbers (no letters)."""
    return bool(MOSTLY_SYMBOL_PATTERN.match(text))


# ---------------------------------------------------------------------------
# Sentence validation
# ---------------------------------------------------------------------------

def is_valid_sentence(
    text: str,
    language_mode: str = "modern",
    min_graphemes: int = 3,
) -> tuple[bool, Optional[str]]:
    """
    Validate a Tamil sentence candidate.

    Returns (is_valid, rejection_reason).
    rejection_reason is None when is_valid is True.
    """
    if not text or not text.strip():
        return False, "empty"

    text = clean_text(text)

    if not text:
        return False, "empty_after_clean"

    if has_corrupt_chars(text):
        return False, "corrupt_chars"

    if is_mostly_symbols(text):
        return False, "mostly_symbols"

    if not has_tamil_content(text, min_ratio=0.25):
        return False, "insufficient_tamil"

    gc = grapheme_count(text)
    if gc < min_graphemes:
        return False, f"too_short_graphemes:{gc}"

    if language_mode == "traditional":
        # Additional checks for written Tamil
        if gc < 6:
            return False, f"too_short_for_traditional:{gc}"
        if digit_ratio(text) > 0.20:
            return False, "too_many_digits"
        for phrase in TRAD_REJECT_PHRASES:
            if phrase in text:
                return False, f"navigation_phrase:{phrase}"

    return True, None


# ---------------------------------------------------------------------------
# Word validation
# ---------------------------------------------------------------------------

# Regex to find Tamil word tokens (sequences of Tamil block chars)
TAMIL_WORD_RE = regex.compile(r"[\u0B80-\u0BFF]+", regex.UNICODE)


def tokenize_tamil_words(text: str) -> list[str]:
    """Extract Tamil word tokens from text. Returns list of raw Tamil sequences."""
    return TAMIL_WORD_RE.findall(text)


def is_valid_tamil_word(word: str) -> bool:
    """
    Return True if word is a valid Tamil word token.

    A valid word must:
    - Contain at least one Tamil base letter (independent vowel or consonant)
    - Not be purely combining marks or virama
    """
    if not word:
        return False
    return any(ord(c) in TAMIL_LETTERS for c in word)


# ---------------------------------------------------------------------------
# ID generation
# ---------------------------------------------------------------------------

def make_sentence_id(language_mode: str, source_id: str, text: str) -> str:
    """Generate a deterministic sentence ID from mode + source + text."""
    prefix = "mod" if language_mode == "modern" else "trd"
    h = hashlib.sha256(
        f"{language_mode}:{source_id}:{text}".encode("utf-8")
    ).hexdigest()
    return f"{prefix}_{h[:16]}"


def make_word_id(language_mode: str, word: str) -> str:
    """Generate a deterministic word ID from mode + word."""
    prefix = "mod" if language_mode == "modern" else "trd"
    h = hashlib.sha256(
        f"{language_mode}:{word}".encode("utf-8")
    ).hexdigest()
    return f"{prefix}_w_{h[:12]}"


def sentence_hash(text: str) -> str:
    """Return a deduplication hash for a normalized sentence."""
    normalized = normalize_nfc(text)
    normalized = normalize_whitespace(normalized)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:24]


if __name__ == "__main__":
    # Quick self-test
    samples = [
        "இப்போ எங்க போறீங்க?",
        "தமிழ்நாட்டில் பல அழகான இடங்கள் உள்ளன.",
        "போ",
        "வா",
        "இல்ல",
        "",
        "   ",
        "123",
        "Hello world",
    ]
    for s in samples:
        valid, reason = is_valid_sentence(s)
        gc = grapheme_count(s) if s.strip() else 0
        print(f"{'OK' if valid else 'NO':2} | gc={gc:3} | {reason or '':30} | {s!r}")

    print("\nWord tokenization of: 'இப்போ எங்க போறீங்க?'")
    words = tokenize_tamil_words("இப்போ எங்க போறீங்க?")
    for w in words:
        print(f"  {w!r:20} valid={is_valid_tamil_word(w)}")
