"""The outside-machine CI check must run what the README tells people to run, and expect what it promises."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = (ROOT / ".github" / "workflows" / "clean-download.yml").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")


def _env(name):
    match = re.search(rf"^\s+{name}: \"?(.+?)\"?$", WORKFLOW, re.M)
    assert match, f"{name} not set in clean-download.yml"
    return match.group(1)


def test_ci_runs_readme_step_3_as_written():
    assert f"   {_env('STEP3')}\n" in README


def test_ci_expects_the_counts_line_the_readme_promises():
    assert f"`{_env('EXPECTED')}`" in README


def test_ci_downloads_without_a_token_or_checkout():
    job = WORKFLOW.split("outside-machine:")[1].split("\n  tests:")[0]
    assert "actions/checkout" not in job
    assert "token" not in job.replace("(no token)", "").lower()
    assert "curl -fsSL" in job
