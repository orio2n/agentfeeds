---
name: news
description: Show a short digest of today's tech news (Hacker News, GitHub trending, arXiv, tech outlets and engineering blogs), optionally on one topic. Use for /news, "what's new", "today's tech news", "news about <topic>".
argument-hint: "[topic, e.g. rust, ai, security]"
allowed-tools: [mcp__plugin_agentfeeds_agentfeeds__list_sources, mcp__plugin_agentfeeds_agentfeeds__rss, mcp__plugin_agentfeeds_agentfeeds__hackernews, mcp__plugin_agentfeeds_agentfeeds__github_trending, mcp__plugin_agentfeeds_agentfeeds__arxiv, mcp__plugin_agentfeeds_agentfeeds__article]
---

# /news

Topic: $ARGUMENTS (empty means a general tech digest).

1. Gather, calling the agentfeeds tools in parallel:
   - `hackernews` (front_page; pass the topic as `query` when there is one; if that returns little, also try feed `newest`).
   - `github_trending`, with `language` set only if the topic is a programming language.
   - `rss` on 3 to 5 sources from `list_sources` (grouped by category) that fit the topic: `security` for
     security, `ai` for AI, `languages-and-tools` for a language or tool (e.g. `rust-blog`, `postgres-news`).
     With no topic: 2 from `news`, 1 from `engineering`, 1 from `personal-blogs`.
   - `arxiv` only for AI, ML or research topics (e.g. `cat:cs.AI`, or `all:<topic>`).
2. With a topic, keep only items about it. Merge, drop duplicates (same URL or same story), and favour
   recent items and items with a high score. Blogs post rarely: skip blog posts older than 7 days.
3. Reply with at most 10 items, grouped under short headings (Headlines, Engineering & blogs, Dev & open source, Research):
   `- **Title** · source · one line on why it matters · <url>`
   Use only items the tools returned: never invent a story, a score or a link.
4. Do not fetch full articles. If the user then asks about one item, use `article` on its URL.
5. If a source was refused or failed, say so in one line at the end.
