"""Step 6: a budget for the whole team. Turn the dials down and watch it stop.

Run:  uv run day2/06_limits.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lab.config import PR
from lab.guard import Limits, Tracer, run
from lab.team import build_supervisor_team

REQUEST = f"Is PR #{PR} safe to merge?"

# The three dials. 3 turns is too few on purpose. What is the smallest number that still gets a good answer?
MAX_TURNS = 3
MAX_SECONDS = 120
MAX_TOKENS = 30_000


async def main():
    limits = Limits(MAX_TURNS, MAX_SECONDS, MAX_TOKENS)
    team = await build_supervisor_team(middleware=(limits,))
    tracer = Tracer()
    result = await run(team, REQUEST, tracer, max_seconds=MAX_SECONDS)
    print("\nRia:", result["messages"][-1].text)
    print("\nTotal:", tracer.summary())


asyncio.run(main())
