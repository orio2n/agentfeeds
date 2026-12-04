# agentfeeds

**Your own tech news feed, inside your agent.** Type `/news` in Claude Code and get a short digest from
Hacker News, GitHub trending, arXiv, 43 tech outlets and engineering blogs, with every link.

![agentfeeds demo: /news then /news cybersecurity in Claude Code](assets/demo.gif)

agentfeeds is an [MCP](https://modelcontextprotocol.io) server, so it works with any MCP client, not only
Claude Code. It runs locally: there is nothing to host.

## Install

agentfeeds needs [uv](https://docs.astral.sh/uv/), which also installs Python and the dependencies on first launch:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh              # macOS, Linux
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"   # Windows
```

Restart Claude Code so it finds `uv`, then install the plugin:

```
/plugin install agentfeeds --marketplace orio2n/agentfeeds
```

**Other MCP clients** (Claude Desktop, Cursor, ...): clone the repo and run `uv run server.py` over stdio.

## Usage

```
/news               general tech digest
/news ai            one topic
/news security
```

Ask a follow-up ("summarise the second one") and the agent reads the full article.

## Tools

| Tool | Returns |
|---|---|
| `hackernews(feed, query, limit)` | HN front page or newest stories, searchable |
| `rss(source, limit)` | a curated feed or any RSS/Atom URL |
| `github_trending(language, since)` | trending repos, scored by stars in the period |
| `arxiv(query, limit)` | newest arXiv papers |
| `article(url)` | the clean full text of an article |
| `list_sources()` | the curated feeds, by category |

All sources return the same item fields (title, url, date, summary, score...), sent as compact text: a
`/news` digest costs about 20k tokens.

### Curated feeds

| Category | Feeds |
|---|---|
| `news` | BBC (tech, world), NYT tech, NPR tech, Ars Technica, The Verge, Wired, TechCrunch, Engadget, MIT Technology Review, 404 Media, Rest of World, Al Jazeera |
| `engineering` | InfoQ, The New Stack, LWN, The Pragmatic Engineer, Stack Overflow blog, GitHub blog, Cloudflare blog, Stripe blog, Netflix Tech Blog |
| `personal-blogs` | Simon Willison, Julia Evans, Martin Fowler, Dan Luu, Overreacted (Dan Abramov) |
| `ai` | Hugging Face blog, OpenAI news, Google AI blog, Import AI |
| `security` | Krebs on Security, Schneier on Security, BleepingComputer, The Hacker News |
| `languages-and-tools` | Rust blog, This Week in Rust, Go blog, Python Insider, Node.js blog, TypeScript blog, PostgreSQL news, Kubernetes blog |

Missing a source? Open an issue.

## Respectful by default

agentfeeds identifies itself as `agentfeeds/0.1`, follows each site's `robots.txt` and skips sites that
opt out of AI use ([`Content-Signal: ai-input=no`](https://contentsignals.org)). arXiv is reached through
its [official API](https://info.arxiv.org/help/api/tou.html).

Article text belongs to its publisher: read it, summarise it, but don't republish it.

## License

MIT
