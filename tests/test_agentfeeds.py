import json
import os
from pathlib import Path

import pytest

import agentfeeds as af

FIX = Path(__file__).parent / "fixtures"
live = pytest.mark.skipif(not os.getenv("LIVE"), reason="set LIVE=1 to hit the real sites")


def test_trending_fixture():
    items = af.parse_trending((FIX / "github_trending.html").read_bytes())
    assert items and all(i.url.startswith("https://github.com/") and "/" in i.title for i in items)
    assert all(isinstance(i.score, int) for i in items)


def test_trending_layout_change_is_loud():
    with pytest.raises(ValueError, match="layout changed"):
        af.parse_trending(b"<html><body><div>new design</div></body></html>")


def test_feed_fixture():
    items = af.parse_feed((FIX / "bbc_tech.xml").read_bytes(), "bbc-tech")
    assert items and all(i.title and i.url.startswith("http") and i.published for i in items)


def test_feed_rejects_html():
    with pytest.raises(ValueError, match="not a valid"):
        af.parse_feed(b"<!doctype html><html><p>challenge</p>", "x")


def test_hn_ask_story_links_to_discussion():
    data = json.dumps({"hits": [{"objectID": "1", "title": "Ask HN: x?", "url": None,
                                 "created_at": "2026-12-04T10:00:00Z", "points": 3, "author": "a"}]})
    [item] = af.parse_hn(data.encode())
    assert item.url == item.comments_url == "https://news.ycombinator.com/item?id=1"


def test_robots_rules():
    assert af._robots_rules("Content-Signal: ai-input=no, search=yes").ai_input_denied
    blocked = af._robots_rules("User-agent: *\nDisallow: /")
    assert not blocked.ai_input_denied and not blocked.can_fetch(af.UA, "https://x.com/a")


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://x.com/a", "not a url"])
def test_fetch_rejects_non_http(url):
    with pytest.raises(ValueError):
        af.fetch(url)


@live
@pytest.mark.parametrize("call", [
    lambda: af.hackernews(limit=3),
    lambda: af.rss("bbc-tech", 3),
    lambda: af.github_trending(),
    lambda: af.arxiv(limit=3),
    lambda: [af.article(af.rss("bbc-tech", 1)[0].url)],
])
def test_live(call):
    assert call()


@live
def test_live_opt_out_is_refused():
    with pytest.raises(PermissionError):
        af.rss("https://lobste.rs/rss")


def test_source_names_are_unique_across_categories():
    assert len(af.FEEDS) == sum(len(g) for g in af.SOURCES.values())
