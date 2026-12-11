from datetime import date
from pathlib import Path

import pytest

from stucklib.config import load_config

FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE = FIXTURES / "sample-export.csv"
SAMPLE_AS_OF = date(2026, 11, 30)

HEADER = "Candidate Name,Email,Job Title,Hiring Manager,Status,Status Date,Assessment Score"


@pytest.fixture
def config():
    return load_config()


@pytest.fixture
def write_csv(tmp_path):
    """Write CSV text (or bytes) to a temp file and return its path."""

    def _write(content, name="export.csv"):
        path = tmp_path / name
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
        return path

    return _write


def csv_text(*rows, header=HEADER):
    return "\n".join([header, *rows]) + "\n"
