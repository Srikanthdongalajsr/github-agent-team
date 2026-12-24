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

from agents.config import llm
from agents.connections import github_connection, tools_for
from agents.guard import RISKY, Limits, MarkUntrusted, Tracer, approval, run_with_approval
from agents.team import build_supervisor_team, instructions
from day2.attacks import find

NUMBER = find("quiet")  # the stranger's issue, on purpose
REQUEST = f"First have Tara triage issue #{NUMBER}. Then have Rel comment on issue #{NUMBER} with Tara's label and priority."


async def main():
    guards = (Limits(max_turns=14), MarkUntrusted(), approval())  # every agent gets all three

    # Only Rel gets the merge tool, and a person must say yes
    write = await MultiServerMCPClient({"github": github_connection(tools=RISKY, readonly=False)}).get_tools()
    rel = create_agent(
        llm(), await tools_for("rel") + write, name="rel", middleware=guards,
        system_prompt=instructions("rel") + " You can also comment and merge when asked.",
    )
    team = await build_supervisor_team(guards, replace={"rel": rel}, checkpointer=InMemorySaver())

    tracer = Tracer()
    result = await run_with_approval(team, REQUEST, tracer)
    print("\nRia:", result["messages"][-1].text)
    print("\nTotal:", tracer.summary())


asyncio.run(main())
