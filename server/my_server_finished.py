"""The finished version of the server you write in class. Create your own file, my_server.py, and build it step by step.

Test it from the server folder:   uv run mcp dev my_server.py
"""
from itertools import islice

from github import Auth, Github
from mcp.server import MCPServer

from team_tools import github_token, run_pr_tests

mcp = MCPServer("my-server", log_level="WARNING")
github = Github(auth=Auth.Token(github_token()))


# ------------------------------------------------ PART 1: three basic tools

@mcp.tool()
def list_my_repos() -> list[str]:
    """Show my 5 most recently updated public GitHub repos, with their descriptions."""
    repos = github.get_user().get_repos(visibility="public", affiliation="owner", sort="updated")
    return [f"{repo.full_name}: {repo.description or 'no description'}" for repo in islice(repos, 5)]


@mcp.tool()
def list_open_issues(owner: str, repo: str) -> list[str]:
    """List the open issues in a repo, with their numbers."""
    issues = github.get_repo(f"{owner}/{repo}").get_issues(state="open")
    return [f"#{i.number} {i.title}" for i in issues if not i.pull_request]


@mcp.tool()
def create_issue(owner: str, repo: str, title: str, body: str) -> str:
    """Create a new issue in a repo. Returns the link to it."""
    issue = github.get_repo(f"{owner}/{repo}").create_issue(title, body)
    return issue.html_url


# ------------------------------------------------ PART 2: what GitHub's server doesn't have

@mcp.tool()
def pr_risk_report(owner: str, repo: str, pull_number: int) -> dict:
    """Say how risky a pull request is. Use this first when reviewing."""
    files = [f.filename for f in github.get_repo(f"{owner}/{repo}").get_pull(pull_number).get_files()]
    tests = [f for f in files if "test" in f]
    code = [f for f in files if f.endswith(".py") and f not in tests]
    risky = bool(code) and not tests
    return {"risk": "medium" if risky else "low", "code_files": code, "test_files": tests,
            "reason": "code changed but no test was added" if risky else "nothing risky found"}


@mcp.tool()
def changes_since_release(owner: str, repo: str) -> dict:
    """List the pull requests merged since the last release. Use this to write release notes."""
    gh_repo = github.get_repo(f"{owner}/{repo}")
    last = next(iter(gh_repo.get_releases()), None)  # a new repo has none
    merged = [f"#{pr.number} {pr.title}" for pr in gh_repo.get_pulls(state="closed")
              if pr.merged and (last is None or pr.merged_at > last.created_at)]
    return {"last_release": last.tag_name if last else None, "merged_pull_requests": merged}


mcp.tool()(run_pr_tests)  # already written in team_tools.py: add it with one line


if __name__ == "__main__":
    mcp.run()
