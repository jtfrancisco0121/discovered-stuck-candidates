import csv
import email
from email import policy

import pytest

from conftest import SAMPLE, SAMPLE_AS_OF, csv_text
from stucklib.output import format_counts, write_outputs
from stucklib.parse import read_export
from stucklib.rules import evaluate


def build(path, config, as_of=SAMPLE_AS_OF):
    return evaluate(read_export(path, config, as_of), config, as_of)


def read_eml(path):
    return email.message_from_bytes(path.read_bytes(), policy=policy.default)


def block_for(body, name):
    """The candidate's block in an email body: the lines from their name line up to the next blank line."""
    blocks = [b.splitlines() for b in body.split("\n\n")]
    found = [b for b in blocks if b and b[0].startswith(name + ",")]
    assert len(found) == 1, f"expected one block for {name}, found {len(found)}"
    return found[0]


def field(block, label):
    """The value of 'Label: value' in a block, joining wrapped continuation lines."""
    for i, line in enumerate(block):
        if line.startswith(f"  {label}:"):
            value = [line.split(":", 1)[1].strip()]
            for more in block[i + 1:]:
                if not more.startswith(" " * 4):  # the next label line ends the wrapped value
                    break
                value.append(more.strip())
            return " ".join(value)
    raise AssertionError(f"no {label!r} in {block}")


@pytest.fixture
def sample_out(config, tmp_path):
    out = tmp_path / "out"
    result = build(SAMPLE, config)
    write_outputs(result, out)
    return result, out


def test_one_email_per_manager_with_stuck_candidates_plus_no_manager(sample_out):
    _, out = sample_out
    assert sorted(p.name for p in out.glob("*.eml")) == [
        "stuck-dana-wu.eml", "stuck-mike-torres.eml", "stuck-no-hiring-manager.eml"]


def test_manager_email_is_a_parseable_unsent_draft(sample_out):
    _, out = sample_out
    msg = read_eml(out / "stuck-dana-wu.eml")
    assert msg.get_content_type() == "text/plain"
    assert not msg["To"]
    assert msg["X-Unsent"] == "1"
    assert "Dana Wu" in msg["Subject"] and "12" in msg["Subject"] and "30 Nov 2026" in msg["Subject"]


def test_manager_email_lists_exactly_their_stuck_candidates(sample_out):
    result, out = sample_out
    body = read_eml(out / "stuck-dana-wu.eml").get_content()
    assert body.startswith("Hi Dana,")
    for entry in result.by_manager["Dana Wu"]:
        block_for(body, entry.row.name)
    for not_listed in ("Carla Patel", "Quinn Brown", "Mike Torres", "Hana Smith"):
        assert not_listed not in body


def test_each_candidate_is_one_short_block(sample_out):
    _, out = sample_out
    body = read_eml(out / "stuck-dana-wu.eml").get_content()
    kai = block_for(body, "Kai Lopez")
    assert kai[0] == "Kai Lopez, Office Assistant"
    assert field(kai, "Status") == "Interview Scheduled"
    assert field(kai, "Why stuck") == "Interview likely passed, no outcome recorded"
    assert field(kai, "Days stuck") == "20"
    assert field(kai, "Next action") == "Record the outcome"
    labels = [line.split(":")[0].strip() for line in kai[1:] if not line.startswith(" " * 4)]
    assert labels == ["Status", "Why stuck", "Days stuck", "Next action"]
    pia = block_for(body, "Pia Lee")
    assert field(pia, "Days stuck") == "unknown" and "check the date" in field(pia, "Why stuck")


def test_no_table_in_the_email(sample_out):
    _, out = sample_out
    for path in out.glob("*.eml"):
        body = read_eml(path).get_content()
        assert " | " not in body and "-+-" not in body


def test_assessment_score_is_shown_in_the_email(sample_out):
    _, out = sample_out
    body = read_eml(out / "stuck-dana-wu.eml").get_content()
    assert field(block_for(body, "Omar Patel"), "Next action") == "Call them (score: 72)"


def test_mike_torres_email_has_one_block_per_stuck_candidate(sample_out):
    result, out = sample_out
    body = read_eml(out / "stuck-mike-torres.eml").get_content()
    entries = result.by_manager["Mike Torres"]
    assert len(entries) == 6
    blocks = [b.splitlines() for b in body.split("\n\n") if "  Next action:" in b]
    assert sorted(b[0] for b in blocks) == sorted(f"{e.row.name}, {e.row.job}" for e in entries)


def assert_lines_fit(body, limit=78):
    long_lines = [line for line in body.splitlines() if len(line) > limit]
    assert long_lines == []


def test_no_email_body_line_is_longer_than_78_characters(sample_out):
    _, out = sample_out
    paths = sorted(out.glob("*.eml"))
    assert len(paths) == 3
    for path in paths:
        assert_lines_fit(read_eml(path).get_content())


def test_long_values_wrap_to_78_characters_and_lose_nothing(config, write_csv, tmp_path):
    name = "Maximiliana Alexandrina Featherstonehaugh-Cholmondeley de la Vega-Rodriguez"
    job = "Senior Customer Experience and Operations Coordinator (Night Shift, Warehouse 3)"
    word = "X" * 100  # one word longer than a whole line
    path = write_csv(csv_text(
        f'{name},m@example.com,"{job}",Bartholomew Christophersen-Wolfeschlegelsteinhausen,Offer Sent,2026-11-01,',
        f"{word},w@example.com,Clerk,,Offer Sent,2026-11-01,",
    ))
    out = tmp_path / "out"
    write_outputs(build(path, config), out)
    manager = read_eml(next(p for p in out.glob("stuck-b*.eml"))).get_content()
    no_manager = read_eml(out / "stuck-no-hiring-manager.eml").get_content()
    for body in (manager, no_manager):
        assert_lines_fit(body)
    flat = " ".join(manager.split())
    assert name in flat and job in flat
    assert "This candidate has been in the same status" in flat
    assert word in "".join(no_manager.split())


def test_no_manager_email_holds_every_electrician(sample_out):
    _, out = sample_out
    msg = read_eml(out / "stuck-no-hiring-manager.eml")
    body = msg.get_content()
    assert "No hiring manager" in msg["Subject"]
    for name in ("Rosa Smith", "Hana Smith", "Eli Garcia", "Lena Lee", "Ben Kim", "Pia Lopez",
                 "Hana Nguyen", "Pia Lee", "Ana Smith", "Eli Kim"):
        assert name in body
    assert body.count("Electrician") == 10
    assert "Kai Lopez" not in body


def test_report_html_has_counts_every_manager_and_issues(sample_out):
    result, out = sample_out
    html = (out / "report.html").read_text(encoding="utf-8")
    for manager in result.managers:
        assert manager in html
    assert "No hiring manager" in html
    assert "exact duplicate of line 5" in html
    assert "47" in html and "24" in html
    assert html.lstrip().lower().startswith("<!doctype html>")


def test_report_lists_managers_with_nothing_stuck(config, write_csv, tmp_path):
    path = write_csv(csv_text(
        "Ann Doe,ann@example.com,Plumber,Mike Torres,Offer Sent,2026-11-01,",
        "Bo Ray,bo@example.com,Clerk,Dana Wu,Offer Sent,2026-11-29,",
    ))
    write_outputs(build(path, config), tmp_path / "out")
    html = (tmp_path / "out" / "report.html").read_text(encoding="utf-8")
    assert "Dana Wu" in html and "Nothing stuck" in html
    assert not (tmp_path / "out" / "stuck-dana-wu.eml").exists()


def test_report_escapes_html_in_data(config, write_csv, tmp_path):
    path = write_csv(csv_text("<script>x</script>,a@example.com,Plumber,Mike,Offer Sent,2026-11-01,"))
    write_outputs(build(path, config), tmp_path / "out")
    html = (tmp_path / "out" / "report.html").read_text(encoding="utf-8")
    assert "<script>x" not in html and "&lt;script&gt;x" in html


def test_report_mentions_unknown_columns(config, write_csv, tmp_path):
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-01,80,web",
                              header="Candidate Name,Email,Job Title,Hiring Manager,Status,Status Date,"
                                     "Assessment Score,Source"))
    write_outputs(build(path, config), tmp_path / "out")
    assert "Source" in (tmp_path / "out" / "report.html").read_text(encoding="utf-8")


def test_issues_csv_has_line_numbers_and_reasons(sample_out):
    result, out = sample_out
    with open(out / "issues.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len(result.issues)
    assert all(row["Line"].isdigit() for row in rows)
    by_line = {}
    for row in rows:
        by_line.setdefault(int(row["Line"]), []).append(row)
    assert "exact duplicate" in by_line[47][0]["Reason"]
    assert by_line[25][0]["Candidate Name"] == "Tara Reyes" and by_line[25][0]["Status"] == "Offer Sent"
    assert any("no hiring manager" in r["Reason"] for r in by_line[8])


def test_issues_csv_left_out_rows_match_flagged_count(sample_out):
    result, out = sample_out
    with open(out / "issues.csv", newline="", encoding="utf-8") as f:
        left_out = [r for r in csv.DictReader(f) if r["Left Off Lists"] == "yes"]
    assert len(left_out) == result.counts["flagged"] == 3


def test_issues_csv_lists_unknown_column_on_line_1(config, write_csv, tmp_path):
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-01,80,web",
                              header="Candidate Name,Email,Job Title,Hiring Manager,Status,Status Date,"
                                     "Assessment Score,Source"))
    write_outputs(build(path, config), tmp_path / "out")
    with open(tmp_path / "out" / "issues.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows[0]["Line"] == "1" and "Source" in rows[0]["Reason"]


def test_manager_names_make_safe_distinct_file_names(config, write_csv, tmp_path):
    path = write_csv(csv_text(
        "Ann Doe,ann@example.com,Plumber,O'Brien / Ops,Offer Sent,2026-11-01,",
        "Bo Ray,bo@example.com,Plumber,O Brien Ops,Offer Sent,2026-11-01,",
    ))
    write_outputs(build(path, config), tmp_path / "out")
    names = sorted(p.name for p in (tmp_path / "out").glob("*.eml"))
    assert names == ["stuck-o-brien-ops-2.eml", "stuck-o-brien-ops.eml"]


def test_old_drafts_from_a_previous_run_are_removed(config, write_csv, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "stuck-someone-else.eml").write_text("old")
    (out / "keep-me.txt").write_text("mine")
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-29,"))
    write_outputs(build(path, config), out)
    assert not (out / "stuck-someone-else.eml").exists()
    assert (out / "keep-me.txt").exists()


def test_empty_result_still_writes_report_and_issues(config, write_csv, tmp_path):
    write_outputs(build(write_csv(b""), config), tmp_path / "out")
    out = tmp_path / "out"
    assert (out / "report.html").exists() and (out / "issues.csv").exists()
    assert list(out.glob("*.eml")) == []
    assert "no candidate rows" in (out / "report.html").read_text(encoding="utf-8").lower()


def test_counts_line(sample_out):
    result, _ = sample_out
    assert format_counts(result) == (
        "47 rows = 24 stuck + 16 not stuck + 4 closed + 3 flagged (adds up)")


def test_blank_status_keeps_the_block_whole(config, write_csv, tmp_path):
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,,2026-11-01,"))
    out = tmp_path / "out"
    write_outputs(build(path, config), out)
    body = read_eml(out / "stuck-mike.eml").get_content()
    block = block_for(body, "Ann Doe")
    assert field(block, "Status") == "(no status)"
    assert field(block, "Next action") == "Check the status in the system"
    assert "(no status)" in (out / "report.html").read_text(encoding="utf-8")
