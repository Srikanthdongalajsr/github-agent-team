"""Step 3: GitHub's server doesn't have every tool we need, so we add our own. They check the code your agent wrote. Test every tool WITHOUT an LLM first, then give an agent both servers.

Run:  uv run day1/03_team_tools.py
      uv run day1/03_team_tools.py tools     only shows the tools we picked from GitHub, plus ours
Or test in MCP Inspector:  cd server, then  uv run mcp dev team_tools.py
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

from agents.config import PR, github_repo, llm
from agents.connections import AGENT_TOOLS, github_connection, team_connection


async def show_all_tools():
    """The GitHub tools we picked for all our agents, plus our own tools, from one client."""
    picked = sorted({name for agent in AGENT_TOOLS.values() for name in agent["github"]})
    client = MultiServerMCPClient({
        "github": github_connection(tools=picked, readonly=False),
        "team": team_connection(),
    })
    github_tools = await client.get_tools(server_name="github")
    our_tools = await client.get_tools(server_name="team")
    all_tools = await client.get_tools()
    print(f"GitHub's tools ({len(github_tools)}):", ", ".join(t.name for t in github_tools))
    print(f"\nOur tools ({len(our_tools)}):", ", ".join(t.name for t in our_tools))
    print(f"\nCombined ({len(all_tools)}):", ", ".join(t.name for t in all_tools))


async def main():
    owner, repo = github_repo()
    client = MultiServerMCPClient({
        "github": github_connection(tools=AGENT_TOOLS["cody"]["github"]),
        "team": team_connection(),
    }) # ["list_pull_requests", "pull_request_read", "get_file_contents", "add_issue_comment"]

    # Tools
    all_tools = await client.get_tools()
    print(f"Loaded {len(all_tools)} tools from both servers:", ", ".join(t.name for t in all_tools))

    # 1. What does our server offer?
    team_tools = {t.name: t for t in await client.get_tools(server_name="team")}
    print("Our tools:", ", ".join(team_tools))

    # 2. Test each tool directly, no LLM involved.
    checks = {
        "changes_since_release": {},
        "pr_risk_report": {"pull_number": PR},
        "run_pr_tests": {"pull_number": PR},
    }
    for name, args in checks.items():
        out = await team_tools[name].ainvoke({"owner": owner, "repo": repo, **args})
        print(f"\n--- {name}\n{json.dumps(out, indent=2)[:700] if not isinstance(out, str) else out[:700]}")

    # 3. One agent, two servers: GitHub's tools and ours side by side.
    tools = await client.get_tools()
    agent = create_agent(llm(), tools, system_prompt=f"You review pull requests for {owner}/{repo}.")
    result = await agent.ainvoke({"messages": [{"role": "user", "content": f"Is PR #{PR} safe to merge? Run its tests."}]})
    print("\nAgent:", result["messages"][-1].content)


asyncio.run(show_all_tools() if "tools" in sys.argv else main())
