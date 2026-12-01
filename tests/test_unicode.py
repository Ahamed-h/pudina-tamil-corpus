import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from validate_tamil import (
    clean_text,
    grapheme_count,
    has_corrupt_chars,
    has_tamil_content,
    is_tamil_char,
    normalize_nfc,
    strip_zero_width,
)


def test_nfc_normalization_idempotent():
    # Decomposed vs composed Tamil vowel/consonant sequences
    word = "தமிழ்நாடு"
    nfc1 = normalize_nfc(word)
    nfc2 = normalize_nfc(nfc1)
    assert nfc1 == nfc2
    assert unicodedata.is_normalized("NFC", nfc1)


def test_grapheme_count_vs_codepoint_length():
    # "தமிழ்" has 5 code points (த, ம, ி, ழ, ்) but 3 grapheme clusters (த, மி, ழ்)
    word = "தமிழ்"
    assert len(word) == 5
    assert grapheme_count(word) == 3

    # "கொண்டு" has 6 code points (க, ொ, ண, ், ட, ு) -> 3 grapheme clusters (கொ, ண், டு)
    word2 = "கொண்டு"
    assert grapheme_count(word2) == 3


def test_tamil_block_detection():
    assert is_tamil_char("அ")
    assert is_tamil_char("க")
    assert is_tamil_char("்")
    assert is_tamil_char("ஃ")
    assert not is_tamil_char("A")
    assert not is_tamil_char("1")


def test_zero_width_stripping_and_whitespace():
    dirty = "  தமிழ்\u200b   நாடு\ufeff  "
    cleaned = clean_text(dirty)
    assert cleaned == "தமிழ் நாடு"


def test_corrupt_char_detection():
    assert has_corrupt_chars("தமிழ்\ufffd")
    assert not has_corrupt_chars("தமிழ்")


def test_tamil_content_ratio():
    assert has_tamil_content("இப்போ எங்க போறீங்க?")
    assert not has_tamil_content("Hello world 123")
