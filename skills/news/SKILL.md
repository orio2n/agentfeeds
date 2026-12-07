---
name: news
description: Show a short digest of today's tech news (Hacker News, GitHub trending, arXiv, tech outlets and engineering blogs), optionally on one topic. Use for /news, "what's new", "today's tech news", "news about <topic>".
argument-hint: "[topic] | add <feed or blog url> [name] | remove <name> | sources"
allowed-tools: [mcp__plugin_agentfeeds_agentfeeds__list_sources, mcp__plugin_agentfeeds_agentfeeds__rss, mcp__plugin_agentfeeds_agentfeeds__hackernews, mcp__plugin_agentfeeds_agentfeeds__github_trending, mcp__plugin_agentfeeds_agentfeeds__arxiv, mcp__plugin_agentfeeds_agentfeeds__article, mcp__plugin_agentfeeds_agentfeeds__add_source, mcp__plugin_agentfeeds_agentfeeds__remove_source]
---

# /news

Arguments: $ARGUMENTS

Managing the user's own feeds (then stop, no digest):
- `add <url> [name]`: call `add_source` (the URL can be a blog's home page; it finds the feed). Report the result.
- `remove <name>`: call `remove_source`.
- `sources`: call `list_sources` and show `my-sources` first, then the curated categories by name only.

Anything else is a topic; empty means a general tech digest.

1. Gather with a single batch of parallel agentfeeds calls (no need to call `list_sources` first):
   - `hackernews` (front_page; pass the topic as `query` when there is one; if that returns little, also try feed `newest`).
   - `github_trending`, with `language` set only if the topic is a programming language.
   - `rss` on 3 to 5 feeds that fit the topic, picked from the categories below: `security` for security,
     `ai` for AI, `languages-and-tools` for a language or tool. With no topic: 2 from `news`, 1 from
     `engineering`, 1 from `personal-blogs`.
   - `arxiv` only for AI, ML or research topics (e.g. `cat:cs.AI`, or `all:<topic>`).
   - always `rss` with source `my-sources`: the user's own feeds, merged. Give these items priority.
   Feeds by category:
```
news: bbc-tech, bbc-world, npr-tech, nyt-tech, ars-technica, the-verge, wired, techcrunch, engadget, mit-tech-review, 404-media, rest-of-world, al-jazeera
engineering: infoq, the-new-stack, lwn, pragmatic-engineer, stack-overflow-blog, github-blog, cloudflare-blog, stripe-blog, netflix-tech
personal-blogs: simon-willison, julia-evans, martin-fowler, dan-luu, overreacted
ai: hugging-face-blog, openai-news, google-ai-blog, import-ai
security: krebs-on-security, schneier, bleeping-computer, the-hacker-news
languages-and-tools: rust-blog, this-week-in-rust, go-blog, python-insider, node-blog, typescript-blog, postgres-news, kubernetes-blog
```
2. With a topic, keep only items about it. Merge, drop duplicates (same URL or same story), and favour
   recent items and items with a high score. Blogs post rarely: skip blog posts older than 7 days.
3. Reply with at most 10 items, grouped under short headings (Headlines, Engineering & blogs, Dev & open source, Research):
   `- **Title** · source · why it matters, in at most 12 words · <url>`
   No intro or closing paragraph.
   Use only items the tools returned: never invent a story, a score or a link.
4. Do not fetch full articles. If the user then asks about one item, use `article` on its URL.
5. If a source was refused or failed, say so in one line at the end.
