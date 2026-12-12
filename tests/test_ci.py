"""The outside-machine check (scripts/outside-machine-check.sh) must run what the README tells people to run,
and expect what it promises. The GitHub workflow is the same check, run only by hand."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = (ROOT / "scripts" / "outside-machine-check.sh").read_text(encoding="utf-8")
WORKFLOW = (ROOT / ".github" / "workflows" / "clean-download.yml").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
REPO_URL = "https://github.com/jtfrancisco0121/discovered-stuck-candidates"


def _script_value(name):
    match = re.search(rf'^{name}="(?:\$\{{{name}:-)?(.+?)\}}?"$', SCRIPT, re.M)
    assert match, f"{name} not set in outside-machine-check.sh"
    return match.group(1)


def test_script_runs_readme_step_3_as_written():
    assert f"   {_script_value('STEP3')}\n" in README


def test_script_expects_the_counts_line_the_readme_promises():
    assert f"`{_script_value('EXPECTED')}`" in README


def test_script_downloads_anonymously_without_git():
    code = "\n".join(line for line in SCRIPT.splitlines() if not line.lstrip().startswith("#"))
    assert "curl -fsSL" in code
    assert "token" not in code.lower() and "authorization" not in code.lower()
    assert not re.search(r"\bgit\b", code.replace("github.com", ""))


def test_workflow_runs_only_by_hand():
    triggers = WORKFLOW.split("\non:", 1)[1].split("\npermissions:", 1)[0]
    assert "workflow_dispatch" in triggers
    assert "push" not in triggers and "pull_request" not in triggers


def test_readme_says_where_to_get_it_and_how_to_check_it():
    top = README.split("## Run it")[0]
    assert "Get it" in top
    assert f"- Repository: {REPO_URL}\n" in top
    assert f"{REPO_URL}/releases/latest\n" in top
    assert "scripts/outside-machine-check.sh" in top
    assert "badge.svg" not in README


def test_readme_urls_are_not_followed_by_punctuation():
    # A URL followed by "." is often copied with it, and that URL returns 404: the likely cause of Fletcher's
    # "not found".
    for match in re.finditer(r"https://[^\s)>\]`]+", README):
        assert match.group(0)[-1] not in ".,;:", match.group(0)
