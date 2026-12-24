"""Three extra tools for our team. They check the work our agent did.

Start it from the server folder:   uv run mcp dev team_tools.py     (opens MCP Inspector)
"""
import subprocess
import sys
import tempfile

from github import Auth, Github
from mcp.server import MCPServer

from github_login import github_token

mcp = MCPServer("team-tools", log_level="WARNING")
github = Github(auth=Auth.Token(github_token()))


# ---------- Tool 1: did this pull request add a test?

@mcp.tool()
def pr_risk_report(owner: str, repo: str, pull_number: int) -> dict:
    """Say how risky a pull request is. Use this first when reviewing."""
    try:
        pr = github.get_repo(f"{owner}/{repo}").get_pull(pull_number)
    except Exception:
        return {"error": f"PR #{pull_number} not found. Use list_pull_requests to see the open ones."}

    files = [file.filename for file in pr.get_files()]
    code_changed = any(name.endswith(".py") and "test" not in name for name in files)
    test_added = any("test" in name for name in files)

    if code_changed and not test_added:
        return {"risk": "medium", "reason": "code changed but no test was added", "files": files}
    return {"risk": "low", "reason": "nothing risky found", "files": files}


# ---------- Tool 2: what was merged since the last release?

@mcp.tool()
def changes_since_release(owner: str, repo: str) -> dict:
    """List the pull requests merged since the last release. Use this to write release notes."""
    project = github.get_repo(f"{owner}/{repo}")
    last = next(iter(project.get_releases()), None)  # a new repo has no release yet

    merged = [f"#{pr.number} {pr.title}" for pr in project.get_pulls(state="closed")
              if pr.merged_at and (last is None or pr.merged_at > last.created_at)]
    return {"last_release": last.tag_name if last else "none yet", "merged_pull_requests": merged}


# ---------- Tool 3: do the tests pass?

def run(command: list[str], folder: str):
    """Run a command in a folder, and give up after 60 seconds."""
    return subprocess.run(command, cwd=folder, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)


@mcp.tool()
def run_pr_tests(owner: str, repo: str, pull_number: int) -> dict:
    """Download a pull request and run its tests. Use this before approving it."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        run(["gh", "repo", "clone", f"{owner}/{repo}", "."], folder)
        checkout = run(["gh", "pr", "checkout", str(pull_number)], folder)
        if checkout.returncode != 0:
            return {"error": f"Could not download PR #{pull_number}."}

        tests = run([sys.executable, "-m", "pytest", "-q"], folder)
        return {"passed": tests.returncode == 0, "output": tests.stdout[-500:]}


if __name__ == "__main__":
    mcp.run()
