"""Step 1: connect an agent to GitHub's official MCP server and give it real work. No tools written by us.

Run one task at a time, and look at your repo on GitHub after each one:
  uv run day1/01_connect_github_mcp.py issue        creates issue #1
  uv run day1/01_connect_github_mcp.py changelog    new branch, edits CHANGELOG.md, opens PR #2
  uv run day1/01_connect_github_mcp.py feature      new branch, writes code, opens PR #3
  uv run day1/01_connect_github_mcp.py "Which issues are open?"      or anything you like
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

from lab.config import github_repo, llm
from lab.connections import github_connection

TASKS = {
    "issue": "split_equal(100, 3 friends) gives 33.33 each, which adds up to 99.99. "
             "Read splitter/core.py to see why, then create an issue about it.",
    "changelog": "Create a branch called docs/changelog. On it, add an '## Unreleased' section at the top of CHANGELOG.md "
                 "that says we are working on fair splits. Keep the old text. "
                 "Then open a pull request titled 'docs: start the next changelog'.",
    "feature": "Create a branch called feature/percentage. On it, add a function split_by_percentage(total, percentages) "
               "to the end of splitter/core.py, where percentages looks like {'Asha': 50, 'Ravi': 30, 'Meena': 20}. "
               "Keep all the old code and change no other file. "
               "Then open a pull request titled 'feat: split by percentage'.",
}

# Load only the tools the task needs. There is no merge tool here.
ISSUES = ["list_issues", "issue_write", "get_file_contents"]
CHANGES = ["get_file_contents", "create_branch", "create_or_update_file", "create_pull_request"]
TOOLS = {"issue": ISSUES, "changelog": CHANGES, "feature": CHANGES}


async def main(task: str):
    owner, repo = github_repo()
    client = MultiServerMCPClient({"github": github_connection(tools=TOOLS.get(task, ISSUES + CHANGES[1:]), readonly=False)})
    tools = await client.get_tools()
    print(f"{len(tools)} tools loaded:", ", ".join(t.name for t in tools))

    agent = create_agent(llm(), tools, system_prompt=(
        f"You help maintain the GitHub repo {owner}/{repo}. The main branch is called main. "
        "Do exactly what is asked, once. To change a file, read it first and send back the whole file. "
        "End with a link to what you made."))

    # print every action as it happens
    request = {"messages": [{"role": "user", "content": TASKS.get(task, task)}]}
    async for step in agent.astream(request, stream_mode="updates"):
        for update in step.values():
            message = update["messages"][-1]
            for call in getattr(message, "tool_calls", []):
                print("  using:", call["name"], flush=True)
    print("\nAgent:", message.content)


asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "issue"))
