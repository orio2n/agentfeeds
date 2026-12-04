"""MCP server exposing the agentfeeds extractors over stdio."""
import functools
from urllib.error import URLError

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

import agentfeeds as af

mcp = MCPServer(
    "agentfeeds",
    instructions="Build a personal English news feed: list_sources, rss, hackernews, github_trending, arxiv "
                 "return typed items; article fetches full text. Sites that opt out of bots are refused.",
)


def explain_errors(fn):
    """Pass expected failures (site opt-out, bad URL, network) to the agent instead of a generic error."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except (PermissionError, ValueError, URLError, TimeoutError) as e:
            raise ToolError(str(e)) from e
    return wrapper


for tool in (af.list_sources, af.rss, af.hackernews, af.github_trending, af.arxiv, af.article):
    mcp.add_tool(explain_errors(tool))

if __name__ == "__main__":
    mcp.run()
