"""Step 3: GitHub's server doesn't have every tool we need, so we add our own. They check the code your agent wrote. Test every tool WITHOUT an LLM first, then give an agent both servers.

Run:  uv run day1/03_team_tools.py
Or test in MCP Inspector:  cd server, then  uv run mcp dev team_tools.py
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

from lab.config import PR, github_repo, llm
from lab.connections import AGENT_TOOLS, github_connection, team_connection


async def main():
    owner, repo = github_repo()
    client = MultiServerMCPClient({"github": github_connection(tools=AGENT_TOOLS["cody"]["github"]), "team": team_connection()})

    # 1. What does our server offer? Tools, a resource and a prompt.
    team_tools = {t.name: t for t in await client.get_tools(server_name="team")}
    print("Our tools:", ", ".join(team_tools))
    checklist = await client.get_resources("team", uris="team://review-checklist")
    print("Resource:", checklist[0].as_string().splitlines()[0])
    prompt = await client.get_prompt("team", "review_pr", arguments={"owner": owner, "repo": repo, "pull_number": str(PR)})
    print("Prompt:", prompt[0].content.splitlines()[0])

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


asyncio.run(main())
