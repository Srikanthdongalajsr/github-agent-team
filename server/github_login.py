"""Finds your GitHub login, so our tools can use it."""
import os
import shutil
import subprocess
from functools import cache
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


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
