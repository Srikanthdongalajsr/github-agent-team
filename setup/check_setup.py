"""Run this before the workshop. Every line should say OK.

  uv run setup/check_setup.py
"""
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

results = []


def check(name, fn):
    try:
        detail = fn() or ""
        results.append(True)
        print(f"  OK    {name} {detail}")
    except Exception as e:  # show the reason, keep going
        results.append(False)
        print(f"  FIX   {name}: {e}")


def python_version():
    assert sys.version_info >= (3, 12), f"need Python 3.12+, found {sys.version.split()[0]}"
    return sys.version.split()[0]


def tool(cmd):
    def run():
        assert shutil.which(cmd[0]), f"{cmd[0]} not found on PATH"
        return subprocess.run(cmd, capture_output=True, text=True).stdout.strip().splitlines()[0]
    return run


def github_login():
    from github import Auth, Github
    from agents.config import github_token
    return f"(logged in as {Github(auth=Auth.Token(github_token())).get_user().login})"


def github_mcp():
    import asyncio
    from langchain_mcp_adapters.client import MultiServerMCPClient
    from agents.connections import github_connection
    tools = asyncio.run(MultiServerMCPClient({"github": github_connection(toolsets="issues")}).get_tools())
    return f"({len(tools)} issue tools)"


def our_server():
    import asyncio
    from langchain_mcp_adapters.client import MultiServerMCPClient
    from agents.connections import team_connection
    tools = asyncio.run(MultiServerMCPClient({"team": team_connection()}).get_tools())
    return f"({len(tools)} tools)"


def groq():
    from agents.config import llm
    return f"(model says: {llm().invoke('Reply with the single word: ready').content.strip()[:20]})"


def sandbox():
    from github import Auth, Github
    from agents.config import github_repo, github_token
    name = "/".join(github_repo())
    try:
        repo = Github(auth=Auth.Token(github_token())).get_repo(name)
    except Exception:
        raise RuntimeError(f"can't open {name}. Create it first, then fix GITHUB_REPO in .env")
    assert repo.has_issues, "turn on Issues in the repo settings"
    return f"({name})"


print("Checking your setup...")
check("Python", python_version)
check("git", tool(["git", "--version"]))
check("Node.js (for MCP Inspector)", tool(["node", "--version"]))
check("GitHub CLI", tool(["gh", "--version"]))
check("GitHub login", github_login)
check("GitHub MCP server", github_mcp)
check("Our MCP server", our_server)
check("Groq key", groq)
check("Your bill-splitter repo", sandbox)
print("\nAll good. See you in the workshop!" if all(results) else "\nFix the lines marked FIX, then run this again.")
