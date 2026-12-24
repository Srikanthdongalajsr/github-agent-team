"""Step 1: connect an agent to GitHub's official MCP server. No tools written by us.

Run:  uv run day1/01_connect_github_mcp.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

from lab.config import github_repo, llm
from lab.connections import github_connection


async def main():
    owner, repo = github_repo()

    # Only the issues toolset, read-only. The server hides everything else.
    client = MultiServerMCPClient({"github": github_connection(toolsets="issues")})
    tools = await client.get_tools()
    print(f"{len(tools)} tools loaded:", ", ".join(t.name for t in tools))

    max_agent = create_agent(llm(), tools, system_prompt=f"You help maintain the GitHub repo {owner}/{repo}.")
    result = await max_agent.ainvoke({"messages": [{"role": "user", "content": "Which issues are open? One line each."}]})
    print("\nMax:", result["messages"][-1].content)


asyncio.run(main())
