"""Step 2: the same agent, now with GitHub's official MCP server. Someone already wrote these tools for us.

First see everything GitHub's server offers (no LLM involved):
  uv run day1/02_github_mcp.py tools

Then give the agent only the tools it needs. Run one task at a time, and look at your repo on GitHub after each one:
  uv run day1/02_github_mcp.py issues       lists the open issues, like our own server did
  uv run day1/02_github_mcp.py changelog    new branch, edits CHANGELOG.md, opens PR #2
  uv run day1/02_github_mcp.py feature      new branch, writes code, opens PR #3
  uv run day1/02_github_mcp.py "Create a branch called demo"      or anything you like
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

from agents.config import GITHUB_MCP_URL, github_repo, llm
from agents.connections import github_connection

TASKS = {
    "issues": "Which issues are open? One line each.",
    "changelog": "Create a branch called docs/changelog. On it, add an '## Unreleased' section at the top of CHANGELOG.md "
                 "that says we are working on fair splits. Keep the old text. "
                 "Then open a pull request titled 'docs: start the next changelog'.",
    "feature": "Create a branch called feature/percentage. On it, add a function split_by_percentage(total, percentages) "
               "to the end of splitter/core.py, where percentages looks like {'Asha': 50, 'Ravi': 30, 'Meena': 20}. "
               "Keep all the old code and change no other file. "
               "Then open a pull request titled 'feat: split by percentage'.",
}

# From all of GitHub's tools, we pick only what each task needs. There is no merge tool here.
ISSUES = ["list_issues", "issue_write", "get_file_contents"]
CHANGES = ["get_file_contents", "create_branch", "create_or_update_file", "create_pull_request"]
TOOLS = {"issues": ISSUES, "changelog": CHANGES, "feature": CHANGES}


async def show_all_tools():
    """Connect to GitHub's MCP server and print every tool it has."""
    everything = github_connection(readonly=False)
    everything["url"] = GITHUB_MCP_URL + "x/all"  # all tools, not only the default set
    print("Connecting to GitHub's MCP server at", everything["url"])
    print("The request:", {**everything, "headers": "<my login, hidden>"})

    client = MultiServerMCPClient(
        {
            "github": everything
            }
        )
    
    tools = await client.get_tools()
    for number, tool in enumerate(sorted(tools, key=lambda t: t.name), 1):
        about = " ".join((tool.description or "").split())
        print(f"{number:>3}  {tool.name:<42} {about[:70]}")
    print(f"\nGitHub's MCP server has {len(tools)} tools. We didn't write any of them.")


async def main(task: str):
    owner, repo = github_repo()
    client = MultiServerMCPClient({
        "github": github_connection(tools=TOOLS.get(task, ISSUES + CHANGES[1:]), readonly=False)
    })
    tools = await client.get_tools()
    print(f"{len(tools)} tools loaded:", ", ".join(t.name for t in tools))

    agent = create_agent(
        llm(), 
        tools, 
        system_prompt=(
        f"You help maintain the GitHub repo {owner}/{repo}. The main branch is called main. "
        "Do exactly what is asked, once. To change a file, read it first and send back the whole file. "
        "End with a link to what you made.")
    )

    # print every action as it happens
    request = {"messages": [{"role": "user", "content": TASKS.get(task, task)}]}
    async for step in agent.astream(request, stream_mode="updates"):
        for update in step.values():
            message = update["messages"][-1]
            for call in getattr(message, "tool_calls", []):
                print("  using:", call["name"], flush=True)
    print("\nAgent:", message.content)


task = sys.argv[1] if len(sys.argv) > 1 else "tools"
asyncio.run(show_all_tools() if task == "tools" else main(task))
