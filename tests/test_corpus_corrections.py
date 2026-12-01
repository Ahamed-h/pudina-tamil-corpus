import json
from pathlib import Path


CORPUS_ROOT = Path(__file__).resolve().parent.parent


def read_jsonl(path: Path) -> list[dict]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def test_modern_named_tanglish_corrections():
    words = read_jsonl(CORPUS_ROOT / "data" / "modern" / "words.jsonl")
    mappings = {record["tamil_word"]: record["tanglish"] for record in words}
    assert mappings["போறதனால"] == "porathanaala"
    assert mappings["வளையங்கள்"] == "valaiyangal"
    assert mappings["என்பது"] == "enpadhu"


def test_traditional_named_sentence_corrections():
    sentences = read_jsonl(
        CORPUS_ROOT / "data" / "traditional" / "sentences.jsonl"
    )
    texts = {record["id"]: record["text"] for record in sentences}
    assert "வழியா கப் பிரியும்" not in texts["trd_06c9524ddef7f106"]
    assert "வலக்காது வழியாகப் பிரியும்" in texts["trd_06c9524ddef7f106"]
    assert texts["trd_a9c9aacf6ddd08ea"] == (
        "இதை நிறையக் குடும்பங்கள் செய்து வருகின்றன."
    )


def test_complete_traditional_inventory_count():
    inventory = read_jsonl(
        CORPUS_ROOT / "data" / "traditional" / "complete_words.jsonl"
    )
    assert len(inventory) == 60488
    assert len({record["tamil_word"] for record in inventory}) == 60488
