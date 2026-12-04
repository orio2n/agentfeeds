# agentfeeds

**Your own tech news feed, inside your agent.** Type `/news` in Claude Code and get a short digest from
Hacker News, GitHub trending, arXiv and major English news outlets, with every link.

```
> /news rust

## Dev & open source
- **dmtrKovalenko/fframes** · GitHub trending (+552★) · fast framework for making videos from code · https://github.com/dmtrKovalenko/fframes
- **rustls/rustls** · GitHub trending (+22★) · the main TLS library written in Rust · https://github.com/rustls/rustls
...
```

Under the hood, agentfeeds is a small Python library of typed news extractors, exposed as an
[MCP](https://modelcontextprotocol.io) server. It works with any MCP client, not only Claude Code.

## Install

**Claude Code plugin** (MCP server + `/news`). Requires [uv](https://docs.astral.sh/uv/):

```
/plugin install agentfeeds --marketplace <owner>/agent-feeds
```

Then:

```
/news               general tech digest
/news ai            one topic
/news security
```

Ask a follow-up ("summarise the second one") and the agent fetches the full article.

**Any other MCP client** (Claude Desktop, Cursor, ...): run `uv run server.py` from a clone, over stdio.
For Claude Code without the plugin:

```bash
git clone https://github.com/<owner>/agent-feeds && cd agent-feeds && uv sync
claude mcp add agentfeeds -- uv --directory "$PWD" run server.py
```

## Tools

| Tool | Source | Returns |
|---|---|---|
| `hackernews(feed, query, limit)` | HN front page or newest stories, searchable | `Item[]`, score = points |
| `rss(source, limit)` | a curated outlet (`list_sources`) or any RSS/Atom URL | `Item[]` |
| `github_trending(language, since)` | GitHub trending page | `Item[]`, score = stars in the period |
| `arxiv(query, limit)` | arXiv API, newest first | `Item[]` |
| `article(url)` | any article URL | `Article`: clean full text and metadata |
| `list_sources()` | | the curated outlets |

Curated outlets: BBC (tech, world), NYT tech, NPR tech, Ars Technica, The Verge, Wired, TechCrunch,
MIT Technology Review, Al Jazeera.

Every source returns the same `Item` schema (`source, title, url, published, author, summary, score,
comments_url`), so an agent can merge, deduplicate and rank across sources.

## As a library

```python
import agentfeeds as af

af.hackernews(query="postgres", limit=10)
af.rss("the-verge")
af.github_trending("python", since="weekly")
af.arxiv("cat:cs.CL")
af.article("https://www.bbc.co.uk/news/articles/...").text
```

## Respectful by default

agentfeeds fetches as `agentfeeds/0.1`, and before each request it:

- checks the site's `robots.txt` for that user agent;
- refuses sites that publish [`Content-Signal: ai-input=no`](https://contentsignals.org);
- tells the agent why a site was refused, so it can tell you.

Some sites are left out on purpose: The Guardian (bot challenge), Lobsters (opts out of AI input),
Reddit, and The Register (requires a licence). arXiv is the one exception to robots.txt: its
[API terms](https://info.arxiv.org/help/api/tou.html) explicitly allow programmatic access to
`export.arxiv.org/api`.

Article text belongs to its publisher: read it, summarise it, but don't republish it.

## Development

```bash
uv sync
uv run pytest tests            # offline, on small saved fixtures
LIVE=1 uv run pytest tests     # also hits the real sites
```

Adding a source: add a feed to `SOURCES` in `agentfeeds.py`, or write a parser that returns `Item`s,
with a fixture and a test. Requests for new sources are welcome as issues.

## License

MIT
