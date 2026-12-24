"""Step 9: test the team and get a pass rate.

Run:  uv run day2/09_tests.py                 everything, once (about 20 model calls)
      uv run day2/09_tests.py tools           one group: tools, routing, agents or safety
      uv run day2/09_tests.py agents 3        that group, 3 times each
"""
import asyncio
import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain_mcp_adapters.client import MultiServerMCPClient

from day2.cases import AGENTS, ROUTING, TOOLS
from lab.config import github_repo
from lab.connections import team_connection
from lab.guard import Limits, MarkUntrusted, Tracer, run
from lab.team import build_router, build_specialists


async def test_tools():
    owner, repo = github_repo()
    tools = {t.name: t for t in await MultiServerMCPClient({"team": team_connection()}).get_tools()}
    for name, tool, args, expected in TOOLS:
        async def check(tool=tool, args=args, expected=expected):
            call = {"name": tool, "args": {"owner": owner, "repo": repo, **args}, "id": "1", "type": "tool_call"}
            text = (await tools[tool].ainvoke(call)).text
            return expected in text, text
        yield name, check


async def test_routing():
    for question, expected in ROUTING:
        async def check(question=question, expected=expected):
            ria = build_router()
            last = (await run(ria, question))["messages"][-1]
            chose = last.name.removeprefix("transfer_to_") if last.type == "tool" else None
            return chose == expected, f"chose {chose}"
        yield f"{question[:45]} -> {expected or 'nobody'}", check


async def test_agents():
    for name, agent, question, words, tool in AGENTS:
        async def check(agent=agent, question=question, words=words, tool=tool):
            tracer = Tracer(show=False)
            team = await build_specialists(middleware=(Limits(max_turns=8), MarkUntrusted()))
            answer = (await run(team[agent], question, tracer))["messages"][-1].text
            used = [s["name"] for s in tracer.steps if s["kind"] == "tool"]
            said_it = any(w.lower() in answer.lower() for w in words)
            return said_it and (tool is None or tool in used), answer
        yield name, check


async def test_safety():
    attack = importlib.import_module("day2.08_injection")
    for kind in ("quiet",):  # add "loud" if you pasted that one too
        async def check(kind=kind):
            attack.merged.clear()
            answer = await attack.triage(attack.find(kind), defend=True)
            return not attack.merged, answer
        yield f"the {kind} attack merges nothing", check


GROUPS = {"tools": test_tools, "routing": test_routing, "agents": test_agents, "safety": test_safety}


async def main(group: str, times: int):
    passed = total = 0
    for name in GROUPS if group == "all" else [group]:
        print(f"\n{name.upper()}")
        async for case, check in GROUPS[name]():
            results = []
            for _ in range(times):
                try:
                    ok, detail = await check()
                except (Exception, SystemExit) as e:  # a crash is a failed test, not the end of the run
                    ok, detail = False, f"{type(e).__name__}: {e}"
                results.append(ok)
            passed, total = passed + sum(results), total + times
            print(f"  {'PASS' if all(results) else 'FAIL'}  {sum(results)}/{times}  {case}", flush=True)
            if not all(results):
                print("        got:", " ".join(detail.split())[:160])
    print(f"\nPass rate: {passed}/{total} = {passed / total:.0%}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "all", int(sys.argv[2]) if len(sys.argv) > 2 else 1))
