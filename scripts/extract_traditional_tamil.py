"""
extract_traditional_tamil.py — Extract Traditional Tamil sentences.

Source priority:
  1. Tamil Wikisource (CC0/PD-tagged pages via MediaWiki API)
  2. Project Madurai (PD classical texts via web scraping)
  3. Tamil Wikipedia (CC BY-SA 4.0 fallback, flagged)

Writes to data/traditional/sentences.jsonl.
Enforces 20 MB per-mode hard limit.

Usage:
    python extract_traditional_tamil.py [--sources wikisource madurai wikipedia] [--resume]
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator
from urllib.parse import quote

import requests

CORPUS_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(CORPUS_ROOT / "scripts"))

from validate_tamil import (
    clean_text,
    grapheme_count,
    is_valid_sentence,
    make_sentence_id,
    sentence_hash,
)
from check_file_limits import MB, HARD_BYTES
from content_filter import contains_adult_content

LOG_DIR = CORPUS_ROOT / "logs"
LOG_DIR.mkdir(exist_ok=True)
DATA_DIR = CORPUS_ROOT / "data" / "traditional"
DATA_DIR.mkdir(parents=True, exist_ok=True)

SENTENCES_PATH = DATA_DIR / "sentences.jsonl"
TEMP_DIR = Path(os.environ.get("TEMP", "/tmp")) / "pudina-cache"
CHECKPOINT_DIR = TEMP_DIR / "checkpoints"
CHECKPOINT_DIR.mkdir(parents=True, exist_ok=True)
CHECKPOINT_PATH = CHECKPOINT_DIR / "traditional_checkpoint.json"
OMISSION_LOG = LOG_DIR / "traditional_omissions.jsonl"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_DIR / "extract_traditional.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)

LANGUAGE_MODE = "traditional"

# Sentence file stop threshold (leave headroom for words.jsonl)
SENTENCE_FILE_STOP_BYTES = 12 * MB
SENTENCE_FILE_HARD_BYTES = 14 * MB

# Request session with timeout and headers
SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "PudinaTamilCorpus/0.1 (corpus extraction research; contact: pudina-project)",
    "Accept": "text/html,application/json",
})

# URLs known to be permanently dead (404/410) are never retried.
_FAILED_URLS: set[str] = set()


def _get(url: str, params: dict | None = None, attempts: int = 4):
    """Polite HTTP GET with retry/backoff and a permanent-failure cache."""
    if url in _FAILED_URLS:
        return None
    response = None
    for attempt in range(attempts):
        try:
            response = SESSION.get(url, params=params, timeout=30)
            if response.status_code == 429:
                time.sleep(min(60, 10 * (attempt + 1)))
                continue
            if response.status_code in (404, 410):
                _FAILED_URLS.add(url)
                return None
            response.raise_for_status()
            return response
        except requests.ConnectionError:
            time.sleep(2 ** attempt)
        except requests.HTTPError:
            time.sleep(2 ** attempt)
    return None


# ---------------------------------------------------------------------------
# Tamil sentence splitter
# ---------------------------------------------------------------------------
# Split on sentence-ending punctuation, preserve Tamil purnam (।) and other markers
_SENT_SPLIT = re.compile(
    r"(?<=[.!?।॥\u0964\u0965])\s+|(?<=[.!?।॥\u0964\u0965])$",
    re.MULTILINE
)

# Additional split on newlines for verse-style text
_LINE_SPLIT = re.compile(r"\n+")


def split_into_sentences(text: str) -> list[str]:
    """Split a text block into sentence candidates."""
    # First split by sentence punctuation
    parts = _SENT_SPLIT.split(text)
    result = []
    for part in parts:
        # Then split remaining parts by lines
        lines = _LINE_SPLIT.split(part)
        for line in lines:
            line = line.strip()
            if line:
                result.append(line)
    return result


# ---------------------------------------------------------------------------
# Source 0a: mozhi-ai/tamil-corpus — curated non-OCR Tamil text with per-row
# source and licence metadata (IndicCorpV2 news, Wikipedia, Project Madurai).
# ---------------------------------------------------------------------------

MOZHI_LICENSE_MAP = {
    "cc-0": "CC0-1.0",
    "cc0": "CC0-1.0",
    "public-domain": "Public Domain",
    "cc-by-sa-4.0": "CC-BY-SA-4.0",
    "odc-by": "ODC-BY-1.0",
}


def _normalize_mozhi_license(raw: str) -> tuple[str, str | None]:
    key = (raw or "").strip().lower()
    license_value = MOZHI_LICENSE_MAP.get(key, raw or "unknown")
    note = "ShareAlike: CC BY-SA 4.0" if "by-sa" in key else None
    return license_value, note


def stream_mozhi_sentences(max_records: int = 200_000) -> Generator[tuple[str, dict], None, None]:
    """Yield sentence candidates from the curated mozhi-ai Tamil corpus.

    The corpus is text-only and streamed; each row carries its own source,
    URL and licence so provenance is preserved per sentence. Rows may be
    multi-sentence documents, so they are split into candidates here.
    """
    try:
        from datasets import load_dataset
    except ImportError:
        log.warning("datasets package not available; skipping mozhi-ai corpus")
        return

    try:
        ds = load_dataset("mozhi-ai/tamil-corpus", split="train", streaming=True)
        ds = ds.select_columns(["text", "source", "url", "license"])
    except Exception as e:
        log.warning(f"Could not open mozhi-ai Tamil corpus stream: {e}")
        return

    for i, row in enumerate(ds):
        if i >= max_records:
            break
        raw = row.get("text", "") or ""
        license_value, note = _normalize_mozhi_license(row.get("license", ""))
        source = row.get("source", "") or "unknown"
        meta = {
            "source_dataset": f"Mozhi-TamilCorpus:{source}",
            "source_record_id": f"mozhi_{i}",
            "source_url": row.get("url") or "https://huggingface.co/datasets/mozhi-ai/tamil-corpus",
            "license": license_value,
            "article_title": None,
        }
        if note:
            meta["redistribution_note"] = note
        for sent in split_into_sentences(raw):
            yield sent, meta


# ---------------------------------------------------------------------------
# Source 0: AI4Bharat IndicCorp v2 Tamil (CC0, clean text, no OCR)
# ---------------------------------------------------------------------------

def stream_indiccorp_sentences(max_records: int = 200_000) -> Generator[tuple[str, dict], None, None]:
    """Yield clean Tamil sentences from the CC0 IndicCorpV2 tam_Taml split.

    Streaming keeps the 5 GB text out of local disk. Rows may be full
    paragraphs, so they are split into sentence candidates here.
    """
    try:
        from datasets import load_dataset
    except ImportError:
        log.warning("datasets package not available; skipping IndicCorpV2")
        return

    try:
        ds = load_dataset(
            "ai4bharat/IndicCorpV2",
            "indiccorp_v2",
            data_dir="data/tam_Taml",
            split="train",
            streaming=True,
        )
        ds = ds.select_columns(["text"])
    except Exception as e:
        log.warning(f"Could not open IndicCorpV2 Tamil stream: {e}")
        return

    for i, row in enumerate(ds):
        if i >= max_records:
            break
        raw = row.get("text", "") or ""
        for sent in split_into_sentences(raw):
            yield sent, {
                "source_dataset": "IndicCorpV2-Tamil",
                "source_record_id": f"icv2_{i}",
                "source_url": "https://huggingface.co/datasets/ai4bharat/IndicCorpV2",
                "license": "CC0-1.0",
                "article_title": None,
            }


# ---------------------------------------------------------------------------
# Source 1: Tamil Wikisource (CC0 / PD pages via MediaWiki API)
# ---------------------------------------------------------------------------
WIKISOURCE_API = "https://ta.wikisource.org/w/api.php"

# PD/CC0 template markers in page wikitext
PD_TEMPLATES = {
    "PD-old", "PD-TamilGov", "CC0", "PD-author", "PD-old-70",
    "Public domain", "பொது உரிமம்", "பொது_உரிமம்",
    "CC-zero", "CC Zero",
}

# Categories containing PD/CC0 classical texts
WIKISOURCE_CATEGORIES = [
    "பொது உரிமம்",           # Public Domain
    "Tamil literature",
    "Tamil Nadu Government publications",
    "Sangam literature",
    "Tirukkural",
]


def _ws_api(params: dict) -> dict:
    """Call Wikisource API with retry and rate-limit handling."""
    params.setdefault("format", "json")
    resp = _get(WIKISOURCE_API, params=params)
    if resp is None:
        log.warning("Wikisource API request failed after retries")
        return {}
    try:
        return resp.json()
    except Exception as e:
        log.warning(f"Wikisource API returned invalid JSON: {e}")
        return {}


def list_wikisource_pd_pages() -> list[dict]:
    """List pages embedding PD/CC0 templates on Tamil Wikisource."""
    pages = []
    seen_titles = set()

    templates = [
        "Template:PD-old",
        "Template:PD-TamilGov",
        "Template:CC0",
        "Template:PD-author",
        "Template:PD-old-70",
    ]

    for tmpl in templates:
        eicontinue = None
        for _ in range(5):
            params = {
                "action": "query",
                "list": "embeddedin",
                "eititle": tmpl,
                "eilimit": "50",
                "einamespace": "0",
            }
            if eicontinue:
                params["eicontinue"] = eicontinue

            data = _ws_api(params)
            members = data.get("query", {}).get("embeddedin", [])
            for m in members:
                title = m.get("title", "")
                if title and title not in seen_titles:
                    seen_titles.add(title)
                    pages.append({
                        "title": title,
                        "pageid": m.get("pageid"),
                        "source": "TamilWikisource-CC0",
                    })
            if "continue" in data:
                eicontinue = data["continue"].get("eicontinue")
            else:
                break
        time.sleep(0.5)

    log.info(f"Total Wikisource PD pages found: {len(pages)}")
    return pages


def fetch_wikisource_page_text(title: str) -> tuple[str, bool]:
    """
    Fetch plain text of a Wikisource page.
    Returns (text, is_pd_confirmed).
    """
    # First check for PD template in raw wikitext
    params = {
        "action": "query",
        "titles": title,
        "prop": "revisions",
        "rvprop": "content",
        "rvslots": "main",
        "formatversion": "2",
    }
    data = _ws_api(params)
    pages = data.get("query", {}).get("pages", [])

    raw_wikitext = ""
    for page in pages:
        slots = page.get("revisions", [{}])[0].get("slots", {})
        raw_wikitext = slots.get("main", {}).get("content", "")
        break

    # Check if page has a PD template
    is_pd = any(tmpl.lower() in raw_wikitext.lower() for tmpl in PD_TEMPLATES)

    # Get rendered plain text via parse API
    params2 = {
        "action": "parse",
        "page": title,
        "prop": "wikitext",
        "disablelimitreport": "1",
    }
    data2 = _ws_api(params2)
    # Use the wikitext and strip markup
    wt = data2.get("parse", {}).get("wikitext", {}).get("*", "")

    # Simple wikitext cleanup
    plain = _clean_wikitext(wt)
    return plain, is_pd


def _clean_wikitext(wt: str) -> str:
    """Strip MediaWiki markup from wikitext."""
    # Remove templates {{...}}
    while "{{" in wt:
        wt = re.sub(r"\{\{[^{}]*\}\}", "", wt)
    # Remove links [[text|display]] → display
    wt = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", wt)
    # Remove external links [url text] → text
    wt = re.sub(r"\[https?://\S+ ([^\]]+)\]", r"\1", wt)
    # Remove section headers == ... ==
    wt = re.sub(r"=+([^=]+)=+", r"\1", wt)
    # Remove HTML tags
    wt = re.sub(r"<[^>]+>", "", wt)
    # Remove reference tags
    wt = re.sub(r"<ref[^>]*>.*?</ref>", "", wt, flags=re.DOTALL)
    # Remove table markup
    wt = re.sub(r"^\s*[|!].*$", "", wt, flags=re.MULTILINE)
    wt = re.sub(r"\{\|.*?\|\}", "", wt, flags=re.DOTALL)
    # Clean up remaining markup characters
    wt = re.sub(r"[']{2,}", "", wt)
    wt = re.sub(r"\*+\s*", "", wt)
    wt = re.sub(r"#+\s*", "", wt)
    return wt.strip()


def stream_wikisource_sentences() -> Generator[tuple[str, dict], None, None]:
    """Yield (sentence, metadata) from Tamil Wikisource PD pages."""
    pages = list_wikisource_pd_pages()

    # Sort deterministically by title hash for reproducibility
    import hashlib
    pages.sort(key=lambda p: hashlib.sha256(p["title"].encode()).hexdigest())

    for page in pages:
        title = page["title"]
        try:
            text, is_pd = fetch_wikisource_page_text(title)
        except Exception as e:
            log.warning(f"Failed to fetch Wikisource page '{title}': {e}")
            continue

        if not is_pd:
            log.debug(f"Skipping '{title}': no PD template found")
            continue

        if not text.strip():
            continue

        sentences = split_into_sentences(text)
        source_meta = {
            "source_dataset": "TamilWikisource-CC0",
            "source_record_id": f"ws_{page.get('pageid', '')}",
            "source_url": f"https://ta.wikisource.org/wiki/{quote(title)}",
            "license": "CC0-1.0",
            "article_title": title,
        }

        for sent in sentences:
            yield sent, source_meta

        time.sleep(0.5)  # polite rate limiting


# ---------------------------------------------------------------------------
# Source 2: Project Madurai (PD classical texts)
# ---------------------------------------------------------------------------
MADURAI_INDEX = "https://www.projectmadurai.org/pmworks.html"
MADURAI_BASE = "https://www.projectmadurai.org/"

# Phrases in headers that indicate modern/restricted texts (exclude these)
RESTRICTED_PHRASES = [
    "no portion may be reproduced",
    "not for commercial",
    "all rights reserved",
    "copyright reserved",
    "©",
]


# Well-known classical works whose copyright has expired (PD under Indian law).
CLASSICAL_TITLE_HINTS = (
    "திருக்குறள்", "திருவள்ளுவர்", "நற்றிணை", "குறுந்தொகை", "பதிற்றுப்பத்து",
    "அகநானூறு", "புறநானூறு", "தொல்காப்பியம்", "சிலப்பதிகாரம்",
    "மணிமேகலை", "கம்பராமாயணம்", "ஔவையார்", "சங்க", "காப்பியம்",
    "பக்தி", "தேவாரம்", "திருவாசகம்", "நாலாயிரம்", "மேகதூதம்",
    "யசோதரா", "நளதமயந்தி", "அகிலாண்டம்", "இலக்கணம்",
)


def _is_pd_madurai_page(full_text: str, title: str) -> bool:
    """Return True if a whole Project Madurai page is safe to include.

    Project Madurai FAQ 3.3: works are either public domain (typically ~75
    years after the author's death) or included with author consent. The
    page itself rarely carries a licence header, so we require either an
    explicit PD statement anywhere on the page or a classical-work title,
    and exclude every page containing a restriction phrase.
    """
    lower = full_text.lower()
    for phrase in RESTRICTED_PHRASES:
        if phrase.lower() in lower:
            return False
    if any(hint in title for hint in CLASSICAL_TITLE_HINTS):
        return True
    return any(ind in lower for ind in (
        "public domain", "in the public domain", "பொது உரிமம்",
    ))


def fetch_madurai_text_urls() -> list[dict]:
    """Fetch the Project Madurai index and return list of text entries."""
    resp = _get(MADURAI_INDEX)
    if resp is None:
        log.warning("Could not fetch Project Madurai index")
        return []

    try:
        from bs4 import BeautifulSoup
    except ImportError:
        log.warning("beautifulsoup4 not installed; skipping Project Madurai")
        return []

    soup = BeautifulSoup(resp.text, "lxml")
    entries = []

    seen_urls = set()
    for a in soup.find_all("a", href=True):
        href = a["href"]
        # Prefer UTF-8 Tamil text files in pm_etexts/utf8/
        if "pm_etexts/utf8" in href and (".htm" in href or ".txt" in href):
            full_url = href if href.startswith("http") else MADURAI_BASE + href.lstrip("/")
            if full_url in seen_urls:
                continue
            seen_urls.add(full_url)
            title = a.get_text(strip=True) or href.split("/")[-1]
            entries.append({"title": title, "url": full_url})

    log.info(f"Found {len(entries)} Project Madurai text entries")
    return entries


def fetch_madurai_page_text(url: str, title: str = "") -> tuple[str, str, bool]:
    """
    Fetch a Project Madurai text page.
    Returns (plain_text, attribution_header, is_pd).

    The PD decision uses the WHOLE page, not just the first few elements —
    Madurai pages put their title/TOC first and rarely repeat the licence
    near the top, which made the previous header-only check reject every page.
    """
    resp = _get(url)
    if resp is None:
        return "", "", False

    for enc in ("utf-8", "utf-8-sig", "windows-1252", "iso-8859-1"):
        try:
            text = resp.content.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        text = resp.text

    try:
        from bs4 import BeautifulSoup
    except ImportError:
        return "", "", False

    soup = BeautifulSoup(text, "lxml")
    full_text = soup.get_text(" ", strip=True)
    is_pd = _is_pd_madurai_page(full_text, title)

    # The classical text itself is the largest text block on the page.
    blocks = [
        elem.get_text(separator="\n")
        for elem in soup.find_all(["pre", "div", "p"])
    ]
    body_text = max(blocks, key=len, default="") if blocks else ""
    attribution = full_text[:500].strip()

    return body_text, attribution, is_pd


def stream_madurai_sentences() -> Generator[tuple[str, dict], None, None]:
    """Yield (sentence, metadata) from Project Madurai PD classical texts."""
    import hashlib
    entries = fetch_madurai_text_urls()

    # Deterministic order
    entries.sort(key=lambda e: hashlib.sha256(e["url"].encode()).hexdigest())

    for entry in entries:
        url = entry["url"]
        if url in _FAILED_URLS:
            continue
        try:
            body, attribution, is_pd = fetch_madurai_page_text(url, entry["title"])
        except Exception as e:
            log.warning(f"Error fetching {url}: {e}")
            continue

        if not is_pd:
            log.debug(f"Skipping (not PD): {url}")
            continue

        if not body.strip():
            continue

        sentences = split_into_sentences(body)
        source_meta = {
            "source_dataset": "ProjectMadurai-PD",
            "source_record_id": f"pm_{hashlib.sha256(url.encode()).hexdigest()[:8]}",
            "source_url": url,
            "license": "Public Domain",
            "article_title": entry["title"],
            "attribution_header": attribution[:200] if attribution else None,
        }

        for sent in sentences:
            yield sent, source_meta

        # Polite, jittered delay to avoid connection resets and 429s.
        time.sleep(1.0 + (hashlib.sha256(url.encode()).hexdigest()[0] % 5) / 10)


# ---------------------------------------------------------------------------
# Source 3: Tamil Wikipedia (fallback, CC BY-SA 4.0)
# ---------------------------------------------------------------------------
WIKIPEDIA_API = "https://ta.wikipedia.org/w/api.php"


def _wiki_api(params: dict) -> dict:
    """Call Tamil Wikipedia API with retry and rate-limit handling."""
    params.setdefault("format", "json")
    resp = _get(WIKIPEDIA_API, params=params)
    if resp is None:
        log.warning("Wikipedia API request failed after retries")
        return {}
    try:
        return resp.json()
    except Exception as e:
        log.warning(f"Wikipedia API returned invalid JSON: {e}")
        return {}


def stream_wikipedia_sentences(max_articles: int = 400) -> Generator[tuple[str, dict], None, None]:
    """Yield (sentence, metadata) from Tamil Wikipedia articles in batches of 20 (fallback)."""
    apcontinue = None
    articles_fetched = 0

    while articles_fetched < max_articles:
        params = {
            "action": "query",
            "generator": "allpages",
            "gaplimit": "20",
            "gapfilterredir": "nonredirects",
            "gapminsize": "3000",
            "gapnamespace": "0",
            "prop": "extracts",
            "explaintext": "1",
            "exsectionformat": "plain",
            "exlimit": "20",
        }
        if apcontinue:
            params["gapcontinue"] = apcontinue

        data = _wiki_api(params)
        pages_dict = data.get("query", {}).get("pages", {})
        if not pages_dict:
            break

        for pid, page_data in pages_dict.items():
            if int(pid) < 0:
                continue
            title = page_data.get("title", "")
            extract = page_data.get("extract", "").strip()
            if not extract:
                continue

            sentences = split_into_sentences(extract)
            source_meta = {
                "source_dataset": "TamilWikipedia",
                "source_record_id": f"tw_{pid}",
                "source_url": f"https://ta.wikipedia.org/wiki/{quote(title)}",
                "license": "CC-BY-SA-4.0",
                "article_title": title,
                "redistribution_note": "ShareAlike: CC BY-SA 4.0",
            }
            for sent in sentences:
                yield sent, source_meta

        articles_fetched += len(pages_dict)
        if articles_fetched % 100 == 0 or articles_fetched >= max_articles:
            log.info(f"Wikipedia: processed {articles_fetched} articles")

        if "continue" in data and "gapcontinue" in data["continue"]:
            apcontinue = data["continue"]["gapcontinue"]
        else:
            break

        time.sleep(1.0)


# ---------------------------------------------------------------------------
# Main extraction
# ---------------------------------------------------------------------------

def build_traditional_sentence_record(sent: str, meta: dict) -> dict:
    """Build a Traditional Tamil sentence JSONL record."""
    source_id = meta.get("source_record_id", "")
    return {
        "id": make_sentence_id(LANGUAGE_MODE, source_id, sent),
        "text": sent,
        "language_mode": LANGUAGE_MODE,
        "source_dataset": meta["source_dataset"],
        "source_record_id": source_id,
        "source_url": meta.get("source_url", ""),
        "license": meta.get("license", ""),
        "article_title": meta.get("article_title"),
        "attribution_header": meta.get("attribution_header"),
        "redistribution_note": meta.get("redistribution_note"),
        "grapheme_count": grapheme_count(sent),
        "review_status": "pending",
    }


def atomic_append_lines(path: Path, lines: list[str]) -> None:
    """Append lines to a JSONL file."""
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        for line in lines:
            f.write(line + "\n")


def log_omission(source_id: str, text: str, reason: str) -> None:
    entry = {
        "source_record_id": source_id,
        "text_preview": text[:80] if text else "",
        "reason": reason,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    with open(OMISSION_LOG, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def extract(sources: list[str], resume: bool, max_records: int = 200_000) -> dict:
    """Main extraction loop for Traditional Tamil."""

    seen_hashes: set[str] = set()
    records_written = 0

    if not resume and SENTENCES_PATH.exists():
        log.info("Clearing existing traditional sentences.jsonl for fresh extraction.")
        SENTENCES_PATH.unlink()

    # Load existing hashes if resuming
    if resume and SENTENCES_PATH.exists():
        from validate_tamil import sentence_hash as sh
        with open(SENTENCES_PATH, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        rec = json.loads(line)
                        seen_hashes.add(sh(rec.get("text", "")))
                        records_written += 1
                    except Exception:
                        pass
        log.info(f"Resumed with {records_written} existing sentences.")

    stats = {
        "records_inspected": 0,
        "rejected_empty": 0,
        "rejected_invalid": 0,
        "rejected_duplicate": 0,
        "rejected_adult": 0,
        "rejected_size_limit": 0,
        "accepted": 0,
        "stop_reason": None,
    }

    batch: list[str] = []
    batch_size = 100

    def flush_batch():
        nonlocal records_written
        if not batch:
            return True
        batch_bytes = sum(len((l + "\n").encode("utf-8")) for l in batch)
        current_sf_size = SENTENCES_PATH.stat().st_size if SENTENCES_PATH.exists() else 0

        if current_sf_size + batch_bytes > SENTENCE_FILE_HARD_BYTES:
            stats["rejected_size_limit"] += len(batch)
            for line in batch:
                try:
                    rec = json.loads(line)
                    log_omission(rec.get("id", ""), rec.get("text", ""), "sentence_file_limit")
                except Exception:
                    pass
            batch.clear()
            return False  # stop

        atomic_append_lines(SENTENCES_PATH, batch)
        stats["accepted"] += len(batch)
        records_written += len(batch)
        batch.clear()
        log.info(f"Written: {records_written} sentences, "
                 f"sentences.jsonl={(SENTENCES_PATH.stat().st_size if SENTENCES_PATH.exists() else 0)/MB:.2f} MB")
        return True

    # Build source generators. Order controls priority but iteration is a true
    # round-robin, so one failing source cannot block the rest.
    generators = []
    if "mozhi" in sources:
        generators.append(("mozhi", stream_mozhi_sentences(max_records=max_records)))
    if "indiccorp" in sources:
        generators.append(("indiccorp", stream_indiccorp_sentences(max_records=max_records)))
    if "wikisource" in sources:
        generators.append(("wikisource", stream_wikisource_sentences()))
    if "madurai" in sources:
        generators.append(("madurai", stream_madurai_sentences()))
    if "wikipedia" in sources:
        generators.append(("wikipedia", stream_wikipedia_sentences(max_articles=1500)))

    iters = [(name, iter(gen)) for name, gen in generators]
    exhausted = {name: False for name, _ in iters}
    running = True

    while running and not all(exhausted.values()):
        for name, it in iters:
            if not running:
                break
            if exhausted[name]:
                continue
            try:
                raw_sent, meta = next(it)
            except StopIteration:
                exhausted[name] = True
                continue
            except Exception as e:
                log.warning(f"Source {name} failed, skipping it: {e}")
                exhausted[name] = True
                continue

            stats["records_inspected"] += 1

            if not raw_sent or not raw_sent.strip():
                stats["rejected_empty"] += 1
                continue

            cleaned = clean_text(raw_sent)
            if not cleaned:
                stats["rejected_empty"] += 1
                continue

            if contains_adult_content(cleaned):
                stats["rejected_adult"] += 1
                log_omission(meta.get("source_record_id", ""), "", "adult_content")
                continue

            valid, reason = is_valid_sentence(cleaned, language_mode=LANGUAGE_MODE)
            if not valid:
                stats["rejected_invalid"] += 1
                log_omission(meta.get("source_record_id", ""), cleaned, f"invalid:{reason}")
                continue

            h = sentence_hash(cleaned)
            if h in seen_hashes:
                stats["rejected_duplicate"] += 1
                continue
            seen_hashes.add(h)

            meta_copy = {**meta}
            if meta_copy.get("attribution_header"):
                meta_copy["attribution_header"] = meta_copy["attribution_header"][:200]

            rec = build_traditional_sentence_record(cleaned, meta_copy)
            batch.append(json.dumps(rec, ensure_ascii=False))

            if len(batch) >= batch_size:
                ok = flush_batch()
                if not ok:
                    stats["stop_reason"] = "sentence_file_limit"
                    running = False
                    break

                current_sf_size = SENTENCES_PATH.stat().st_size if SENTENCES_PATH.exists() else 0
                if current_sf_size >= SENTENCE_FILE_STOP_BYTES:
                    stats["stop_reason"] = "sentence_file_soft_limit"
                    running = False
                    break

    # Final flush
    if batch and running:
        flush_batch()

    stats["records_written_total"] = records_written
    final_sf_size = SENTENCES_PATH.stat().st_size if SENTENCES_PATH.exists() else 0
    stats["sentence_file_size_mb"] = final_sf_size / MB
    log.info(f"Traditional extraction complete: {stats}")
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Extract Traditional Tamil sentences.")
    parser.add_argument(
        "--sources",
        nargs="+",
        choices=["mozhi", "indiccorp", "wikisource", "madurai", "wikipedia"],
        default=["mozhi", "madurai", "wikipedia"],
        help="Sources to use (in priority order; iterated round-robin).",
    )
    parser.add_argument("--resume", action="store_true", help="Resume from existing output.")
    parser.add_argument(
        "--max-records", type=int, default=200_000,
        help="Cap the number of Hugging Face records inspected per source per run.",
    )
    args = parser.parse_args()

    stats = extract(sources=args.sources, resume=args.resume, max_records=args.max_records)

    print(f"\n=== Traditional Tamil Extraction Summary ===")
    for k, v in stats.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
