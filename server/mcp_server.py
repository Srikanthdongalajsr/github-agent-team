"""Our first MCP server, with a simple add tool and three GitHub tools.

Start it from the server folder:   uv run mcp dev mcp_server.py     (opens MCP Inspector)
"""
from itertools import islice

from github import Auth, Github
from mcp.server import MCPServer

from github_login import github_token

mcp = MCPServer("github-basics", log_level="WARNING")
github = Github(auth=Auth.Token(github_token()))


@mcp.tool()
def add(a: int, b: int) -> str:
    """Add two numbers."""
    return f"The sum of {a} and {b} is {a + b}."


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
    # stdio is the default: the client starts this file and talks to it on the same laptop
    mcp.run(transport="stdio")

    # To run it as a web server instead, use this line. 
    # Clients connect to http://127.0.0.1:8000/mcp
    # mcp.run(transport="streamable-http", host="127.0.0.1", port=8000)
