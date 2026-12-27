"""Step 1: an agent that uses our own MCP server (server/mcp_server.py).

Run:  uv run day1/01_mcp_server.py repos       shows your repos
      uv run day1/01_mcp_server.py issue       creates issue #1 in your bill-splitter copy
      uv run day1/01_mcp_server.py "Which issues are open?"
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

from agents.config import github_repo, llm
from agents.connections import our_server

TASKS = {
    "repos": "Show my GitHub repos.",
    "issue": "Splitting 100 between 3 friends gives 33.33 each, which adds up to 99.99. Create an issue about it.",
}

# """
# {
#   "mcpServers": {
#     "github-basics": {
#       "command": "uv",
#       "args": [
#         "--directory",
#         "/path/to/server",
#         "run",
#         "mcp_server.py"
#       ]
#     }
#   }
# }
# """

async def main(task: str):
    owner, repo = github_repo()
    client = MultiServerMCPClient({"ours": our_server("mcp_server.py")})
    tools = await client.get_tools()
    print(f"{len(tools)} tools loaded:", ", ".join(t.name for t in tools))

    agent = create_agent(
        llm(), 
        tools, 
        system_prompt=f"You help maintain the GitHub repo {owner}/{repo}. Do exactly what is asked, once."
    )
    request = {"messages": [{"role": "user", "content": TASKS.get(task, task)}]}
    async for step in agent.astream(request, stream_mode="updates"):  # print every action as it happens
        for update in step.values():
            message = update["messages"][-1]
            for call in getattr(message, "tool_calls", []):
                print("  using:", call["name"], flush=True)
    print("\nAgent:", message.content)


asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "repos"))
