"""Settings shared by the agents, the scripts and our MCP server."""
import os
import shutil
import subprocess
from functools import cache
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

GITHUB_MCP_URL = "https://api.githubcopilot.com/mcp/"

# The pull request your agent wrote in Lab 1. If yours has another number, add PR_NUMBER=... to .env
PR = int(os.getenv("PR_NUMBER") or 3)


@cache
def github_token() -> str:
    """Use the GitHub CLI login (`gh auth login`). Fall back to GITHUB_TOKEN in .env."""
    if shutil.which("gh"):
        result = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    token = os.getenv("GITHUB_TOKEN", "").strip()
    if token:
        return token
    raise RuntimeError("No GitHub login found. Run `gh auth login`, or put GITHUB_TOKEN in .env.")


def github_repo() -> tuple[str, str]:
    """Your copy of bill-splitter from .env, as (owner, repo)."""
    full_name = os.getenv("GITHUB_REPO", "").strip()
    if "/" not in full_name:
        raise RuntimeError("Set GITHUB_REPO=<owner>/<repo> in .env (your copy of bill-splitter).")
    owner, repo = full_name.split("/", 1)
    return owner, repo


def llm(model: str | None = None):
    from langchain_groq import ChatGroq

    return ChatGroq(model=model or os.getenv("LLM_MODEL") or "openai/gpt-oss-120b", temperature=0,
                    max_retries=6)  # on "rate limit", wait and try again
