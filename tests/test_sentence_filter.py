import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from validate_tamil import is_valid_sentence


def test_reject_empty_and_whitespace():
    assert not is_valid_sentence("")[0]
    assert not is_valid_sentence("   \t\n ")[0]


def test_reject_punctuation_and_numbers():
    assert not is_valid_sentence("... !!! ???")[0]
    assert not is_valid_sentence("12345 67890")[0]


def test_reject_non_tamil():
    assert not is_valid_sentence("This is an English sentence.")[0]


def test_accept_modern_colloquial_sentences():
    assert is_valid_sentence("இப்போ எங்க போறீங்க?", language_mode="modern")[0]
    assert is_valid_sentence("எனக்கு தண்ணி வேணும்.", language_mode="modern")[0]
    assert is_valid_sentence("அவங்க இங்க இல்ல.", language_mode="modern")[0]


def test_accept_tamil_with_loanword_in_tamil_script():
    assert is_valid_sentence("நான் பஸ் ஸ்டாண்டுக்கு போறேன்.", language_mode="modern")[0]


def test_traditional_rejects_navigation_and_short():
    assert not is_valid_sentence("மேலும் காண்க", language_mode="traditional")[0]
    assert not is_valid_sentence("தமிழ்", language_mode="traditional")[0]
    assert is_valid_sentence("தமிழ் இலக்கியம் மிகவும் தொன்மையானது.", language_mode="traditional")[0]
