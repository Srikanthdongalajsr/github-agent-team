"""LAB 2 starter. Finish two tools: pr_risk_report (TODO 1 to 3) and changes_since_release (TODO 4 and 5).
Everything else is ready.

Test it, from the server folder:   uv run mcp dev team_tools_starter.py
Stuck?                             The finished version is team_tools.py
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
from github import Auth, Github
from mcp.server import MCPServer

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
    return Github(auth=Auth.Token(github_token())).get_repo(f"{owner}/{repo}")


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
    pr = _repo(owner, repo).get_pull(pull_number)
    files = [f.filename for f in pr.get_files()]

    # TODO 1: split `files` into code files (.py, not tests) and test files.
    #         Hint: TEST_FILE.search(name) is true for a test file.
    code = []
    tests = []

    # TODO 2: if code changed but no test did, add a reason that says so.
    reasons = []

    # TODO 3: choose a level: "low" if there are no reasons, otherwise "medium".
    level = "TODO"

    return {"pull_number": pull_number, "title": pr.title, "risk": level,
            "reasons": reasons, "code_files": code, "test_files": tests}


# ---------------------------------------------------------------- tool 3: what's in the next release

KINDS = {"feat": "Features", "fix": "Fixes", "docs": "Docs", "refactor": "Other", "chore": "Other", "test": "Other"}


@mcp.tool()
def changes_since_release(owner: str, repo: str) -> dict:
    """TODO 4: say what this tool returns, and when to use it. The model reads this to choose a tool."""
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
    # TODO 5: choose the next version.
    #         breaking -> v(major+1).0.0,  "Features" in groups -> v(major).(minor+1).0,  otherwise -> patch+1
    next_version = "TODO"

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
