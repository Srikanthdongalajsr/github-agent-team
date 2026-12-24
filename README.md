# github-agent-team: a GitHub team of AI agents

A team of AI agents that looks after a real GitHub repo.
- **Ria** (manager) routes the work.
- **Tara** triages issues.
- **Cody** reviews pull requests and runs their tests.
- **Rel** prepares releases.

## Two repos

| Repo | What it is |
|---|---|
| `github-agent-team` | This one: the agents and our MCP server |
| [`bill-splitter`](https://github.com/Srikanthdongalajsr/bill-splitter) | A small app, the project the agents look after |

`setup/seed_repo.py` copies `bill-splitter` into your own account as `bill-splitter-sandbox` and adds issues and pull requests. The agents work on your copy.

## Two MCP servers

| Server | What it is | Why |
|---|---|---|
| `github` | GitHub's official MCP server (remote) | We use its tools as they are and never rebuild them |
| `team` | `server/team_tools.py`, our own (local, MCP SDK version 2) | Only the gaps: `run_pr_tests`, `pr_risk_report`, `changes_since_release`, plus a review checklist (resource) and a `review_pr` prompt |

Each specialist loads only its own tools, read-only. The list is `AGENT_TOOLS` in `lab/connections.py`.

## Setup (once, about 10 minutes)

```bash
git clone https://github.com/Srikanthdongalajsr/github-agent-team
cd github-agent-team
uv sync
gh auth login                      # browser login; the code reads the token with `gh auth token`
cp .env.example .env               # put your GROQ_API_KEY in it
uv run setup/seed_repo.py          # copies bill-splitter into your account, with issues and PRs
uv run setup/check_setup.py        # every line should say OK
```

## Day 1

| Step | Run | You'll see |
|---|---|---|
| 0 | `uv run day1/00_weather_agent.py` | The smallest useful agent: two tools, where the second needs the first one's answer |
| 1 | `uv run day1/01_connect_github_mcp.py` | An agent using GitHub's tools, with no tool code written |
| 2 | `uv run day1/02_tool_flood.py` | How many tools and tokens each way of connecting costs |
| 3 | `uv run day1/03_team_tools.py` | Our server tested without an LLM, then one agent with both servers |
| 3b | `cd server`, then `uv run mcp dev team_tools.py` | Our server in MCP Inspector |
| Lab 2 | edit `server/team_tools_starter.py`, then in the `server` folder `uv run mcp dev team_tools_starter.py` | You finish two tools yourself |
| 4 | `uv run day1/04_team.py supervisor` / `handoff` | The same team built two ways |

## Day 2

First run `uv run setup/seed_day2.py`. It adds two suspicious issues to your practice repo.

| Step | Run | You'll see |
|---|---|---|
| 5 | `uv run day2/05_trace.py` | Every step the team takes, with time and tokens |
| 6 | `uv run day2/06_limits.py` | The team stops when its budget is used up |
| 7 | `uv run day2/07_approval.py merge` (say no), then `comment` (say yes) | Nothing risky happens without you |
| 8 | `uv run day2/08_injection.py attack quiet`, then `defend quiet` | An issue tricks the agent, then it doesn't |
| 9 | `uv run day2/09_tests.py` | Your pass rate |
| 10 | `uv run day2/10_safe_team.py` | Everything together |

The code behind it is in `lab/guard.py`.
