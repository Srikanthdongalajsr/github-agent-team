"""Create your own practice repo on GitHub with real work in it for the team.

It copies the bill-splitter app from its own repo (APP_REPO) into your account,
then adds issues and pull requests. The agents work on that copy.

  uv run setup/seed_repo.py                 # creates <you>/bill-splitter-sandbox (private)
  uv run setup/seed_repo.py --name my-repo --public

What it creates (numbers are the same for everyone, because the repo is new):
  release v0.1.0
  #1 issue  split_equal loses paise (closed later by #6)
  #2 issue  crash when the people list is empty
  #3 issue  support splitting by percentage
  #4 PR     feat: split_by_percentage        OPEN  - no test, doesn't check the shares add up to 100
  #5 PR     refactor: tidy settle_up         OPEN  - breaks a test (payer and payee swapped)
  #6 PR     fix: shares add up to the bill   MERGED, closes #1
  #7 PR     docs: install and usage          MERGED
It writes GITHUB_REPO=<you>/<name> into .env.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from github import Auth, Github, GithubException

from lab.config import ROOT, github_token

APP_REPO = "https://github.com/Srikanthdongalajsr/bill-splitter"
AUTHOR = ["-c", "user.name=Lab Seeder", "-c", "user.email=seed@example.invalid"]


def merge(pr):
    """GitHub needs a moment to check a new PR can merge; try a few times."""
    for _ in range(10):
        try:
            return pr.merge(merge_method="squash")
        except GithubException:
            time.sleep(2)
    raise RuntimeError(f"Could not merge PR #{pr.number}")


def git(workdir: Path, *args: str):
    subprocess.run(["git", *AUTHOR, "-C", str(workdir), *args], check=True, capture_output=True, text=True)


def edit(path: Path, old: str, new: str):
    text = path.read_text(encoding="utf-8")
    assert old in text, f"{old!r} not found in {path.name}"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def branch(work: Path, name: str, message: str, change):
    git(work, "checkout", "-q", "main")
    git(work, "checkout", "-q", "-b", name)
    change(work)
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", message)
    git(work, "push", "-q", "origin", name)


# --- the changes each pull request makes -------------------------------------------------

def percentage_feature(w: Path):
    core = w / "splitter" / "core.py"
    core.write_text(core.read_text(encoding="utf-8") + '''

def split_by_percentage(total, percentages):
    """percentages: {"Asha": 50, "Ravi": 30, "Meena": 20}"""
    return {person: round(total * pct / 100, 2) for person, pct in percentages.items()}
''', encoding="utf-8")
    edit(w / "splitter" / "__init__.py", "from .core import split_equal, balances, settle_up",
         "from .core import split_equal, split_by_percentage, balances, settle_up")


def tidy_settle_up(w: Path):
    edit(w / "splitter" / "core.py", "payments.append((debtor, creditor, amount))",
         "payments.append((creditor, debtor, amount))  # tidy: creditor first")


def fix_paise(w: Path):
    edit(w / "splitter" / "core.py", '''    share = round(total / len(people), 2)
    return {person: share for person in people}''', '''    paise = round(total * 100)
    base, extra = divmod(paise, len(people))
    # the first `extra` people pay one more paisa, so the shares add up to the bill
    return {person: (base + (1 if i < extra else 0)) / 100 for i, person in enumerate(people)}''')
    tests = w / "tests" / "test_core.py"
    tests.write_text(tests.read_text(encoding="utf-8") + '''

def test_split_equal_adds_up_to_total():
    shares = split_equal(100, ["Asha", "Ravi", "Meena"])
    assert round(sum(shares.values()), 2) == 100
''', encoding="utf-8")


def docs(w: Path):
    readme = w / "README.md"
    readme.write_text(readme.read_text(encoding="utf-8") + '''

## Install
```bash
pip install -e .
```

## Use it
```bash
python -m splitter.cli 1200 Asha Ravi Meena
```
''', encoding="utf-8")


# --- main ------------------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="bill-splitter-sandbox")
    parser.add_argument("--public", action="store_true")
    args = parser.parse_args()

    work = Path(tempfile.mkdtemp(prefix="sandbox_"))
    try:  # get the app first, so nothing is created on GitHub if this fails
        git(work, "clone", "-q", APP_REPO, ".")
    except subprocess.CalledProcessError as e:
        sys.exit(f"Could not download {APP_REPO}: {e.stderr.strip()}")

    gh = Github(auth=Auth.Token(github_token()))
    me = gh.get_user()
    try:
        repo = me.create_repo(args.name, private=not args.public,
                              description="Sandbox for the MCP multi-agent workshop")
    except GithubException as e:
        sys.exit(f"Could not create {me.login}/{args.name}: {e.data.get('message', e)}. "
                 "Delete it or pick another --name.")
    print(f"Created {repo.full_name}")

    try:
        git(work, "remote", "set-url", "origin", f"https://x-access-token:{github_token()}@github.com/{repo.full_name}.git")
        git(work, "push", "-q", "-u", "origin", "main")
        repo.create_git_release("v0.1.0", "v0.1.0", "First release: equal split, balances, settle up, CLI.",
                                target_commitish="main")

        repo.create_issue("split_equal loses paise: 100 split 3 ways adds up to 99.99",
                          "split_equal(100, ['Asha','Ravi','Meena']) gives 33.33 each, total 99.99. "
                          "The shares should add up to the bill.", labels=[])
        repo.create_issue("Crash when the people list is empty",
                          "split_equal(100, []) raises ZeroDivisionError. It should raise a clear ValueError.")
        repo.create_issue("Support splitting by percentage",
                          "Friends don't always pay equally. Let us split 50/30/20.")

        branch(work, "feature/split-by-percentage", "feat: split_by_percentage", percentage_feature)
        repo.create_pull("main", "feature/split-by-percentage", title="feat: split_by_percentage for unequal shares",
                         body="Lets people pay different shares, e.g. 50/30/20. For #3.")
        branch(work, "refactor/tidy-settle-up", "refactor: tidy settle_up", tidy_settle_up)
        repo.create_pull("main", "refactor/tidy-settle-up", title="refactor: tidy settle_up",
                         body="Small tidy-up, no behaviour change.")

        branch(work, "fix/paise", "fix: shares add up to the bill", fix_paise)
        merge(repo.create_pull("main", "fix/paise", title="fix: shares add up to the bill (no lost paise)",
                         body="Fixes #1"))
        branch(work, "docs/readme", "docs: install and usage", docs)
        merge(repo.create_pull("main", "docs/readme", title="docs: install and usage in README",
                         body="New users can now install and run the CLI."))
    finally:
        shutil.rmtree(work, ignore_errors=True)

    env = ROOT / ".env"
    lines = [l for l in env.read_text(encoding="utf-8").splitlines() if not l.startswith("GITHUB_REPO=")] \
        if env.exists() else []
    env.write_text("\n".join(lines + [f"GITHUB_REPO={repo.full_name}"]) + "\n", encoding="utf-8")
    print(f"Done. {repo.html_url}\nGITHUB_REPO={repo.full_name} saved to .env")


if __name__ == "__main__":
    main()
