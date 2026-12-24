"""Step 1, finished: your first MCP server, with three tools.

In class, create your own file called my_server.py and write it there.

Test it from the server folder:   uv run mcp dev my_server.py
"""
from itertools import islice

from github import Auth, Github
from mcp.server import MCPServer

from github_login import github_token

mcp = MCPServer("my-server", log_level="WARNING")
github = Github(auth=Auth.Token(github_token()))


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


if __name__ == "__main__":
    mcp.run()
