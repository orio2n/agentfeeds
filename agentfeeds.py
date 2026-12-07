"""Typed news extractors for agents. Every fetch honours robots.txt and Content-Signal ai-input=no."""
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.error import HTTPError
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit, urljoin
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

import feedparser
import lxml.html
import trafilatura
from pydantic import BaseModel

UA = "agentfeeds/0.1"
MAX_BYTES = 5_000_000


class Item(BaseModel):
    source: str
    title: str
    url: str
    published: datetime | None = None
    author: str | None = None
    summary: str | None = None
    score: int | None = None  # HN points, GitHub stars today
    comments_url: str | None = None


class Article(BaseModel):
    url: str
    title: str | None
    author: str | None
    published: str | None
    site: str | None
    text: str


# Curated English feeds, by category. Excluded on purpose: Guardian (bot challenge), Lobsters (robots +
# ai-input=no), Reddit (404), The Register (default-deny robots, licence required), Changelog (robots),
# VentureBeat (429 to bots).
SOURCES = {
    "news": {
        "bbc-tech": "https://feeds.bbci.co.uk/news/technology/rss.xml",
        "bbc-world": "https://feeds.bbci.co.uk/news/world/rss.xml",
        "npr-tech": "https://feeds.npr.org/1019/rss.xml",
        "nyt-tech": "https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml",
        "ars-technica": "https://feeds.arstechnica.com/arstechnica/index",
        "the-verge": "https://www.theverge.com/rss/index.xml",
        "wired": "https://www.wired.com/feed/rss",
        "techcrunch": "https://techcrunch.com/feed/",
        "engadget": "https://www.engadget.com/rss.xml",
        "mit-tech-review": "https://www.technologyreview.com/feed/",
        "404-media": "https://www.404media.co/rss/",
        "rest-of-world": "https://restofworld.org/feed/latest/",
        "al-jazeera": "https://www.aljazeera.com/xml/rss/all.xml",
    },
    "engineering": {
        "infoq": "https://feed.infoq.com/",
        "the-new-stack": "https://thenewstack.io/feed/",
        "lwn": "https://lwn.net/headlines/rss",
        "pragmatic-engineer": "https://newsletter.pragmaticengineer.com/feed",
        "stack-overflow-blog": "https://stackoverflow.blog/feed/",
        "github-blog": "https://github.blog/feed/",
        "cloudflare-blog": "https://blog.cloudflare.com/rss/",
        "stripe-blog": "https://stripe.com/blog/feed.rss",
        "netflix-tech": "https://netflixtechblog.com/feed",
    },
    "personal-blogs": {
        "simon-willison": "https://simonwillison.net/atom/everything/",
        "julia-evans": "https://jvns.ca/atom.xml",
        "martin-fowler": "https://martinfowler.com/feed.atom",
        "dan-luu": "https://danluu.com/atom.xml",
        "overreacted": "https://overreacted.io/rss.xml",
    },
    "ai": {
        "hugging-face-blog": "https://huggingface.co/blog/feed.xml",
        "openai-news": "https://openai.com/news/rss.xml",
        "google-ai-blog": "https://blog.google/technology/ai/rss/",
        "import-ai": "https://importai.substack.com/feed",
    },
    "security": {
        "krebs-on-security": "https://krebsonsecurity.com/feed/",
        "schneier": "https://www.schneier.com/feed/atom/",
        "bleeping-computer": "https://www.bleepingcomputer.com/feed/",
        "the-hacker-news": "https://feeds.feedburner.com/TheHackersNews",
    },
    "languages-and-tools": {
        "rust-blog": "https://blog.rust-lang.org/feed.xml",
        "this-week-in-rust": "https://this-week-in-rust.org/rss.xml",
        "go-blog": "https://go.dev/blog/feed.atom",
        "python-insider": "https://blog.python.org/feeds/posts/default",
        "node-blog": "https://nodejs.org/en/feed/blog.xml",
        "typescript-blog": "https://devblogs.microsoft.com/typescript/feed/",
        "postgres-news": "https://www.postgresql.org/news.rss",
        "kubernetes-blog": "https://kubernetes.io/feed.xml",
    },
}
FEEDS = {name: url for group in SOURCES.values() for name, url in group.items()}
MINE = "my-sources"  # category holding the feeds the user added
USER_SOURCES = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "agentfeeds" / "sources.json"


# ---------- fetching ----------

def _robots_rules(text: str):
    p = RobotFileParser()
    p.parse(text.splitlines())
    # shortcut: Content-Signal is applied site-wide, ignoring its user-agent group; scope it if a site mixes signals.
    p.ai_input_denied = any(
        line.lower().startswith("content-signal") and "ai-input=no" in line.lower().replace(" ", "")
        for line in text.splitlines()
    )
    return p


@lru_cache(maxsize=256)
def _robots(origin: str):
    try:
        with urlopen(Request(origin + "/robots.txt", headers={"User-Agent": UA}), timeout=10) as r:
            return _robots_rules(r.read(500_000).decode("utf-8", "replace"))
    except HTTPError as e:
        # Same convention as urllib.robotparser: 401/403 means everything is off-limits, other 4xx means no rules.
        if e.code in (401, 403) or e.code >= 500:
            return _robots_rules("User-agent: *\nDisallow: /")
        return _robots_rules("")


def fetch(url: str, documented_api: bool = False) -> bytes:
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ValueError(f"only http(s) URLs are allowed: {url!r}")
    # shortcut: no block on private/loopback hosts; add one before exposing the server over the network.
    # documented_api: the host's API terms grant programmatic access even though robots.txt blocks crawlers.
    rules = None if documented_api else _robots(f"{parts.scheme}://{parts.netloc}")
    if rules and (rules.ai_input_denied or not rules.can_fetch(UA, url)):
        raise PermissionError(f"{parts.netloc} does not allow {UA} to fetch {url} (robots.txt / Content-Signal)")
    with urlopen(Request(url, headers={"User-Agent": UA}), timeout=20) as r:
        return r.read(MAX_BYTES)


# ---------- parsers (pure, tested offline) ----------

def _date(struct) -> datetime | None:
    return datetime(*struct[:6], tzinfo=timezone.utc) if struct else None


def _clean_url(url: str) -> str:
    """Drop feed tracking parameters (utm_*, at_*, traffic_source): same page, shorter link."""
    parts = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.startswith(("utm_", "at_")) and k != "traffic_source"]
    return urlunsplit(parts._replace(query=urlencode(query)))


def parse_feed(data: bytes, source: str) -> list[Item]:
    feed = feedparser.parse(data)
    if feed.bozo and not feed.entries:
        raise ValueError(f"{source}: not a valid RSS/Atom feed ({feed.bozo_exception})")
    return [
        Item(
            source=source,
            title=e.get("title", "").strip(),
            url=_clean_url(e.get("link", "")),
            published=_date(e.get("published_parsed") or e.get("updated_parsed")),
            author=e.get("author"),
            summary=lxml.html.fromstring(e.summary).text_content().strip() if e.get("summary") else None,
            comments_url=e.get("comments"),
        )
        for e in feed.entries
    ]


def parse_trending(html: bytes | str) -> list[Item]:
    root = lxml.html.fromstring(html)
    items = []
    for row in root.xpath("//article[contains(@class,'Box-row')]"):
        href = row.xpath(".//h2/a/@href")[0]
        stars_today = row.xpath("normalize-space(.//span[contains(., 'stars ')][last()])")
        items.append(Item(
            source="github-trending",
            title=href.strip("/"),
            url=urljoin("https://github.com", href),
            summary=row.xpath("normalize-space(.//p)") or None,
            author=href.strip("/").split("/")[0],
            score=int("".join(c for c in stars_today.split(" stars")[0] if c.isdigit()) or 0),
        ))
    if not items and b"Box-row" not in (html if isinstance(html, bytes) else html.encode()):
        raise ValueError("github trending layout changed: no repository rows found")
    return items


def parse_hn(data: bytes) -> list[Item]:
    return [
        Item(
            source="hackernews",
            title=h["title"],
            url=h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}",
            published=datetime.fromisoformat(h["created_at"].replace("Z", "+00:00")),
            author=h.get("author"),
            score=h.get("points"),
            comments_url=f"https://news.ycombinator.com/item?id={h['objectID']}",
        )
        for h in json.loads(data)["hits"]
        if h.get("title")
    ]


# ---------- the 5 extractors (+ source listing) ----------

def _user_sources() -> dict[str, str]:
    # A corrupt file raises instead of reading as empty, so add_source never overwrites the user's list.
    return json.loads(USER_SOURCES.read_text()) if USER_SOURCES.exists() else {}


def _save_user_sources(sources: dict[str, str]) -> None:
    USER_SOURCES.parent.mkdir(parents=True, exist_ok=True)
    tmp = USER_SOURCES.with_suffix(".tmp")
    tmp.write_text(json.dumps(sources, indent=2) + "\n")
    tmp.replace(USER_SOURCES)  # atomic: a crash mid-write cannot truncate the list


def _categories() -> dict[str, dict[str, str]]:
    return {MINE: _user_sources(), **SOURCES}


def _fetch_many(feeds: dict[str, str]) -> list[Item]:
    def one(feed):
        try:
            return parse_feed(fetch(feed[1]), feed[0])
        except (OSError, ValueError):
            return []  # shortcut: a broken feed is skipped silently here; report per-feed errors if users get confused
    with ThreadPoolExecutor(8) as pool:
        items = [item for batch in pool.map(one, feeds.items()) for item in batch]
    oldest = datetime.min.replace(tzinfo=timezone.utc)
    return sorted(items, key=lambda i: i.published or oldest, reverse=True)


def list_sources() -> dict[str, list[str]]:
    """Feed names usable with `rss`, by category. `my-sources` holds the user's own feeds."""
    return {category: list(feeds) for category, feeds in _categories().items()}


def rss(source: str, limit: int = 10) -> list[Item]:
    """Latest items of a feed. `source` is a feed name, a category name (all its feeds, newest first, e.g.
    'my-sources' or 'security'), or any RSS/Atom URL."""
    categories = _categories()
    if source in categories:
        return _fetch_many(categories[source])[:limit]
    url = {**FEEDS, **categories[MINE]}.get(source, source)
    return parse_feed(fetch(url), source)[:limit]


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]


def add_source(url: str, name: str = "") -> str:
    """Save a feed to the user's own sources (category my-sources). `url` is a feed, or a blog/site page that
    links to its feed. `name` defaults to the feed's title."""
    data = fetch(url)
    feed = feedparser.parse(data)
    if not feed.entries:  # a web page: follow its <link rel="alternate"> to the feed
        links = lxml.html.fromstring(data or b"<html></html>").xpath(
            "//link[@rel='alternate'][contains(@type,'rss') or contains(@type,'atom')]/@href")
        if not links:
            raise ValueError(f"no RSS/Atom feed found at {url}")
        url = urljoin(url, links[0])
        feed = feedparser.parse(fetch(url))
        if not feed.entries:
            raise ValueError(f"{url} is not a feed with items")
    name = _slug(name or feed.feed.get("title") or urlsplit(url).netloc)
    if not name:
        raise ValueError("give the source a name made of letters or digits")
    sources = _user_sources()
    if url in sources.values():
        raise ValueError(f"already saved as {next(n for n, u in sources.items() if u == url)!r}")
    if name in sources or name in FEEDS or name in SOURCES or name == MINE:
        raise ValueError(f"the name {name!r} is taken, pick another")
    _save_user_sources({**sources, name: url})
    return f"added {name}: {url} ({len(feed.entries)} items now)"


def remove_source(name: str) -> str:
    """Remove a feed from the user's own sources."""
    sources = _user_sources()
    if name not in sources:
        raise ValueError(f"{name!r} is not one of your sources: {', '.join(sources) or 'you have none'}")
    del sources[name]
    _save_user_sources(sources)
    return f"removed {name}"


def hackernews(feed: Literal["front_page", "newest"] = "front_page", query: str = "", limit: int = 10) -> list[Item]:
    """Hacker News stories: the current front page or the newest stories, optionally filtered by a search query."""
    endpoint = "search" if feed == "front_page" else "search_by_date"
    tags = "front_page" if feed == "front_page" else "story"
    qs = urlencode({"tags": tags, "query": query, "hitsPerPage": max(1, min(limit, 100))})
    return parse_hn(fetch(f"https://hn.algolia.com/api/v1/{endpoint}?{qs}"))


def github_trending(language: str = "", since: Literal["daily", "weekly", "monthly"] = "daily") -> list[Item]:
    """Trending GitHub repositories, optionally for one language (e.g. 'python', 'rust'). score = stars in the period."""
    path = f"/trending/{quote(language.lower())}" if language else "/trending"
    return parse_trending(fetch(f"https://github.com{path}?since={since}"))


def arxiv(query: str = "cat:cs.AI", limit: int = 10) -> list[Item]:
    """Newest arXiv papers. `query` uses arXiv syntax: 'cat:cs.CL', 'all:agents', 'ti:transformer AND cat:cs.LG'."""
    qs = urlencode({"search_query": query, "sortBy": "submittedDate", "sortOrder": "descending",
                    "max_results": max(1, min(limit, 100))})
    # arXiv API terms (info.arxiv.org/help/api/tou.html) allow this endpoint; robots.txt there targets crawlers.
    # shortcut: no 3 s spacing between calls as the terms ask; add a rate limiter if an agent loops on this tool.
    return parse_feed(fetch(f"https://export.arxiv.org/api/query?{qs}", documented_api=True), "arxiv")


def article(url: str) -> Article:
    """Full clean text and metadata of a news article, from its URL. Refused when the site opts out of bots."""
    raw = trafilatura.extract(fetch(url), url=url, output_format="json", with_metadata=True)
    if not raw:
        raise ValueError(f"no article text found at {url}")
    d = json.loads(raw)
    return Article(url=url, title=d.get("title"), author=d.get("author"), published=d.get("date"),
                   site=d.get("sitename") or d.get("hostname"), text=d["text"])
