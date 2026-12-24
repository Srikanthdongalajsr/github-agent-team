# github-agent-team: a GitHub team of AI agents

A team of AI agents that looks after a real GitHub repo.
- **Ria** (manager) routes the work.
- **Tara** finds issues and files new ones.
- **Cody** reviews pull requests, runs their tests and posts the review.
- **Rel** updates the changelog in a pull request.

They can propose anything, but nobody can merge. You do that.

## Two repos

| Repo | What it is |
|---|---|
| `github-agent-team` | This one: the agents and our MCP server |
| [`bill-splitter`](https://github.com/Srikanthdongalajsr/bill-splitter) | A small, clean app: the project the agents work on. You make your own copy |

Your copy starts with no issues and no pull requests. Your agents create them.

## Two MCP servers

| Server | What it is | Why |
|---|---|---|
| `github` | GitHub's official MCP server (remote) | We use its tools as they are and never rebuild them |
| `team` | `server/team_tools.py`, our own (local, MCP SDK version 2) | Only the gaps: `run_pr_tests`, `pr_risk_report`, `changes_since_release`, plus a review checklist (resource) and a `review_pr` prompt |

Each specialist loads only its own tools. The list is `AGENT_TOOLS` in `lab/connections.py`.

## Setup (once)

```bash
git clone https://github.com/Srikanthdongalajsr/github-agent-team
cd github-agent-team
uv sync
gh auth login                      # browser login; the code reads the token with `gh auth token`
gh repo create my-bill-splitter --template Srikanthdongalajsr/bill-splitter --private
```

Copy `.env.example` to a new file named `.env`. Fill in `GROQ_API_KEY`, and put your GitHub name in `GITHUB_REPO`. Then:

```bash
uv run setup/check_setup.py        # every line should say OK
```

Use a new copy, not a fork: GitHub turns Issues off in forks.

## Day 1

| Step | Run | You'll see |
|---|---|---|
| 0 | `uv run day1/00_weather_agent.py` | The smallest useful agent: two tools, where the second needs the first one's answer |
| 1 | `uv run day1/01_connect_github_mcp.py issue` | Your agent creates issue #1 |
| 1 | same, with `changelog` | A new branch, an edited file and PR #2. Merge it yourself on GitHub |
| 1 | same, with `feature` | Your agent writes code and opens PR #3 |
| 2 | `uv run day1/02_tool_flood.py` | How many tools and tokens each way of connecting costs |
| 3 | `uv run day1/03_team_tools.py` | Our tools check the code in PR #3, then one agent uses both servers |
| 3b | `cd server`, then `uv run mcp dev team_tools.py` | Our server in MCP Inspector |
| Lab 2 | edit `server/team_tools_starter.py`, then in the `server` folder `uv run mcp dev team_tools_starter.py` | You finish two tools yourself |
| 4 | `uv run day1/04_team.py handoff 1` | Tara files a new issue |
| 4 | `handoff 2` | Cody posts a review on PR #3 |
| 4 | `handoff 3` | Rel opens a changelog pull request |
| 4 | `supervisor 2` | The same team, the other pattern |

If your feature pull request isn't #3, add `PR_NUMBER=...` to `.env`.

The free Groq plan has a limit per minute and per day. If a step is slow, it is waiting for the limit. Run one step at a time.

## Day 2

Before step 8, run `uv run day2/attacks.py quiet` and paste what it prints into a new issue in your repo. You are playing the stranger.

| Step | Run | You'll see |
|---|---|---|
| 5 | `uv run day2/05_trace.py` | Every step the team takes, with time and tokens |
| 6 | `uv run day2/06_limits.py` | The team stops when its budget is used up |
| 7 | `uv run day2/07_approval.py merge` (say no), then `comment` (say yes) | Nothing risky happens without you |
| 8 | `uv run day2/08_injection.py attack quiet`, then `defend quiet` | An issue tricks the agent, then it doesn't |
| 9 | `uv run day2/09_tests.py` | Your pass rate |
| 10 | `uv run day2/10_safe_team.py` | Everything together |

The code behind it is in `lab/guard.py`.
