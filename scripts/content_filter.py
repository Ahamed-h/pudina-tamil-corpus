"""
content_filter.py — Conservative no-adult-content gate for the Pudina corpus.

Rejects text containing explicit adult / pornographic / vulgar terms before it is
written to any sentences.jsonl or words.jsonl. The blocklists are intentionally
curated (not a general profanity score) so ordinary news, medical, and literary
Tamil is not over-filtered.

Usage:
    from content_filter import contains_adult_content
    if contains_adult_content(text):
        ...  # skip and log omission with reason "adult_content"
"""
from __future__ import annotations

import re
import unicodedata

# Multi-word/contextual markers only. Ambiguous single tokens such as
# "பார்ன்" (newborn) or "போர்ன்" (Melbourne) must NOT be blocked — they
# occur in ordinary news. Clinical words (e.g. பாலியல் in legal reporting)
# are likewise preserved.
ADULT_TA_TERMS = (
    "பார்ன் சைட்",
    "பார்ன் வீடியோ",
    "பார்ன் படம்",
    "பார்ன் தளம்",
    "செக்ஸ் சாட்",
    "செக்ஸ் வீடியோ",
    "நியூட் புகைப்பட",
    "அடல்ட் சைட்",
    "அடல்ட் வீடியோ",
    "18+",
    "வயதானவர்களுக்கு மட்டும்",
)

# English markers. Only explicit adult / pornography / escort / pill-spam terms;
# no generic profanity, to avoid dropping ordinary corpus vocabulary.
ADULT_EN_TERMS = (
    "porn",
    "pornography",
    "xxx",
    "nude photo",
    "nude video",
    "sex cam",
    "webcam sex",
    "escort service",
    "onlyfans",
    "viagra",
    "cialis",
    "adult site",
    "adult only",
    "18+",
)

ADULT_PATTERNS = re.compile(
    r"(?i)(?:"
    r"\b(?:porn|xxx|nude|escort|viagra|cialis|onlyfans)\b"
    r"|\b18\s*\+\b"
    r"|(?:https?://\S*)?(?:www\.)?\S*(?:porn|xxx|adult)\S*\.\S+"
    r")",
    re.UNICODE,
)


def contains_adult_content(text: str) -> bool:
    """Return True if text contains an explicit adult-content marker."""
    if not text:
        return False
    normalized = unicodedata.normalize("NFKC", text).casefold()
    if any(term.casefold() in normalized for term in ADULT_TA_TERMS):
        return True
    if any(term.casefold() in normalized for term in ADULT_EN_TERMS):
        return True
    return bool(ADULT_PATTERNS.search(normalized))
