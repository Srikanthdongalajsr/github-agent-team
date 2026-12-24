"""team-tools: our own MCP server.

GitHub's official MCP server already reads issues, pull requests, files and releases.
We do NOT rebuild those. This server only adds the gaps:

  run_pr_tests          it can start CI workflows, but our repo has none -> check out the PR and run pytest
  pr_risk_report        it doesn't know our rules    -> size, files, and "did tests change?"
  changes_since_release one call instead of six      -> merged PRs since the last tag + next version
  (no issue tools: GitHub's search_issues already matches by meaning, so we don't rebuild it)
  team://review-checklist (resource) and review_pr (prompt) -> our team's rules

Arguments use `owner` + `repo`, the same names GitHub's server uses, so the agent never mixes them up.

It uses MCP SDK version 2 (`MCPServer`) and has its own small project: server/pyproject.toml.
Run it on its own, from the server folder:   uv run mcp dev team_tools.py     (opens MCP Inspector)
In class you write a shorter version yourself, my_server.py. See my_server_finished.py.
"""
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from functools import cache
from pathlib import Path

from dotenv import load_dotenv
from github import Auth, Github, UnknownObjectException
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

mcp = MCPServer("team-tools", log_level="WARNING")


@cache
def github_token() -> str:
    """Use the GitHub CLI login (`gh auth login`). Fall back to GITHUB_TOKEN in .env."""
    if shutil.which("gh"):
        # stdin=DEVNULL: this server talks MCP over stdin, so child processes must not touch it
        done = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if done.returncode == 0 and done.stdout.strip():
            return done.stdout.strip()
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        return token
    raise RuntimeError("No GitHub login found. Run `gh auth login`, or put GITHUB_TOKEN in .env.")


def _repo(owner: str, repo: str):
    # The model never sees a normal crash, only "Error executing tool". It does read a ToolError.
    try:
        return Github(auth=Auth.Token(github_token())).get_repo(f"{owner}/{repo}")
    except UnknownObjectException:
        raise ToolError(f"Repo {owner}/{repo} not found. Check the owner and repo names.")


# ---------------------------------------------------------------- tool 1: run the tests

@mcp.tool()
def run_pr_tests(owner: str, repo: str, pull_number: int) -> dict:
    """Check out a pull request and run its test suite with pytest.

    Use this before approving a pull request, to know whether its code really works.
    Returns passed (true/false), the counts, and the last lines of the pytest output.
    """
    workdir = tempfile.mkdtemp(prefix=f"pr{pull_number}_")
    try:
        url = f"https://x-access-token:{github_token()}@github.com/{owner}/{repo}.git"
        steps = [
            ["git", "clone", "--quiet", "--depth", "1", url, workdir],
            ["git", "-C", workdir, "fetch", "--quiet", "--depth", "1", "origin", f"pull/{pull_number}/head:pr"],
            ["git", "-C", workdir, "checkout", "--quiet", "pr"],
        ]
        for step in steps:
            done = subprocess.run(step, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
            if done.returncode != 0:
                return {"error": f"could not check out PR #{pull_number}: {done.stderr.replace(github_token(), '***')[-300:]}"}

        # NOTE (Day 2): this runs code from the PR on your machine. Real teams run it in a sandbox or CI.
        test = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"],
            cwd=workdir, capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL,
            env={**os.environ, "PYTHONPATH": workdir},
        )
        output = test.stdout + test.stderr
        counts = {k: int(n) for n, k in re.findall(r"(\d+) (passed|failed|error)", output)}
        return {
            "pull_number": pull_number,
            "passed": test.returncode == 0,
            "counts": counts,
            "output_tail": "\n".join(output.strip().splitlines()[-15:]),
        }
    except subprocess.TimeoutExpired:
        return {"error": "timed out: GitHub was too slow (60 seconds a step) or the tests were (120 seconds)"}
    finally:
        shutil.rmtree(workdir, onexc=lambda f, p, e: (os.chmod(p, stat.S_IWRITE), f(p)))


# ---------------------------------------------------------------- tool 2: risk at a glance

TEST_FILE = re.compile(r"(^|/)(tests?/|test_[^/]+\.py$|[^/]+_test\.py$)")


@mcp.tool()
def pr_risk_report(owner: str, repo: str, pull_number: int) -> dict:
    """Summarise how risky a pull request is: size, files touched, and whether tests were changed.

    Use this first when reviewing, to decide how carefully to read the diff.
    """
    gh_repo = _repo(owner, repo)
    try:
        pr = gh_repo.get_pull(pull_number)
    except UnknownObjectException:
        raise ToolError(f"PR #{pull_number} not found in {owner}/{repo}. Use list_pull_requests to see the open ones.")
    files = list(pr.get_files())
    code = [f.filename for f in files if f.filename.endswith(".py") and not TEST_FILE.search(f.filename)]
    tests = [f.filename for f in files if TEST_FILE.search(f.filename)]
    lines = pr.additions + pr.deletions

    reasons = []
    if code and not tests:
        reasons.append("code changed but no test was added or updated")
    if lines > 300:
        reasons.append(f"large change ({lines} lines)")
    if any(f.filename in ("pyproject.toml", "requirements.txt", "setup.py") for f in files):
        reasons.append("dependencies or packaging changed")
    level = "high" if len(reasons) >= 2 else "medium" if reasons else "low"

    return {
        "pull_number": pull_number,
        "title": pr.title,
        "risk": level,
        "reasons": reasons or ["nothing risky found"],
        "lines_changed": lines,
        "code_files": code,
        "test_files": tests,
    }


# ---------------------------------------------------------------- tool 3: what's in the next release

KINDS = {"feat": "Features", "fix": "Fixes", "docs": "Docs", "refactor": "Other", "chore": "Other", "test": "Other"}


@mcp.tool()
def changes_since_release(owner: str, repo: str) -> dict:
    """List the pull requests merged since the latest release, grouped by type, and suggest the next version.

    Use this to write release notes or to decide whether a release is due.
    """
    gh_repo = _repo(owner, repo)
    last = next(iter(gh_repo.get_tags()), None)  # a new repo has none
    last_tag = last.name if last else None
    if last_tag:
        commits = gh_repo.compare(last_tag, gh_repo.default_branch).commits
    else:
        commits = gh_repo.get_commits()

    groups: dict[str, list[str]] = {}
    seen = set()
    breaking = False
    for commit in commits:
        for pr in commit.get_pulls():
            if pr.number in seen or not pr.merged:
                continue
            seen.add(pr.number)
            prefix = re.match(r"(\w+)(!)?(\(.+\))?:", pr.title)
            kind = KINDS.get(prefix.group(1), "Other") if prefix else "Other"
            breaking |= bool(prefix and prefix.group(2)) or "BREAKING" in (pr.body or "")
            groups.setdefault(kind, []).append(f"#{pr.number} {pr.title} (@{pr.user.login})")

    major, minor, patch = map(int, re.findall(r"\d+", last_tag or "0.1.0")[:3])
    if breaking:
        next_version = f"v{major + 1}.0.0"
    elif "Features" in groups:
        next_version = f"v{major}.{minor + 1}.0"
    elif groups:
        next_version = f"v{major}.{minor}.{patch + 1}"
    else:
        next_version = None

    return {"last_release": last_tag, "suggested_next_version": next_version, "merged_pull_requests": groups}


# ---------------------------------------------------------------- team knowledge: resource + prompt

REVIEW_CHECKLIST = """# Our review checklist
1. Run the tests on the PR (run_pr_tests). A failing PR is never approved.
2. New behaviour needs a new test.
3. Inputs are validated: empty lists, zero, negative numbers, totals that must add up.
4. Money is rounded to 2 decimals and the shares add up to the bill.
5. Public functions have a docstring.
6. Say clearly: APPROVE, or REQUEST CHANGES with the exact lines to fix.
"""


@mcp.resource("team://review-checklist")
def review_checklist() -> str:
    """The checklist our team uses for every code review."""
    return REVIEW_CHECKLIST


@mcp.prompt()
def review_pr(owner: str, repo: str, pull_number: int) -> str:
    """A ready-made instruction for reviewing one pull request the way our team does."""
    return (
        f"Review pull request #{pull_number} in {owner}/{repo}.\n"
        "Start with pr_risk_report, read the diff with pull_request_read (method get_diff), "
        "then run_pr_tests.\n\n" + REVIEW_CHECKLIST
    )


if __name__ == "__main__":
    mcp.run()  # stdio
