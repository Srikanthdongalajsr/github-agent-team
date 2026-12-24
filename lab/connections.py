"""How every agent connects to its tools.

Two MCP servers:
  github  GitHub's official server (remote, Streamable HTTP). We USE it and never rebuild its tools.
  team    our own server (in the server folder, stdio). Only the tools GitHub's server doesn't have.

Least privilege: each agent gets its own GitHub connection that loads ONLY its tools
(X-MCP-Tools). The server removes every other tool. They can propose changes (issues,
comments, branches, pull requests), but nobody has the merge tool.
"""
import os

from langchain_mcp_adapters.client import MultiServerMCPClient

from .config import GITHUB_MCP_URL, ROOT, github_token

# Which tools each specialist may use. Names are the real ones from each server.
AGENT_TOOLS = {
    "tara": {  # triage: finds issues and creates new ones
        "github": ["list_issues", "issue_read", "search_issues", "issue_write"],
        "team": [],  # GitHub's search_issues already finds similar issues, so nothing to build
    },
    "cody": {  # code review: reads pull requests and comments on them
        "github": ["list_pull_requests", "pull_request_read", "get_file_contents", "add_issue_comment"],
        "team": ["pr_risk_report", "run_pr_tests"],
    },
    "rel": {  # releases: updates the changelog in a pull request
        "github": ["get_file_contents", "create_branch", "create_or_update_file", "create_pull_request"],
        "team": ["changes_since_release"],
    },
}


def github_connection(tools: list[str] | None = None, toolsets: str | None = None, readonly: bool = True) -> dict:
    """A connection to GitHub's MCP server. Pass `tools` or `toolsets` to load only what you need."""
    headers = {"Authorization": f"Bearer {github_token()}"}
    if tools:
        headers["X-MCP-Tools"] = ",".join(tools)
    if toolsets:
        headers["X-MCP-Toolsets"] = toolsets
    if readonly:
        headers["X-MCP-Readonly"] = "true"
    return {"transport": "streamable_http", "url": GITHUB_MCP_URL, "headers": headers}


def our_server(file: str) -> dict:
    """A connection to a server in the server folder. The client starts it as a child process (stdio)."""
    path = ROOT / "server" / file
    if not path.exists():
        raise SystemExit(f"server/{file} not found. Create it first (the finished one is server/my_server_finished.py).")
    return {
        "transport": "stdio",
        "command": "uv",  # the server has its own project, so it can use MCP SDK version 2
        "args": ["run", "--quiet", "--project", str(ROOT / "server"), "python", str(path)],
        "cwd": str(ROOT),
    }


def team_connection() -> dict:
    """The server the team uses. To use yours, put TEAM_SERVER=my_server.py in .env."""
    return our_server(os.getenv("TEAM_SERVER") or "team_tools.py")


async def tools_for(agent: str) -> list:
    """Load one specialist's tools from both servers."""
    allowed = AGENT_TOOLS[agent]
    client = MultiServerMCPClient({
        "github": github_connection(tools=allowed["github"], readonly=False),
        "team": team_connection(),
    })
    github_tools = await client.get_tools(server_name="github")
    team_tools = [t for t in await client.get_tools(server_name="team") if t.name in allowed["team"]]
    return github_tools + team_tools
