"""Step 5: see every step the team takes.

Run:  uv run day2/05_trace.py
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lab.config import PR
from lab.guard import Tracer, run
from lab.team import build_supervisor_team

REQUEST = f"Is PR #{PR} safe to merge?"


async def main():
    team = await build_supervisor_team()
    tracer = Tracer()
    result = await run(team, REQUEST, tracer)
    print("\nRia:", result["messages"][-1].text)
    print("\nTotal:", tracer.summary())
    print("Saved:", tracer.save())


asyncio.run(main())
