import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from validate_tamil import is_valid_tamil_word


def test_accept_colloquial_short_words():
    colloquial = ["போ", "வா", "இல்ல", "இருக்கு", "இப்போ", "நாங்க", "வேணும்"]
    for w in colloquial:
        assert is_valid_tamil_word(w), f"Expected '{w}' to be accepted"


def test_accept_standard_words():
    for w in ["தமிழ்", "அறம்", "பொருள்", "இன்பம்", "வணக்கம்"]:
        assert is_valid_tamil_word(w)


def test_reject_standalone_combining_marks_and_virama():
    assert not is_valid_tamil_word("்")      # standalone pulli
    assert not is_valid_tamil_word("ா")      # standalone aa matra
    assert not is_valid_tamil_word("ி")      # standalone i matra
    assert not is_valid_tamil_word("")


def test_reject_non_tamil_tokens():
    assert not is_valid_tamil_word("hello")
    assert not is_valid_tamil_word("123")
    assert not is_valid_tamil_word("...")
