"""The team: Ria (manager) + three specialists, built two ways.

  build_specialists()      Tara (triage), Cody (code review), Rel (releases), each with only its own tools
  build_supervisor_team()  pattern 1, SUPERVISOR: Ria calls specialists like tools; control always comes back to her
  build_handoff_team()     pattern 2, HANDOFF: an agent passes the work on with a ticket (goal + notes)
"""
import json
from typing import Annotated, TypedDict

from langchain.agents import create_agent
from langchain.messages import AIMessage, HumanMessage, ToolMessage
from langchain.tools import tool
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import Command

from .config import github_repo, llm
from .connections import tools_for

ROLES = {
    "tara": (
        "You are Tara, the triage specialist for the GitHub repo {owner}/{repo}. "
        "You read issues, spot duplicates with search_issues (it matches by meaning; check closed issues too), and say how to label and prioritise them "
        "(bug / feature / docs, high / medium / low). When asked to file an issue, check it isn't already known, "
        "then create it with issue_write. You never review code or plan releases."
    ),
    "cody": (
        "You are Cody, the code reviewer for the GitHub repo {owner}/{repo}. "
        "For a pull request: call pr_risk_report, read the diff with pull_request_read (method get_diff), "
        "and call run_pr_tests. Then answer APPROVE or REQUEST CHANGES with the exact problems. "
        "A PR whose tests fail, or whose new code has no test, is never approved. "
        "Only when asked to post it, put your review on the PR once with add_issue_comment (use the PR number)."
    ),
    "rel": (
        "You are Rel, the release manager for the GitHub repo {owner}/{repo}. "
        "Use changes_since_release to see what was merged since the last release, "
        "then write short release notes grouped by Features / Fixes / Docs and give the next version. "
        "When asked to update the changelog: create a branch from main, read CHANGELOG.md, send back the whole file "
        "with your notes added, and open a pull request."
    ),
}
DESCRIPTIONS = {
    "tara": "Triage specialist: reads issues, finds duplicates, suggests labels and priority, files new issues.",
    "cody": "Code reviewer: reviews a pull request, runs its tests, says APPROVE or REQUEST CHANGES, and can post the review.",
    "rel": "Release manager: what changed since the last release, release notes, next version, updates the changelog.",
}
RULES = (
    " Always pass owner='{owner}' and repo='{repo}' to tools. "
    "If a tool fails, say what failed instead of guessing. End with a clear, complete answer."
)


async def build_specialists(extra_tools: dict | None = None, middleware: tuple = ()) -> dict:
    owner, repo = github_repo()
    team = {}
    for name in ROLES:
        tools = await tools_for(name) + (extra_tools or {}).get(name, [])
        prompt = (ROLES[name] + RULES).format(owner=owner, repo=repo)
        team[name] = create_agent(llm(), tools, system_prompt=prompt, name=name, middleware=middleware)
    return team


# ------------------------------------------------------------ pattern 1: supervisor (agents as tools)

def _as_tool(name: str, agent):
    @tool(f"ask_{name}", description=DESCRIPTIONS[name] + " Give it one clear task.")
    async def ask(task: str) -> str:
        result = await agent.ainvoke({"messages": [{"role": "user", "content": task}]})
        return result["messages"][-1].content

    return ask


async def build_supervisor_team(middleware: tuple = (), replace: dict | None = None, checkpointer=None):
    # Day 2 passes limits and defences as middleware, and swaps in a Rel who must ask before writing
    team = await build_specialists(middleware=middleware) | (replace or {})
    return create_agent(
        llm(),
        [_as_tool(name, agent) for name, agent in team.items()],
        name="ria",
        middleware=middleware,
        checkpointer=checkpointer,
        system_prompt=(
            "You are Ria, the manager of a small GitHub team. You never do the work yourself. "
            "Send each part of the request to the right specialist (ask_tara, ask_cody, ask_rel), "
            "one at a time. A specialist sees only what you write, so include every fact they need, word for word. "
            "Then combine their answers into one short reply for the maintainer."
        ),
    )


# ------------------------------------------------------------ pattern 2: handoffs (the baton passes)

class TeamState(TypedDict):
    messages: Annotated[list, add_messages]  # what the maintainer sees
    request: str                             # the original request
    ticket: dict                             # the handoff: who it's from, goal, notes
    hops: int                                # how many handoffs so far


MAX_HOPS = 4  # a first taste of Day 2's limits


def _handoff_tool(to: str):
    @tool(f"transfer_to_{to}", return_direct=True,
          description=f"Hand the work to {to}. {DESCRIPTIONS[to]} "
                      "Write the goal, and notes with everything you found that they will need.")
    def transfer(goal: str, notes: str) -> str:
        return json.dumps({"to": to, "goal": goal, "notes": notes})

    return transfer


def _ticket_text(state: TeamState) -> str:
    ticket = state.get("ticket")
    text = f"Request from the maintainer: {state['request']}"
    if ticket:
        text += (f"\n\nHandoff ticket from {ticket['from']}:\nGoal: {ticket['goal']}\n"
                 f"Notes: {ticket['notes']}")
    return text


def _node(name: str, agent):
    async def run(state: TeamState) -> Command:
        result = await agent.ainvoke({"messages": [HumanMessage(_ticket_text(state))]})
        last = result["messages"][-1]

        if isinstance(last, ToolMessage) and last.name.startswith("transfer_to_"):
            handoff = json.loads(last.content)
            if state["hops"] >= MAX_HOPS:
                return Command(goto=END, update={"messages": [AIMessage(
                    "Stopped: too many handoffs. Here is what we have so far:\n" + handoff["notes"])]})
            note = AIMessage(f"[{name} -> {handoff['to']}] {handoff['goal']}", name=name)
            return Command(
                goto=handoff["to"],
                update={"messages": [note], "hops": state["hops"] + 1,
                        "ticket": {"from": name, "goal": handoff["goal"], "notes": handoff["notes"]}},
            )
        return Command(goto=END, update={"messages": [AIMessage(last.content, name=name)]})

    return run


def build_router(middleware: tuple = ()):
    """Ria for the handoff team: she only decides who starts."""
    return create_agent(
        llm(),
        [_handoff_tool(name) for name in ROLES],
        name="ria",
        middleware=middleware,
        system_prompt=(
            "You are Ria, the manager of a small GitHub team. Read the request and hand it to the ONE "
            "specialist who should start. Specialists can pass the work on to each other. "
            "If the request has nothing to do with the repo, answer briefly yourself."
        ),
    )


async def build_handoff_team(middleware: tuple = ()):
    team = await build_specialists(middleware=middleware, extra_tools={
        name: [_handoff_tool(other) for other in ROLES if other != name] for name in ROLES
    })
    ria = build_router(middleware)

    graph = StateGraph(TeamState)
    graph.add_node("ria", _node("ria", ria), destinations=tuple(ROLES) + (END,))
    for name, agent in team.items():
        graph.add_node(name, _node(name, agent), destinations=tuple(o for o in ROLES if o != name) + (END,))
    graph.add_edge(START, "ria")
    return graph.compile()


def start_state(request: str) -> TeamState:
    return {"messages": [HumanMessage(request)], "request": request, "ticket": {}, "hops": 0}
