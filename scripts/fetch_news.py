#!/usr/bin/env python3
"""Fetch, deduplicate, balance, and rank global, India, Bengaluru, Power Metal Music, and Sports RSS/Atom feeds.

Standard library only (Python 3.10+). No API keys required.
BBC sources are excluded. Technology & Science apply regional diversity balancing.
Sports orders Cricket first, then Local/India, then World. Music shows Power Metal only.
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
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "news.json"

# Tuple format: (category, source_name, feed_url, default_subregion)
FEEDS: list[tuple[str, str, str, str]] = [
    # --- Bengaluru (Dedicated Section) ---
    ("Bengaluru", "Times of India: Bengaluru", "https://timesofindia.indiatimes.com/rssfeeds/-2128833038.cms", "Bengaluru"),
    ("Bengaluru", "The Hindu: Bengaluru", "https://www.thehindu.com/news/cities/bangalore/feeder/default.rss", "Bengaluru"),
    ("Bengaluru", "The New Indian Express: Bengaluru", "https://www.newindianexpress.com/Cities/Bengaluru/rssfeed/?id=182&getXmlFeed=true", "Bengaluru"),
    ("Bengaluru", "Citizen Matters Bengaluru", "https://citizenmatters.in/feed", "Bengaluru"),

    # --- India (Rest of Karnataka first, then Rest of India) ---
    ("India", "The Hindu: Karnataka", "https://www.thehindu.com/news/national/karnataka/feeder/default.rss", "Karnataka"),
    ("India", "Times of India: Mysuru", "https://timesofindia.indiatimes.com/rssfeeds/3942693.cms", "Karnataka"),
    ("India", "Times of India: Hubballi", "https://timesofindia.indiatimes.com/rssfeeds/3942695.cms", "Karnataka"),
    ("India", "Times of India: India", "https://timesofindia.indiatimes.com/rssfeeds/-2128936835.cms", "India"),
    ("India", "The Indian Express", "https://indianexpress.com/section/india/feed/", "India"),
    ("India", "Republic World", "https://news.google.com/rss/search?q=when:24h+site:republicworld.com/india&hl=en-IN&gl=IN&ceid=IN:en", "India"),
    ("India", "The Hindu: National", "https://www.thehindu.com/news/national/feeder/default.rss", "India"),
    ("India", "Scroll.in", "https://feeds.feedburner.com/ScrollinArticles.rss", "India"),

    # --- World (no BBC) ---
    ("World", "The Guardian", "https://www.theguardian.com/world/rss", "World"),
    ("World", "Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml", "World"),
    ("World", "DW World", "https://rss.dw.com/rdf/rss-en-world", "World"),
    ("World", "Euronews", "https://www.euronews.com/rss", "World"),
    ("World", "Le Monde (English)", "https://www.lemonde.fr/en/rss/une.xml", "World"),
    ("World", "Times of India: World", "https://timesofindia.indiatimes.com/rssfeeds/296589292.cms", "World"),
    ("World", "Republic World", "https://news.google.com/rss/search?q=when:24h+site:republicworld.com/world-news&hl=en-IN&gl=IN&ceid=IN:en", "World"),

    # --- Business (no BBC; Indian + global mix) ---
    ("Business", "Times of India: Business", "https://timesofindia.indiatimes.com/rssfeeds/1898055.cms", "India"),
    ("Business", "The Hindu: Business", "https://www.thehindu.com/business/feeder/default.rss", "India"),
    ("Business", "The Indian Express: Business", "https://indianexpress.com/section/business/feed/", "India"),
    ("Business", "Republic World: Business", "https://news.google.com/rss/search?q=when:24h+site:republicworld.com/business&hl=en-IN&gl=IN&ceid=IN:en", "India"),
    ("Business", "The Guardian: Business", "https://www.theguardian.com/uk/business/rss", "Global"),

    # --- Technology (balanced globally; non-US & Indian mix) ---
    ("Technology", "The Register", "https://www.theregister.com/headlines.atom", "Global"),
    ("Technology", "The Hindu: Tech", "https://www.thehindu.com/sci-tech/technology/feeder/default.rss", "India"),
    ("Technology", "The Indian Express: Tech", "https://indianexpress.com/section/technology/feed/", "India"),
    ("Technology", "Times of India: Tech", "https://news.google.com/rss/search?q=when:24h+site:timesofindia.indiatimes.com/technology&hl=en-IN&gl=IN&ceid=IN:en", "India"),
    ("Technology", "Euronews Next", "https://www.euronews.com/rss?level=vertical&name=next", "Europe"),

    # --- Science (balanced globally; no BBC) ---
    ("Science", "Phys.org", "https://phys.org/rss-feed/", "Global"),
    ("Science", "The Hindu: Science", "https://www.thehindu.com/sci-tech/science/feeder/default.rss", "India"),
    ("Science", "Times of India: Science", "https://timesofindia.indiatimes.com/rssfeeds/-2128672765.cms", "India"),
    ("Science", "The Indian Express: Science", "https://indianexpress.com/section/technology/science/feed/", "India"),
    ("Science", "ScienceDaily", "https://www.sciencedaily.com/rss/top/science.xml", "Global"),

    # --- Music (Power Metal only; official links only) ---
    ("Music", "Power Metal News", "https://news.google.com/rss/search?q=when:7d+%22power+metal%22+(album+OR+single+OR+release+OR+review+OR+tour+OR+concert)&hl=en&gl=IN&ceid=IN:en", "Power Metal"),
    ("Music", "Power Metal Bands", "https://news.google.com/rss/search?q=when:14d+(%22Blind+Guardian%22+OR+Helloween+OR+Sabaton+OR+Powerwolf+OR+DragonForce+OR+Stratovarius+OR+HammerFall+OR+Kamelot+OR+Avantasia+OR+%22Unleash+the+Archers%22+OR+%22Beast+in+Black%22)&hl=en&gl=IN&ceid=IN:en", "Power Metal"),
    ("Music", "Power Metal Releases", "https://news.google.com/rss/search?q=when:14d+%22power+metal%22+(video+OR+premiere+OR+lyric+OR+%22new+album%22)&hl=en&gl=IN&ceid=IN:en", "Power Metal"),

    # --- Sports (Cricket first, then Local/India, then World; no BBC) ---
    ("Sports", "Times of India: Cricket", "https://timesofindia.indiatimes.com/rssfeeds/54829575.cms", "Cricket"),
    ("Sports", "The Indian Express: Cricket", "https://indianexpress.com/section/sports/cricket/feed/", "Cricket"),
    ("Sports", "ESPNcricinfo India", "https://www.espncricinfo.com/rss/content/story/feeds/6.xml", "Cricket"),
    ("Sports", "Times of India: Sports", "https://timesofindia.indiatimes.com/rssfeeds/4719148.cms", "India"),
    ("Sports", "The Indian Express: Sports", "https://indianexpress.com/section/sports/feed/", "India"),
    ("Sports", "Al Jazeera Sports", "https://news.google.com/rss/search?q=when:24h+site:aljazeera.com/sports&hl=en&gl=IN&ceid=IN:en", "World"),
    ("Sports", "DW Sports", "https://news.google.com/rss/search?q=when:24h+site:dw.com/en/sports&hl=en&gl=IN&ceid=IN:en", "World"),
]

PER_CATEGORY_LIMIT = {
    "Bengaluru": 18,
    "India": 30,
    "World": 24,
    "Business": 20,
    "Technology": 20,
    "Science": 20,
    "Music": 20,
    "Sports": 30,
}
CATEGORY_ORDER = ["Bengaluru", "India", "World", "Business", "Technology", "Science", "Music", "Sports"]
MAX_AGE_HOURS = 96
MUSIC_MAX_AGE_HOURS = 336  # 14 days for Power Metal releases/tours
FETCH_TIMEOUT = 18
MAX_FEED_BYTES = 3_500_000
USER_AGENT = "DailyWorldBriefing/4.0 (+https://github.com; RSS reader)"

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

BENGALURU_RE = re.compile(
    r"\b(bengaluru|bangalore|bbmp|bmtc|namma\s*metro|koramangala|indiranagar|"
    r"whitefield|jayanagar|rajajinagar|yelahanka|hebbal|malleshwaram|electronic\s*city|"
    r"hsr\s*layout|marathahalli|kempegowda)\b",
    re.I,
)
KARNATAKA_RE = re.compile(
    r"\b(karnataka|mysuru|mysore|mangaluru|mangalore|hubballi|hubli|dharwad|"
    r"belagavi|belgaum|shivamogga|kalaburagi|gulbarga|udupi|ballari|bellary|"
    r"tumakuru|kodagu|coorg|hassan|davangere|mandya|kolar|chikkamagaluru|"
    r"vidhana\s*soudha|cm\s*siddaramaiah|dk\s*shivakumar|kmf|nandini)\b",
    re.I,
)
US_FOCUS_RE = re.compile(
    r"\b(u\.?s\.?\s|united\s+states|white\s+house|congress|senate|pentagon|"
    r"american\s|california|texas|florida|new\s+york|washington\s+d\.?c\.?|"
    r"\bfda\b|\bfcc\b|\bftc\b|\bsec\b|\bnasa\b|\btrump\b|\bbiden\b)\b",
    re.I,
)
POWER_METAL_RE = re.compile(
    r"\b(power\s+metal|symphonic\s+metal|blind\s+guardian|helloween|sabaton|"
    r"powerwolf|dragonforce|nightwish|epica|kamelot|sonata\s+arctica|"
    r"stratovarius|rhapsody|hammerfall|angra|unleash\s+the\s+archers|gloryhammer|"
    r"beast\s+in\s+black|battle\s+beast|avantasia|edguy|gamma\s+ray|"
    r"symphony\s+x|alestorm|fellowship|twilight\s+force|wind\s+rose|orden\s+ogan)\b",
    re.I,
)
CRICKET_RE = re.compile(
    r"\b(cricket|ipl|wpl|t20|odi|test\s+match|ranji|bcci|icc|rcb|csk|ind\s+vs|"
    r"wicket|century|innings|batsman|batter|bowler|stumps|ashwin|kohli|rohit|bumrah)\b",
    re.I,
)
CONCERT_RE = re.compile(r"\b(tour|tours|concert|festival|wacken|hellfest|live\s+show|gig|dates|headlin)\b", re.I)
VIDEO_RELEASE_RE = re.compile(r"\b(music\s+video|official\s+video|lyric\s+video|visualizer|new\s+single|premiere|new\s+album)\b", re.I)
IMG_SRC_RE = re.compile(r'<img[^>]+src=["\'](https?://[^"\']+)["\']', re.I)


class TextOnly(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def clean_text(value: str, limit: int = 360) -> str:
    if not value:
        return ""
    unescaped = html.unescape(value)
    parser = TextOnly()
    try:
        parser.feed(unescaped)
    except Exception:
        pass
    text = re.sub(r"\s+", " ", " ".join(parser.parts)).strip()
    text = re.sub(r"\s*(Read more|Continue reading|The post .* appeared first on .*?)\.*$", "", text, flags=re.I)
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
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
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


def extract_image(node: ET.Element, raw_html_candidates: list[str]) -> str:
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
    for raw_html in raw_html_candidates:
        if not raw_html:
            continue
        m = IMG_SRC_RE.search(html.unescape(raw_html))
        if m:
            url = m.group(1)
            if not re.search(r"(1x1|pixel|spacer|tracking|gravatar)", url, re.I):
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


def classify_region(category: str, default_subregion: str, title: str, desc: str) -> tuple[str, str]:
    text = f"{title} {desc}"
    if category == "India":
        if BENGALURU_RE.search(text):
            return "Bengaluru", "Bengaluru"
        if default_subregion == "Karnataka" or KARNATAKA_RE.search(text):
            return "India", "Karnataka"
        return "India", "India"
    if category == "Bengaluru":
        return "Bengaluru", "Bengaluru"
    if category == "Sports":
        if default_subregion == "Cricket" or CRICKET_RE.search(text):
            return "Sports", "Cricket"
        if default_subregion == "India" or BENGALURU_RE.search(text) or KARNATAKA_RE.search(text):
            return "Sports", "India"
        return "Sports", "World"
    if category == "Music":
        return "Music", "Power Metal"
    return category, default_subregion


def parse_feed(raw: bytes, category: str, source: str, default_subregion: str) -> list[dict]:
    root = ET.fromstring(raw)
    entries: list[dict] = []
    for node in root.iter():
        if local_name(node.tag) not in ("item", "entry"):
            continue
        title = clean_text(child_text(node, "title"), limit=180)
        raw_desc = child_text(node, "description", "summary")
        raw_encoded = child_text(node, "encoded", "content")
        desc = clean_text(raw_desc or raw_encoded, limit=340)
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

        final_cat, subregion = classify_region(category, default_subregion, title, desc)
        tags: list[str] = []
        if final_cat == "Music":
            blob = f"{title} {desc}"
            if not POWER_METAL_RE.search(blob):
                continue
            tags.append("Power Metal")
            if CONCERT_RE.search(blob):
                tags.append("Concert / Tour")
            if VIDEO_RELEASE_RE.search(blob):
                tags.append("New Release / Video")
        elif final_cat == "Sports":
            if subregion == "Cricket":
                tags.append("Cricket")
            elif subregion == "India":
                tags.append("Local / India")
            else:
                tags.append("World Sport")

        entries.append({
            "category": final_cat,
            "subregion": subregion,
            "source": source,
            "title": title,
            "description": desc,
            "link": canonical_url(link),
            "published": pub_dt.isoformat(timespec="minutes") if pub_dt else "",
            "image": extract_image(node, [raw_desc, raw_encoded]),
            "tags": tags,
            "us_centric": bool(US_FOCUS_RE.search(f"{title} {desc}")),
            "_dt": pub_dt,
            "_tokens": title_tokens(title),
        })
    return entries


def fetch_one(feed: tuple[str, str, str, str]) -> tuple[list[dict], str | None]:
    category, source, url, default_subregion = feed
    try:
        req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9"})
        with urlopen(req, timeout=FETCH_TIMEOUT) as resp:
            raw = resp.read(MAX_FEED_BYTES)
        items = parse_feed(raw, category, source, default_subregion)
        if not items:
            return [], f"{source} ({category}): feed returned 0 matching stories"
        print(f"OK   [{category}] {source}: {len(items)} items")
        return items, None
    except Exception as exc:
        print(f"WARN [{category}] {source}: {exc}")
        return [], f"{source} ({category}): {exc}"


def rank_score(item: dict, now: datetime) -> float:
    dt: datetime | None = item.get("_dt")
    age_hours = max(0.0, (now - dt).total_seconds() / 3600) if dt else 36.0
    recency = max(0.0, 100.0 - age_hours * 1.4)
    consensus_bonus = min(len(item["also_covered_by"]) * 18.0, 54.0)
    summary_bonus = 10.0 if len(item["description"]) >= 50 else 0.0
    image_bonus = 8.0 if item["image"] else 0.0

    # Reduce US prominence in Technology & Science so all regions get equal preference
    us_penalty = 0.0
    if item["category"] in ("Technology", "Science") and item.get("us_centric"):
        us_penalty = 22.0

    music_bonus = 0.0
    if item["category"] == "Music":
        if "Concert / Tour" in item["tags"]:
            music_bonus += 14.0
        if "New Release / Video" in item["tags"]:
            music_bonus += 12.0
        if item["image"]:
            music_bonus += 10.0

    sports_bonus = 0.0
    if item["category"] == "Sports":
        if item["subregion"] == "Cricket":
            sports_bonus += 30.0
        elif item["subregion"] == "India":
            sports_bonus += 12.0

    return recency + consensus_bonus + summary_bonus + image_bonus + music_bonus + sports_bonus - us_penalty


def interleave_by_source(items: list[dict], limit: int) -> list[dict]:
    buckets: dict[str, list[dict]] = {}
    for item in items:
        buckets.setdefault(item["source"], []).append(item)
    result: list[dict] = []
    source_keys = list(buckets.keys())
    idx = 0
    while len(result) < limit and any(buckets.values()):
        key = source_keys[idx % len(source_keys)]
        if buckets[key]:
            result.append(buckets[key].pop(0))
        idx += 1
    return result


def deduplicate_and_cluster(raw_items: list[dict]) -> list[dict]:
    raw_items.sort(
        key=lambda x: (
            x["_dt"].timestamp() if x["_dt"] else 0.0,
            1 if x["image"] else 0,
            1 if x["description"] else 0,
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
            for t in item["tags"]:
                if t not in matched["tags"]:
                    matched["tags"].append(t)
            continue

        item["also_covered_by"] = []
        clusters.append(item)

    return clusters


def strip_internal(item: dict) -> dict:
    return {
        "category": item["category"],
        "subregion": item["subregion"],
        "source": item["source"],
        "title": item["title"],
        "description": item["description"],
        "link": item["link"],
        "published": item["published"],
        "image": item["image"],
        "tags": item["tags"],
        "also_covered_by": item["also_covered_by"],
        "score": item["score"],
    }


def main() -> None:
    now = datetime.now(timezone.utc)
    default_cutoff = now - timedelta(hours=MAX_AGE_HOURS)
    music_cutoff = now - timedelta(hours=MUSIC_MAX_AGE_HOURS)
    all_items: list[dict] = []
    errors: list[str] = []

    with ThreadPoolExecutor(max_workers=10) as pool:
        futures = [pool.submit(fetch_one, feed) for feed in FEEDS]
        for fut in as_completed(futures):
            items, err = fut.result()
            all_items.extend(items)
            if err:
                errors.append(err)

    fresh_items = [
        item for item in all_items
        if item["_dt"] is None or item["_dt"] >= (music_cutoff if item["category"] == "Music" else default_cutoff)
    ]

    clustered = deduplicate_and_cluster(fresh_items)
    for item in clustered:
        item["score"] = round(rank_score(item, now), 2)

    by_category: dict[str, list[dict]] = {}
    for item in clustered:
        by_category.setdefault(item["category"], []).append(item)

    final_items: list[dict] = []
    for cat in CATEGORY_ORDER:
        cat_items = by_category.get(cat, [])
        cat_items.sort(key=lambda x: (x["score"], x["published"] or ""), reverse=True)
        limit = PER_CATEGORY_LIMIT[cat]

        if cat == "India":
            karnataka = [x for x in cat_items if x["subregion"] == "Karnataka"][:12]
            rest_india = [x for x in cat_items if x["subregion"] != "Karnataka"][: limit - len(karnataka)]
            selected = karnataka + rest_india
        elif cat == "Sports":
            cricket = [x for x in cat_items if x["subregion"] == "Cricket"][:12]
            local_sp = [x for x in cat_items if x["subregion"] == "India"][:9]
            world_sp = [x for x in cat_items if x["subregion"] == "World"][:9]
            selected = (cricket + local_sp + world_sp)[:limit]
        elif cat in ("Technology", "Science"):
            selected = interleave_by_source(cat_items, limit)
        else:
            selected = cat_items[:limit]

        final_items.extend(strip_internal(item) for item in selected)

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
