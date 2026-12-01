import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from validate_tamil import tokenize_tamil_words


def test_tokenize_colloquial_sentence():
    sent = "இப்போ நாங்க போறோம், நீங்க வா."
    tokens = tokenize_tamil_words(sent)
    assert tokens == ["இப்போ", "நாங்க", "போறோம்", "நீங்க", "வா"]


def test_tokenize_preserves_compound_graphemes():
    sent = "தமிழ்நாட்டில் கல்வி சிறந்தது."
    tokens = tokenize_tamil_words(sent)
    assert "தமிழ்நாட்டில்" in tokens
    assert "கல்வி" in tokens
    assert "சிறந்தது" in tokens


def test_tokenize_excludes_punctuation():
    sent = "வணக்கம்! எப்படி இருக்கீங்க?"
    tokens = tokenize_tamil_words(sent)
    for t in tokens:
        assert "!" not in t
        assert "?" not in t


def test_tokenize_empty_sentence():
    assert tokenize_tamil_words("") == []
    assert tokenize_tamil_words("   ...   ") == []
