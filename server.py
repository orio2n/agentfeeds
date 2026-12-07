"""MCP server exposing the agentfeeds extractors over stdio, as compact text to save the agent's tokens."""
import functools
from textwrap import shorten
from urllib.error import URLError

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

import agentfeeds as af

SUMMARY_CHARS = 200
ARTICLE_CHARS = 12_000

mcp = MCPServer(
    "agentfeeds",
    instructions="Build a personal English news feed: list_sources, rss, hackernews, github_trending, arxiv "
                 "return news items; article fetches full text; add_source/remove_source manage the user's own "
                 "feeds (rss 'my-sources' reads them all). Sites that opt out of bots are refused.",
)


def as_text(result) -> str:
    """One line per item instead of indented JSON: about 4x fewer tokens for the same facts."""
    if isinstance(result, af.Article):
        text = result.text[:ARTICLE_CHARS] + ("\n[truncated]" if len(result.text) > ARTICLE_CHARS else "")
        meta = " · ".join(filter(None, [result.site, result.author, result.published]))
        return f"{result.title}\n{meta}\n{result.url}\n\n{text}"
    if isinstance(result, str):
        return result
    if isinstance(result, dict):
        return "\n".join(f"{category}: {', '.join(names) or '(none yet)'}" for category, names in result.items())
    if not result:
        return "no items"
    mixed = len({i.source for i in result}) > 1  # a category fetch: name the source on each line
    lines = [] if mixed else [f"source: {result[0].source}"]
    for i in result:
        meta = [
            i.published and f"{i.published:%Y-%m-%d %H:%M}",
            i.score is not None and f"score {i.score}",
            i.author and f"by {i.author}",
            i.comments_url and not i.comments_url.startswith(i.url) and f"discuss {i.comments_url}",
        ]
        lines.append(" | ".join([f"- {i.title}", i.url, *filter(None, [mixed and i.source, *meta])]))
        if i.summary:
            lines.append("  " + shorten(i.summary, SUMMARY_CHARS, placeholder=" …"))
    return "\n".join(lines)


def as_tool(fn):
    """Return compact text, and pass expected failures (site opt-out, bad URL, network) to the agent."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs) -> str:
        try:
            return as_text(fn(*args, **kwargs))
        except (PermissionError, ValueError, URLError, TimeoutError) as e:
            raise ToolError(str(e)) from e
    wrapper.__annotations__ = {**fn.__annotations__, "return": str}
    return wrapper


for tool in (af.list_sources, af.rss, af.hackernews, af.github_trending, af.arxiv, af.article,
             af.add_source, af.remove_source):
    mcp.add_tool(as_tool(tool), structured_output=False)

if __name__ == "__main__":
    mcp.run()
