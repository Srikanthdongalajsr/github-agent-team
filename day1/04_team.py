"""Step 4: the team. Same specialists, two patterns. Look at your repo on GitHub after each request.

Run:  uv run day1/04_team.py handoff 1        Tara files a new issue
      uv run day1/04_team.py handoff 2        Cody reviews your agent's code, on the pull request
      uv run day1/04_team.py handoff 3        Rel updates the changelog (first merge PR #2 yourself, on GitHub)
      uv run day1/04_team.py supervisor 2     the same team, the other pattern
      uv run day1/04_team.py handoff "your own request"
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lab.config import PR
from lab.team import build_handoff_team, build_supervisor_team, start_state

REQUESTS = {
    "1": "A user reports: splitting a bill with an empty list of friends crashes. If we don't know about it yet, file an issue.",
    "2": f"Review PR #{PR} and post your review on it.",
    "3": "Find out what was merged since the last release, and update the changelog on a new branch called release/next.",
}


async def main(pattern: str, which: str):
    request = REQUESTS.get(which, which)
    print("Request:", request, "\nWorking, this can take a minute or two...", flush=True)
    if pattern == "supervisor":
        ria = await build_supervisor_team()
        result = await ria.ainvoke({"messages": [{"role": "user", "content": request}]})
        calls = [c["name"] for m in result["messages"] for c in getattr(m, "tool_calls", [])]
        print(f"\nRia asked: {calls}\n{result['messages'][-1].content}")
    else:
        team = await build_handoff_team()
        result = await team.ainvoke(start_state(request))
        for m in result["messages"][1:]:
            print(m.content if m.content.startswith("[") else f"\n{m.name}: {m.content}")


asyncio.run(main(*(sys.argv[1:] + ["handoff", "1"][len(sys.argv) - 1:])[:2]))
