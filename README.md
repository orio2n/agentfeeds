# agentfeeds

**Your own tech news feed, inside your agent.** Type `/news` in Claude Code and get a short digest from
Hacker News, GitHub trending, arXiv, 43 tech outlets and engineering blogs, with every link.

![agentfeeds demo: /news then /news cybersecurity in Claude Code](assets/demo.gif)

```
> /news rust

## Dev & open source
- **dmtrKovalenko/fframes** · GitHub trending (+552★) · fast framework for making videos from code · https://github.com/dmtrKovalenko/fframes
- **rustls/rustls** · GitHub trending (+22★) · the main TLS library written in Rust · https://github.com/rustls/rustls
...
```

Under the hood, agentfeeds is a small Python library of typed news extractors, exposed as an
[MCP](https://modelcontextprotocol.io) server. It works with any MCP client, not only Claude Code.

## Requirements

agentfeeds runs locally: your MCP client starts the server on your machine, so there is nothing to host.
It needs [uv](https://docs.astral.sh/uv/), which also installs the right Python and the dependencies on
first launch:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh                        # macOS, Linux
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"             # Windows
```

Check with `uv --version`, then restart Claude Code so it finds `uv`.

## Install

**Claude Code plugin** (MCP server + `/news`):

```
/plugin install agentfeeds --marketplace orio2n/agentfeeds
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
git clone https://github.com/orio2n/agentfeeds && cd agentfeeds && uv sync
claude mcp add agentfeeds -- uv --directory "$PWD" run server.py
```

## Tools

| Tool | Source | Returns |
|---|---|---|
| `hackernews(feed, query, limit)` | HN front page or newest stories, searchable | `Item[]`, score = points |
| `rss(source, limit)` | a curated feed (`list_sources`) or any RSS/Atom URL | `Item[]` |
| `github_trending(language, since)` | GitHub trending page | `Item[]`, score = stars in the period |
| `arxiv(query, limit)` | arXiv API, newest first | `Item[]` |
| `article(url)` | any article URL | `Article`: clean full text and metadata |
| `list_sources()` | | the curated feeds, by category |

### Curated feeds

| Category | Feeds |
|---|---|
| `news` | BBC (tech, world), NYT tech, NPR tech, Ars Technica, The Verge, Wired, TechCrunch, Engadget, MIT Technology Review, 404 Media, Rest of World, Al Jazeera |
| `engineering` | InfoQ, The New Stack, LWN, The Pragmatic Engineer, Stack Overflow blog, GitHub blog, Cloudflare blog, Stripe blog, Netflix Tech Blog |
| `personal-blogs` | Simon Willison, Julia Evans, Martin Fowler, Dan Luu, Overreacted (Dan Abramov) |
| `ai` | Hugging Face blog, OpenAI news, Google AI blog, Import AI |
| `security` | Krebs on Security, Schneier on Security, BleepingComputer, The Hacker News |
| `languages-and-tools` | Rust blog, This Week in Rust, Go blog, Python Insider, Node.js blog, TypeScript blog, PostgreSQL news, Kubernetes blog |

`rss` also takes any feed URL, so your favourite blog works even if it isn't listed.

Every source returns the same `Item` schema (`source, title, url, published, author, summary, score,
comments_url`), so an agent can merge, deduplicate and rank across sources.

Over MCP, results are sent as compact text, one line per item with summaries cut to 200 characters,
instead of JSON: about 4x fewer tokens for the same facts. A `/news` digest costs about 20k tokens of
context.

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
Reddit, The Register (requires a licence), Changelog (robots.txt) and VentureBeat (rate-limits bots).

arXiv is the one exception to robots.txt: its [API terms](https://info.arxiv.org/help/api/tou.html)
explicitly allow programmatic access to `export.arxiv.org/api`.

Article text belongs to its publisher: read it, summarise it, but don't republish it.

## Development

```bash
uv sync
uv run pytest tests            # offline, on small saved fixtures
LIVE=1 uv run pytest tests     # also hits the real sites
```

Adding a source: add a feed to its category in `SOURCES` in `agentfeeds.py`, or write a parser that returns `Item`s,
with a fixture and a test. Requests for new sources are welcome as issues.

## License

MIT
