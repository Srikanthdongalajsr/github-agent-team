"""Extra: the too-many-tools problem, measured on GitHub's real server.

We load the same server three ways and count the tools and the tokens their descriptions cost
on EVERY call to the model.

Run:  uv run day1/extra_tool_count.py
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain_mcp_adapters.client import MultiServerMCPClient

from agents.config import GITHUB_MCP_URL
from agents.connections import AGENT_TOOLS, github_connection


def cost(tools) -> int:
    """Rough token count of the tool definitions the model must read (about 4 characters a token)."""
    text = "".join(t.name + (t.description or "") + json.dumps(t.args_schema if isinstance(t.args_schema, dict)
                   else t.args_schema.model_json_schema()) for t in tools)
    return len(text) // 4


async def load(label: str, connection: dict):
    tools = await MultiServerMCPClient({"github": connection}).get_tools()
    print(f"{label:<38} {len(tools):>4} tools   ~{cost(tools):>6,} tokens on every model call")


async def main():
    everything = github_connection(readonly=False)
    everything["url"] = GITHUB_MCP_URL + "x/all"
    await load("Every toolset (/x/all)", everything)
    await load("Default toolsets", github_connection(readonly=False))
    await load("Default, read-only", github_connection())
    await load("Only Cody's tools (X-MCP-Tools)", github_connection(tools=AGENT_TOOLS["cody"]["github"]))


asyncio.run(main())
