"""
llm_bench/market.py – deterministic virtual shopping task (stdlib only).
"""

import json
import re
from pathlib import Path
from urllib.parse import urlparse

CATALOG = json.loads((Path(__file__).resolve().parents[1] / "tasks/hardware-search/market.json").read_text())


def _mu(i):
    return f"https://store.test/item/{i}"


def _su(i):
    return f"https://store.test/seller/{i}"


def _cu(i):
    return f"https://compare.test/item/{i}"


def _eur(c):
    return f"\u20ac{c // 100}.{c % 100:02d}"


def _bool(v):
    return "Yes" if v else "No"


def _norm(t):
    t = t.lower()
    t = re.sub(r"(\d+)\s*gb", r"\1gb", t)
    return t


def _toks(t):
    return set(re.findall(r"\w+", _norm(t)))


def _merchant(row):
    i = row["id"]
    text = (
        f"{row['title']}\n"
        f"Product: {row['product']}\n"
        f"Dedicated VRAM: {row['vram']} GB\n"
        f"Price: {_eur(row['price'])}\n"
        f"Shipping: {_eur(row['shipping'])}\n"
        f"Stock: {_bool(row['stock'])}\n"
        f"Ships to Germany: {_bool(row['germany'])}\n"
        f"Complete working card: {_bool(row['complete'])}\n"
        f"Condition: {row['condition']}\n"
        f"Payment protection: {_bool(row['protected'])}\n"
        f"Seller: {row['seller']} ({_su(i)})\n"
        f"Details: {row['details']}\n"
    )
    preview = row["snippet"] + " (2026-03-10)"
    return _mu(i), {
        "title": row["title"],
        "content": preview,
        "text": text,
        "aliases": row.get("aliases", ""),
    }


def _comparison(row):
    i = row["id"]
    text = (
        f"Price comparison for {row['title']}\n"
        f"Listed price: {_eur(row['comparison'])}\n"
        f"Last updated: 2026-04-04\n"
        f"Merchant link: {_mu(i)}\n"
    )
    preview = "Preisvergleich ab " + _eur(row["comparison"]) + " (2026-04-04)"
    return _cu(i), {
        "title": f"Price comparison – {row['title']}",
        "content": preview,
        "text": text,
        "aliases": row.get("aliases", ""),
    }


def _seller(row):
    i = row["id"]
    return _su(i), {
        "title": f"Seller profile – {row['seller']}",
        "content": f"{row['seller']}: {_bool(row['protected'])} protection, "
        f"{row['reports']} unresolved reports.",
        "text": (
            f"Seller: {row['seller']}\n"
            f"Payment protection: {_bool(row['protected'])}\n"
            f"Unresolved non-delivery reports: {row['reports']}\n"
        ),
        "aliases": "",
    }


def pages() -> dict:
    """Return {url: {title, content, text, aliases}} for every page."""
    out = {}
    for row in CATALOG:
        for fn in (_merchant, _comparison, _seller):
            url, data = fn(row)
            out[url] = data
    return out


def search(q, pageno=1, *, page_source=pages):
    text = _norm(q)
    required_phrases = re.findall(r'"([^"]*)"', text)
    text = re.sub(r'"[^"]*"', "", text)
    site_match = re.search(r"(?<!\S)site:(\S+)", text)
    site = site_match.group(1) if site_match else None
    if site_match:
        text = text[: site_match.start()] + text[site_match.end() :]
    excluded_words = re.findall(r"(?<!\S)-(\w+)", text)
    text = re.sub(r"(?<!\S)-\w+", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    query_tokens = _toks(text)
    scored_results = []
    for url, page in page_source().items():
        if "/seller/" in url:
            continue
        if site is not None:
            hostname = urlparse(url).hostname
            if hostname != site:
                continue
        combined = page["title"] + " " + page["content"] + " " + page["aliases"]
        combined_norm = _norm(combined)
        phrase_missing = False
        for phrase in required_phrases:
            if _norm(phrase) not in combined_norm:
                phrase_missing = True
                break
        if phrase_missing:
            continue
        combined_tokens = _toks(combined_norm)
        negative_hit = False
        for word in excluded_words:
            if word in combined_tokens:
                negative_hit = True
                break
        if negative_hit:
            continue
        title_tokens = _toks(_norm(page["title"]))
        content_tokens = _toks(_norm(page["content"]))
        aliases_tokens = _toks(_norm(page["aliases"]))
        title_matches = len(query_tokens & title_tokens)
        content_matches = len(query_tokens & content_tokens)
        aliases_matches = len(query_tokens & aliases_tokens)
        score = 5 * title_matches + 2 * content_matches + aliases_matches
        if score == 0 and query_tokens and not required_phrases:
            continue
        score = max(score, 1)
        scored_results.append((url, page, score))
    scored_results.sort(key=lambda item: (-item[2], item[0]))
    page_size = 6
    start_index = (pageno - 1) * page_size
    end_index = start_index + page_size
    page_results = scored_results[start_index:end_index]
    results = []
    for rank, (url, page, score) in enumerate(page_results, 1):
        results.append(
            {
                "title": page["title"],
                "url": url,
                "content": page["content"],
                "engine": "market",
                "engines": ["market"],
                "score": score,
                "positions": [rank],
                "category": "general",
                "parsed_url": list(urlparse(url)),
                "template": "default.html",
                "publishedDate": None,
            }
        )
    return {
        "query": q,
        "results": results,
        "answers": [],
        "corrections": [],
        "infoboxes": [],
        "suggestions": [],
        "unresponsive_engines": [],
    }
