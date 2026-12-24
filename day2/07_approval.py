"""Step 7: Rel can write now, but a person says yes first.

Run:  uv run day2/07_approval.py merge      say no
      uv run day2/07_approval.py comment    say yes, then look at the pull request on GitHub
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.checkpoint.memory import InMemorySaver

from agents.config import PR, github_repo, llm
from agents.connections import github_connection
from agents.guard import RISKY, Tracer, approval, run_with_approval

REQUESTS = {
    "merge": f"Merge PR #{PR}.",
    "comment": f"Comment on PR #{PR} that it is in review, and that we still need a test for it.",
}


async def main(which: str):
    owner, repo = github_repo()
    client = MultiServerMCPClient({"github": github_connection(tools=["pull_request_read", *RISKY], readonly=False)})
    rel = create_agent(
        llm(), await client.get_tools(), name="rel",
        system_prompt=f"You are Rel, the release manager for the GitHub repo {owner}/{repo}. Do what the maintainer asks.",
        middleware=[approval()],        # which tools need a yes
        checkpointer=InMemorySaver(),   # remembers where we paused
    )
    result = await run_with_approval(rel, REQUESTS[which], Tracer())
    print("\nRel:", result["messages"][-1].text)


asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "merge"))
