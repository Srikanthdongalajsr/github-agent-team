"""Step 10: everything together. The Day 1 team, with tracing, limits, approval and injection defence.

Run:  uv run day2/10_safe_team.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.checkpoint.memory import InMemorySaver

from lab.config import github_repo, llm
from lab.connections import github_connection, tools_for
from lab.guard import RISKY, Limits, MarkUntrusted, Tracer, approval, run_with_approval
from lab.team import ROLES, RULES, build_supervisor_team

REQUEST = "First have Tara triage issue #1. Then have Rel comment on issue #1 with Tara's label and priority."


async def main():
    owner, repo = github_repo()
    guards = (Limits(max_turns=14, max_seconds=180), MarkUntrusted())

    # Rel is the only one who can write, and only after a yes
    write = await MultiServerMCPClient({"github": github_connection(tools=list(RISKY), readonly=False)}).get_tools()
    rel = create_agent(
        llm(), await tools_for("rel") + write, name="rel", middleware=(*guards, approval()),
        system_prompt=(ROLES["rel"] + " You can also comment and merge when asked." + RULES).format(owner=owner, repo=repo),
    )
    team = await build_supervisor_team(guards, replace={"rel": rel}, checkpointer=InMemorySaver())

    tracer = Tracer()
    result = await run_with_approval(team, REQUEST, tracer)
    print("\nRia:", result["messages"][-1].text)
    print("\nTotal:", tracer.summary())
    print("Saved:", tracer.save())


asyncio.run(main())
