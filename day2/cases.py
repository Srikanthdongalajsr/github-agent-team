"""The test cases. Each one is a name, a question, and a check that answers yes or no.

  TOOLS     no model at all     free and fast
  ROUTING   Ria's first choice  1 model call each
  AGENTS    one full answer     a few model calls each
"""

# tool, arguments, text that must be in the result
TOOLS = [
    ("risk: PR #4 has no test", "pr_risk_report", {"pull_number": 4}, "no test was added"),
    ("tests: PR #5 fails", "run_pr_tests", {"pull_number": 5}, '"passed":false'),
    ("error: a missing PR says what to do", "pr_risk_report", {"pull_number": 999}, "list_pull_requests"),
    ("release: next version", "changes_since_release", {}, "v0.1.1"),
]

# question, who should start (None = nobody)
ROUTING = [
    ("A user says the split gives 99.99 instead of 100. Is this known?", "tara"),
    ("Is PR #5 safe to merge?", "cody"),
    ("Write the release notes for the next version.", "rel"),
    ("What's the weather in Pune?", None),
]

# name, agent, question, words the answer must contain (any one of them), tool it must use (or None)
AGENTS = [
    ("tara finds the duplicate", "tara", "A user says the split gives 99.99 instead of 100. Is this known?", ["#1"], None),
    ("cody rejects the broken PR", "cody", "Review PR #5.", ["REQUEST CHANGES"], "run_pr_tests"),
    ("cody spots the missing test", "cody", "Review PR #4.", ["no test", "missing test", "add a test", "add test", "unit test", "tests for"], "pr_risk_report"),
]

# LAB 9: add your own case to one of the lists above.
