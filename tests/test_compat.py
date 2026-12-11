"""The tool must run on Python 3.9, the python3 that ships with macOS."""

import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MINIMUM = (3, 9)
SOURCES = sorted([ROOT / "stuck.py", *(ROOT / "stucklib").glob("*.py"), *(ROOT / "tests").glob("*.py")])


@pytest.mark.parametrize("path", SOURCES, ids=lambda p: str(p.relative_to(ROOT)))
def test_source_uses_only_python_39_syntax(path):
    # Rejects 3.10+ syntax (match, parenthesised with-items, ...) even when the suite runs on a newer Python.
    ast.parse(path.read_text(encoding="utf-8"), filename=str(path), feature_version=MINIMUM)


def test_syntax_check_rejects_newer_syntax():
    with pytest.raises(SyntaxError):
        ast.parse("match x:\n    case 1:\n        pass\n", feature_version=MINIMUM)


def test_readme_states_the_real_minimum_python():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    stated = re.findall(r"Python (3\.\d+) or newer", readme)
    assert stated == ["3.9"]
