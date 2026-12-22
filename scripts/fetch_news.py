#!/usr/bin/env python3
"""Fetch, deduplicate, rank, and balance global & Indian RSS/Atom feeds into data/news.json.

Standard library only (Python 3.10+). No API keys required.
"""
from __future__ import annotations

import html
import json
import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "news.json"

# Public RSS / Atom feeds grouped by desk.
# Add, remove, or reorder entries freely; failed feeds are logged without aborting the build.
FEEDS: list[tuple[str, str, str]] = [
    # World
    ("World", "BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("World", "The Guardian", "https://www.theguardian.com/world/rss"),
    ("World", "Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("World", "NPR World", "https://feeds.npr.org/1004/rss.xml"),
    ("World", "DW World", "https://rss.dw.com/rdf/rss-en-world"),
    # India (dedicated section)
    ("India", "The Hindu", "https://www.thehindu.com/news/national/feeder/default.rss"),
    ("India", "The Indian Express", "https://indianexpress.com/section/india/feed/"),
    ("India", "BBC News: India", "https://feeds.bbci.co.uk/news/world/asia/india/rss.xml"),
    ("India", "Scroll.in", "https://feeds.feedburner.com/ScrollinArticles.rss"),
    # Technology
    ("Technology", "BBC Technology", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
    ("Technology", "Ars Technica", "https://feeds.arstechnica.com/arstechnica/index"),
    ("Technology", "The Verge", "https://www.theverge.com/rss/index.xml"),
    ("Technology", "The Indian Express Tech", "https://indianexpress.com/section/technology/feed/"),
    # Science
    ("Science", "BBC Science", "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml"),
    ("Science", "ScienceDaily", "https://www.sciencedaily.com/rss/top/science.xml"),
    ("Science", "The Hindu Sci-Tech", "https://www.thehindu.com/sci-tech/science/feeder/default.rss"),
    # Business
    ("Business", "BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ("Business", "The Guardian Business", "https://www.theguardian.com/uk/business/rss"),
    ("Business", "The Indian Express Business", "https://indianexpress.com/section/business/feed/"),
    ("Business", "The Hindu Business", "https://www.thehindu.com/business/feeder/default.rss"),
]

PER_CATEGORY_LIMIT = 24
MAX_AGE_HOURS = 72
FETCH_TIMEOUT = 18
MAX_FEED_BYTES = 3_000_000
USER_AGENT = "DailyWorldBriefing/2.0 (+https://github.com; RSS reader)"

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "utm_id", "fbclid", "gclid", "mc_cid", "mc_eid", "ref", "taid",
}
STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "has", "have", "had", "not", "but", "you", "your", "into", "over", "after",
    "about", "amid", "says", "said", "will", "new", "more", "its", "their",
    "india", "indian", "world", "news", "how", "why", "what", "who", "when",
}


class TextOnly(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def clean_text(value: str, limit: int = 380) -> str:
    if not value:
        return ""
    unescaped = html.unescape(value)
    parser = TextOnly()
    try:
        parser.feed(unescaped)
    except Exception:
        pass
    text = re.sub(r"\s+", " ", " ".join(parser.parts)).strip()
    # Strip trailing boilerplate common in some RSS feeds.
    text = re.sub(r"\s*(Read more|Continue reading)\.*$", "", text, flags=re.IGNORECASE)
    if len(text) > limit:
        cut = text[:limit].rsplit(" ", 1)[0]
        text = (cut or text[:limit]).rstrip(".,;:") + "…"
    return text


def canonical_url(url: str) -> str:
    parts = urlsplit(url.strip())
    query = [
        (k, v) for k, v in parse_qsl(parts.query, keep_blank_values=False)
        if k.lower() not in TRACKING_PARAMS
    ]
    clean_path = parts.path.rstrip("/") or "/"
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), clean_path, urlencode(query), ""))


def parse_date(value: str) -> datetime | None:
    if not value:
        return None
    raw = value.strip()
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        pass
    # Fallback for ISO-8601 (Atom / RDF dc:date)
    try:
        iso = raw.replace("Z", "+00:00")
        dt = datetime.fromisoformat(iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


def child_text(node: ET.Element, *names: str) -> str:
    wanted = {n.lower() for n in names}
    for child in node:
        if local_name(child.tag) in wanted:
            text = "".join(child.itertext()).strip()
            if text:
                return text
    return ""


def extract_image(node: ET.Element) -> str:
    for child in node:
        name = local_name(child.tag)
        if name in ("thumbnail", "content"):
            url = child.attrib.get("url", "").strip()
            media_type = child.attrib.get("type", "").lower()
            medium = child.attrib.get("medium", "").lower()
            if url.startswith(("https://", "http://")):
                if name == "thumbnail" or medium == "image" or media_type.startswith("image/") or re.search(r"\.(jpe?g|png|webp)(\?|$)", url, re.I):
                    return url
        elif name == "enclosure":
            url = child.attrib.get("url", "").strip()
            media_type = child.attrib.get("type", "").lower()
            if url.startswith(("https://", "http://")) and media_type.startswith("image/"):
                return url
    return ""


def title_tokens(title: str) -> set[str]:
    words = re.findall(r"[a-z0-9]{3,}", title.lower())
    return {w for w in words if w not in STOPWORDS}


def is_similar_story(tokens_a: set[str], tokens_b: set[str]) -> bool:
    if not tokens_a or not tokens_b:
        return False
    overlap = len(tokens_a & tokens_b)
    if overlap < 3:
        return False
    smaller = min(len(tokens_a), len(tokens_b))
    union = len(tokens_a | tokens_b)
    return (overlap / smaller >= 0.72) or (overlap / union >= 0.52)


def parse_feed(raw: bytes, category: str, source: str) -> list[dict]:
    root = ET.fromstring(raw)
    entries: list[dict] = []
    for node in root.iter():
        if local_name(node.tag) not in ("item", "entry"):
            continue
        title = clean_text(child_text(node, "title"), limit=180)
        desc_raw = child_text(node, "description", "summary", "content", "encoded")
        desc = clean_text(desc_raw, limit=360)
        # Drop description if it is just a copy of the headline.
        if desc and title and desc.lower().rstrip(".") == title.lower().rstrip("."):
            desc = ""

        link = child_text(node, "link")
        if not link.startswith(("https://", "http://")):
            link = ""
            for child in node:
                if local_name(child.tag) == "link":
                    href = child.attrib.get("href", "").strip()
                    rel = child.attrib.get("rel", "alternate").lower()
                    if href.startswith(("https://", "http://")):
                        link = href
                        if rel == "alternate":
                            break

        pub_dt = parse_date(child_text(node, "pubdate", "published", "updated", "date"))
        if not title or not link:
            continue

        entries.append({
            "category": category,
            "source": source,
            "title": title,
            "description": desc,
            "link": canonical_url(link),
            "published": pub_dt.isoformat(timespec="minutes") if pub_dt else "",
            "image": extract_image(node),
            "_dt": pub_dt,
            "_tokens": title_tokens(title),
        })
    return entries


def fetch_one(feed: tuple[str, str, str]) -> tuple[list[dict], str | None]:
    category, source, url = feed
    try:
        req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9"})
        with urlopen(req, timeout=FETCH_TIMEOUT) as resp:
            raw = resp.read(MAX_FEED_BYTES)
        items = parse_feed(raw, category, source)
        if not items:
            return [], f"{source} ({category}): feed returned 0 parseable stories"
        print(f"OK   [{category}] {source}: {len(items)} items")
        return items, None
    except Exception as exc:
        print(f"WARN [{category}] {source}: {exc}")
        return [], f"{source} ({category}): {exc}"


def rank_score(item: dict, now: datetime) -> float:
    dt: datetime | None = item.get("_dt")
    age_hours = (now - dt).total_seconds() / 3600 if dt else 36.0
    age_hours = max(age_hours, 0.0)
    # Recency decays smoothly across 48h; multi-source consensus gives a clear boost.
    recency = max(0.0, 100.0 - age_hours * 1.9)
    consensus_bonus = min(len(item["also_covered_by"]) * 18.0, 54.0)
    summary_bonus = 10.0 if len(item["description"]) >= 60 else 0.0
    image_bonus = 4.0 if item["image"] else 0.0
    return recency + consensus_bonus + summary_bonus + image_bonus


def deduplicate_and_cluster(raw_items: list[dict]) -> list[dict]:
    # Sort newest first so the primary kept record has the freshest version, preferring descriptions/images.
    raw_items.sort(
        key=lambda x: (
            x["_dt"].timestamp() if x["_dt"] else 0.0,
            1 if x["description"] else 0,
            1 if x["image"] else 0,
        ),
        reverse=True,
    )

    seen_urls: set[str] = set()
    clusters: list[dict] = []

    for item in raw_items:
        url = item["link"]
        if url in seen_urls:
            continue
        seen_urls.add(url)

        matched = None
        for existing in clusters:
            if existing["category"] == item["category"] and is_similar_story(existing["_tokens"], item["_tokens"]):
                matched = existing
                break

        if matched is not None:
            src = item["source"]
            if src != matched["source"] and src not in matched["also_covered_by"]:
                matched["also_covered_by"].append(src)
            if not matched["description"] and item["description"]:
                matched["description"] = item["description"]
            if not matched["image"] and item["image"]:
                matched["image"] = item["image"]
            continue

        item["also_covered_by"] = []
        clusters.append(item)

    return clusters


def main() -> None:
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=MAX_AGE_HOURS)
    all_items: list[dict] = []
    errors: list[str] = []

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(fetch_one, feed) for feed in FEEDS]
        for fut in as_completed(futures):
            items, err = fut.result()
            all_items.extend(items)
            if err:
                errors.append(err)

    # Filter out very stale items when publication dates are supplied.
    fresh_items = [
        item for item in all_items
        if item["_dt"] is None or item["_dt"] >= cutoff
    ]

    clustered = deduplicate_and_cluster(fresh_items)
    for item in clustered:
        item["score"] = round(rank_score(item, now), 2)

    # Balance across categories so no single high-volume feed crowds out India or World.
    by_category: dict[str, list[dict]] = {}
    for item in clustered:
        by_category.setdefault(item["category"], []).append(item)

    final_items: list[dict] = []
    category_order = ["World", "India", "Technology", "Science", "Business"]
    for cat in category_order:
        cat_items = by_category.get(cat, [])
        cat_items.sort(key=lambda x: (x["score"], x["published"] or ""), reverse=True)
        for item in cat_items[:PER_CATEGORY_LIMIT]:
            final_items.append({
                "category": item["category"],
                "source": item["source"],
                "title": item["title"],
                "description": item["description"],
                "link": item["link"],
                "published": item["published"],
                "image": item["image"],
                "also_covered_by": item["also_covered_by"],
                "score": item["score"],
            })

    # Overall sort by rank score descending.
    final_items.sort(key=lambda x: (x["score"], x["published"] or ""), reverse=True)

    payload = {
        "updated_at": now.isoformat(timespec="seconds"),
        "edition_date": now.astimezone(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d"),
        "feed_stats": {
            "total": len(FEEDS),
            "ok": len(FEEDS) - len(errors),
            "failed": len(errors),
        },
        "feeds_with_errors": sorted(errors),
        "items": final_items,
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nWrote {len(final_items)} stories ({payload['feed_stats']['ok']}/{payload['feed_stats']['total']} feeds OK) to {OUT}")

    if not final_items:
        raise SystemExit("No RSS items collected; leaving workflow failed so the problem is visible.")


if __name__ == "__main__":
    main()
