"""End to end: run the tool the way the office manager would, and check nothing is lost."""

import csv
import email
import random
import re
import subprocess
import sys
import time
from email import policy
from pathlib import Path

import pytest

from conftest import FIXTURES, HEADER, SAMPLE, csv_text
from stuck import main

REPO = Path(__file__).resolve().parent.parent
MESSY = FIXTURES / "messy-export.csv"
COUNTS = re.compile(r"(\d+) rows = (\d+) stuck \+ (\d+) not stuck \+ (\d+) closed \+ (\d+) flagged")


def run_cli(*args):
    return subprocess.run([sys.executable, str(REPO / "stuck.py"), *map(str, args)],
                          capture_output=True, text=True, cwd=REPO, timeout=120)


def counts_from(stdout):
    match = COUNTS.search(stdout)
    assert match, stdout
    rows, *parts = map(int, match.groups())
    return rows, parts


def count_data_rows(path):
    """Independent count: non-empty records after the header, read with the csv module directly."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        records = list(csv.reader(f))
    return sum(1 for r in records[1:] if r)


# --- the sample, as a subprocess ---------------------------------------------------------

def test_sample_end_to_end(tmp_path):
    out = tmp_path / "out"
    proc = run_cli(SAMPLE, "--as-of", "2026-11-30", "--out", out)
    assert proc.returncode == 0, proc.stderr
    assert "47 rows = 24 stuck + 16 not stuck + 4 closed + 3 flagged (adds up)" in proc.stdout
    assert sorted(p.name for p in out.iterdir()) == [
        "issues.csv", "report.html", "stuck-dana-wu.eml", "stuck-mike-torres.eml", "stuck-no-hiring-manager.eml"]

    mike = email.message_from_bytes((out / "stuck-mike-torres.eml").read_bytes(), policy=policy.default)
    body = mike.get_content()
    assert "Kai Brown" in body and "Carla Nguyen" in body
    assert "Tara Reyes" not in body  # latest status is New candidate, 0 days: not stuck
    assert "Pia Kim" not in body     # 2 days: not stuck

    dana = (out / "stuck-dana-wu.eml").read_text()
    assert "Kai Lopez" in dana and "Carla Patel" not in dana


def test_sample_counts_add_up_to_independent_row_count(tmp_path):
    proc = run_cli(SAMPLE, "--as-of", "2026-11-30", "--out", tmp_path / "out")
    rows, parts = counts_from(proc.stdout)
    assert rows == count_data_rows(SAMPLE) == sum(parts) == 47


def test_as_of_changes_the_result(tmp_path):
    early = counts_from(run_cli(SAMPLE, "--as-of", "2026-11-30", "--out", tmp_path / "a").stdout)[1]
    later = counts_from(run_cli(SAMPLE, "--as-of", "2026-12-31", "--out", tmp_path / "b").stdout)[1]
    assert later[0] > early[0]  # more stuck a month later
    assert later[0] == 47 - 4 - 3  # every open entry is stuck by then


def test_default_as_of_is_today(tmp_path):
    proc = run_cli(SAMPLE, "--out", tmp_path / "out")
    assert proc.returncode == 0
    assert time.strftime("%Y-%m-%d") in proc.stdout


# --- the messy file ---------------------------------------------------------------------------------

def test_messy_file_is_handled_and_accounted_for(tmp_path):
    out = tmp_path / "out"
    proc = run_cli(MESSY, "--as-of", "2026-11-30", "--out", out)
    assert proc.returncode == 0, proc.stderr
    rows, parts = counts_from(proc.stdout)
    assert rows == count_data_rows(MESSY) == 17
    assert parts == [8, 3, 1, 5]  # stuck, not stuck, closed, flagged
    assert "Source" in proc.stdout  # unknown column reported

    with open(out / "issues.csv", newline="", encoding="utf-8") as f:
        issues = list(csv.DictReader(f))
    left_out = sorted(int(r["Line"]) for r in issues if r["Left Off Lists"] == "yes")
    assert left_out == [10, 11, 12, 16, 19]
    warnings = {int(r["Line"]): r["Reason"] for r in issues if r["Left Off Lists"] == "no" and r["Line"] != "1"}
    assert "unknown status 'Hired'" in warnings[5]
    assert "2026-02-30" in warnings[6]
    assert "after today" in warnings[7]
    reasons = {int(r["Line"]): r["Reason"] for r in issues if r["Left Off Lists"] == "yes"}
    assert "blank row" in reasons[10]
    assert "exact duplicate of line 9" in reasons[11]
    assert "line 13" in reasons[12] and "latest status date kept" in reasons[12]
    assert "more values" in reasons[16]
    assert "no candidate name" in reasons[19]

    gus = (out / "stuck-gus-hale.eml").read_text()
    assert "Ava Stone" in gus and "Max Ng" in gus and "Ida Vale" in gus and "Di Moss" in gus
    iva = (out / "stuck-iva-cole.eml").read_text()
    assert "Ed Fry" in iva and "Flo Wynn" in iva and "check the date" in iva
    assert "Kay, Lu" not in gus and "Ben Ortiz" not in gus  # 7 and 5 days: not stuck
    assert "Gil Roy" in (out / "stuck-no-hiring-manager.eml").read_text()
    assert "Hal Dunn" in (out / "stuck-iva-cole.eml").read_text()


def test_windows_encoded_file_with_bom_free_header(tmp_path):
    path = tmp_path / "win.csv"
    path.write_bytes(csv_text("Zoë Doe,zoe@example.com,Plumber,Mike,Offer Sent,2026-11-01,").encode("cp1252"))
    proc = run_cli(path, "--as-of", "2026-11-30", "--out", tmp_path / "out")
    assert proc.returncode == 0
    assert "Zoë Doe" in (tmp_path / "out" / "report.html").read_text(encoding="utf-8")
    assert "encoding" in proc.stdout


# --- errors the user can act on -------------------------------------------------------------

def test_missing_required_column_is_a_message_not_a_traceback(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("Candidate Name,Email,Job Title,Status,Status Date\nAnn,a@example.com,Plumber,New,2026-11-01\n")
    proc = run_cli(path, "--out", tmp_path / "out")
    assert proc.returncode == 2
    assert "Hiring Manager" in proc.stderr
    assert "Traceback" not in proc.stderr
    assert not (tmp_path / "out").exists()


def test_missing_file_is_a_message(tmp_path):
    proc = run_cli(tmp_path / "nope.csv")
    assert proc.returncode == 2 and "not found" in proc.stderr and "Traceback" not in proc.stderr


def test_bad_as_of_is_a_message(tmp_path):
    proc = run_cli(SAMPLE, "--as-of", "30/11/2026", "--out", tmp_path / "out")
    assert proc.returncode == 2 and "YYYY-MM-DD" in proc.stderr and "Traceback" not in proc.stderr


def test_bad_config_is_a_message(tmp_path):
    cfg = tmp_path / "c.json"
    cfg.write_text("{oops")
    proc = run_cli(SAMPLE, "--config", cfg, "--out", tmp_path / "out")
    assert proc.returncode == 2 and "not valid JSON" in proc.stderr and "Traceback" not in proc.stderr


def test_custom_config_changes_threshold(tmp_path):
    cfg = tmp_path / "c.json"
    cfg.write_text('{"threshold_days": 30}')
    proc = run_cli(SAMPLE, "--as-of", "2026-11-30", "--config", cfg, "--out", tmp_path / "out")
    rows, parts = counts_from(proc.stdout)
    assert parts[0] == 5  # only the 5 candidates with no status date are stuck at 30 days
    assert rows == sum(parts)


@pytest.mark.parametrize("content", [b"", (HEADER + "\n").encode(), ("﻿" + HEADER).encode()])
def test_empty_file_says_so_and_exits_0(tmp_path, content):
    path = tmp_path / "empty.csv"
    path.write_bytes(content)
    proc = run_cli(path, "--out", tmp_path / "out")
    assert proc.returncode == 0
    assert "no candidate rows" in proc.stdout.lower()
    assert "0 rows = 0 stuck + 0 not stuck + 0 closed + 0 flagged" in proc.stdout
    assert (tmp_path / "out" / "report.html").exists()
    assert (tmp_path / "out" / "issues.csv").exists()


def test_main_can_be_called_in_process(tmp_path, capsys):
    assert main([str(SAMPLE), "--as-of", "2026-11-30", "--out", str(tmp_path / "out")]) == 0
    assert "(adds up)" in capsys.readouterr().out


# --- scale ----------------------------------------------------------------------------------------------

def test_twelve_thousand_rows_run_fast_and_lose_nothing(tmp_path):
    rng = random.Random(42)
    statuses = ["New candidate", "Send Assessment", "Assessment Completed", "Interview Requested",
                "Interview Scheduled", "Offer Sent", "Rejected", "Hired"]
    managers = ["Dana Wu", "Mike Torres", "Ola Berg", "", "  dana  WU "]
    formats = ["{:%Y-%m-%d}", "{:%d %b %Y}", "{:%m/%d/%Y}"]
    lines = [HEADER + ",Notes"]
    for i in range(12_000):
        day = __import__("datetime").date(2026, 11, 1) + __import__("datetime").timedelta(days=rng.randint(0, 40))
        date_text = rng.choice(formats).format(day) if rng.random() > 0.05 else ""
        person = rng.randint(0, 6000)
        job = rng.choice(["Plumber", "HVAC Technician", "Electrician", "Office Assistant"])
        line = (f"Person {person},person{person}@example.com,{job},{rng.choice(managers)},"
                f"{rng.choice(statuses)},{date_text},{rng.randint(40, 99)},n{i % 3}")
        lines.append(line)
        if rng.random() < 0.02:
            lines.append(line)  # exact duplicate
    path = tmp_path / "big.csv"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    start = time.perf_counter()
    proc = run_cli(path, "--as-of", "2026-11-30", "--out", tmp_path / "out")
    elapsed = time.perf_counter() - start

    assert proc.returncode == 0, proc.stderr
    assert elapsed < 10, f"took {elapsed:.1f}s"
    rows, parts = counts_from(proc.stdout)
    assert rows == count_data_rows(path) == len(lines) - 1 > 12_000
    assert sum(parts) == rows
    assert parts[3] > 0  # duplicates and conflicts were flagged
    with open(tmp_path / "out" / "issues.csv", newline="", encoding="utf-8") as f:
        left_out = sum(1 for r in csv.DictReader(f) if r["Left Off Lists"] == "yes")
    assert left_out == parts[3]
