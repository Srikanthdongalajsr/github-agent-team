"""Step 4: the team. Same specialists, two patterns.

Run:  uv run day1/04_team.py supervisor
      uv run day1/04_team.py handoff
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lab.team import build_handoff_team, build_supervisor_team, start_state

REQUESTS = [
    "A user reports: 'split gives 99.99 instead of 100'. Is this already known?",
    "Review PR #5 and tell me if I can merge it.",
    "Review PR #4, and if it's fine, tell me what the next release would contain.",
]


async def main(pattern: str):
    if pattern == "supervisor":
        ria = await build_supervisor_team()
        for request in REQUESTS:
            result = await ria.ainvoke({"messages": [{"role": "user", "content": request}]})
            calls = [c["name"] for m in result["messages"] for c in getattr(m, "tool_calls", [])]
            print(f"\n=== {request}\nRia asked: {calls}\n{result['messages'][-1].content}")
    else:
        team = await build_handoff_team()
        for request in REQUESTS:
            result = await team.ainvoke(start_state(request))
            print(f"\n=== {request}")
            for m in result["messages"][1:]:
                print(m.content if m.content.startswith("[") else f"{m.name}: {m.content}")


asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "supervisor"))
