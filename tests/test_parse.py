from datetime import date

import pytest

from conftest import HEADER, SAMPLE, SAMPLE_AS_OF, csv_text
from stucklib.parse import ExportError, parse_date, read_export

AS_OF = date(2026, 11, 30)
FORMATS = ["%Y-%m-%d", "%d %b %Y", "%d %B %Y", "%m/%d/%Y"]


# --- dates -------------------------------------------------------------------

@pytest.mark.parametrize("text", ["2026-11-12", "12 Nov 2026", "11/12/2026", " 12 November 2026 "])
def test_each_date_format(text):
    assert parse_date(text, FORMATS) == date(2026, 11, 12)


def test_slash_dates_are_us_month_first():
    assert parse_date("03/04/2026", FORMATS) == date(2026, 3, 4)


def test_blank_date_is_none():
    assert parse_date("   ", FORMATS) is None


@pytest.mark.parametrize("text", ["31/11/2026", "next week", "2026-13-01", "12 Nov"])
def test_unreadable_date_raises(text):
    with pytest.raises(ValueError):
        parse_date(text, FORMATS)


@pytest.mark.parametrize("text, expected", [
    ("2026/11/15", date(2026, 11, 15)),
    ("Nov 20, 2026", date(2026, 11, 20)),
    ("November 20, 2026", date(2026, 11, 20)),
    ("Nov 20 2026", date(2026, 11, 20)),
    ("30/11/2026", date(2026, 11, 30)),   # day over 12: can only be day first
    ("13/1/2026", date(2026, 1, 13)),
])
def test_settings_read_other_unambiguous_dates(config, text, expected):
    assert parse_date(text, config.date_formats) == expected


@pytest.mark.parametrize("text, expected", [
    ("11/12/2026", date(2026, 11, 12)),   # ambiguous: stays US month first
    ("03/04/2026", date(2026, 3, 4)),
])
def test_settings_keep_ambiguous_slash_dates_month_first(config, text, expected):
    assert parse_date(text, config.date_formats) == expected


@pytest.mark.parametrize("text", ["31/11/2026", "13/13/2026", "2026-02-30", "Nov 31, 2026", "next week"])
def test_settings_still_reject_impossible_dates(config, text):
    with pytest.raises(ValueError):
        parse_date(text, config.date_formats)


# --- the sample ----------------------------------------------------------------

def test_sample_reads_every_row_cleanly(config):
    result = read_export(SAMPLE, config, SAMPLE_AS_OF)
    assert result.data_rows == 47
    assert len(result.rows) == 47
    assert result.issues == []
    assert result.unknown_columns == []
    first = result.rows[0]
    assert (first.line, first.name, first.job, first.manager, first.status) == (
        2, "Kai Lopez", "Office Assistant", "Dana Wu", "Interview Scheduled")
    assert first.status_date == date(2026, 11, 10)


# --- rows with fixable problems stay; rows that cannot be used go to issues ---------------

def test_blank_date_row_is_kept(config, write_csv):
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,,"))
    result = read_export(path, config, AS_OF)
    assert len(result.rows) == 1 and result.rows[0].status_date is None
    assert result.issues == []


def test_unreadable_date_row_is_kept_with_the_date_problem(config, write_csv):
    path = write_csv(csv_text(
        "Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-01,",
        "Bo Ray,bo@example.com,Plumber,Mike,Offer Sent,31/11/2026,",
    ))
    result = read_export(path, config, AS_OF)
    assert [r.name for r in result.rows] == ["Ann Doe", "Bo Ray"]
    assert result.issues == []
    bo = result.rows[1]
    assert bo.line == 3 and bo.status_date is None and bo.date_text == "31/11/2026"
    assert "unreadable date '31/11/2026'" in bo.date_problem
    assert result.rows[0].date_problem == ""


def test_future_date_row_is_kept_with_the_date_problem(config, write_csv):
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-12-01,"))
    result = read_export(path, config, AS_OF)
    assert result.issues == []
    (row,) = result.rows
    assert row.status_date is None and "after today" in row.date_problem and "2026-12-01" in row.date_problem


def test_date_equal_to_today_is_fine(config, write_csv):
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-30,"))
    assert len(read_export(path, config, AS_OF).rows) == 1


def test_unknown_status_row_is_kept_with_the_status_problem(config, write_csv):
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,Hired,2026-11-01,"))
    result = read_export(path, config, AS_OF)
    assert result.issues == []
    (row,) = result.rows
    assert row.status == "Hired" and "unknown status 'Hired'" in row.status_problem
    assert row.status_date == date(2026, 11, 1)


def test_blank_status_row_is_kept_with_the_status_problem(config, write_csv):
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,,2026-11-01,"))
    result = read_export(path, config, AS_OF)
    assert result.issues == []
    (row,) = result.rows
    assert row.status == "" and row.status_problem == "no status"


def test_row_without_name_or_email_goes_to_issues(config, write_csv):
    path = write_csv(csv_text(",,Plumber,Mike,Offer Sent,2026-11-01,"))
    result = read_export(path, config, AS_OF)
    assert result.rows == [] and "name" in result.issues[0].reason.lower()


def test_row_with_email_but_no_name_is_kept_under_its_email(config, write_csv):
    path = write_csv(csv_text(",ann@example.com,Plumber,Mike,Offer Sent,2026-11-01,"))
    (row,) = read_export(path, config, AS_OF).rows
    assert row.name == "ann@example.com"


def test_row_with_too_many_values_goes_to_issues(config, write_csv):
    path = write_csv(csv_text("Doe, Ann,ann@example.com,Plumber,Mike,Offer Sent,2026-11-01,"))
    result = read_export(path, config, AS_OF)
    assert result.rows == [] and "more values" in result.issues[0].reason


def test_row_with_too_many_values_shows_the_row_as_written_not_shifted_values(config, write_csv):
    path = write_csv(csv_text("Doe, Ann,ann@example.com,Plumber,Mike,Offer Sent,2026-11-01,"))
    (issue,) = read_export(path, config, AS_OF).issues
    assert all(value == "" for value in issue.values.values())  # no shifted name, job or status
    assert 'the row as written: "Doe, Ann,ann@example.com,Plumber,Mike,Offer Sent,2026-11-01,"' in issue.reason


def test_row_with_missing_trailing_values_is_padded(config, write_csv):
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,Offer Sent"))
    (row,) = read_export(path, config, AS_OF).rows
    assert row.status_date is None and row.score == ""


def test_all_blank_row_goes_to_issues_but_empty_lines_are_skipped(config, write_csv):
    path = write_csv(csv_text(",,,,,,", "", "Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-01,"))
    result = read_export(path, config, AS_OF)
    assert result.data_rows == 2
    assert len(result.rows) == 1
    assert result.issues[0].line == 2 and "blank" in result.issues[0].reason
    assert result.rows[0].line == 4


def test_quoted_value_with_line_break_keeps_line_numbers_right(config, write_csv):
    path = write_csv(csv_text(
        '"Ann\nDoe",ann@example.com,Plumber,Mike,Offer Sent,2026-11-01,',
        ",,Plumber,Mike,Offer Sent,2026-11-01,",
    ))
    result = read_export(path, config, AS_OF)
    assert result.rows[0].line == 2
    assert result.issues[0].line == 4


# --- columns -------------------------------------------------------------------------

def test_reordered_columns(config, write_csv):
    header = "Status,Hiring Manager,Assessment Score,Status Date,Email,Job Title,Candidate Name"
    path = write_csv(csv_text("Offer Sent,Mike,80,2026-11-01,ann@example.com,Plumber,Ann Doe", header=header))
    (row,) = read_export(path, config, AS_OF).rows
    assert (row.name, row.email, row.job, row.manager, row.status, row.score) == (
        "Ann Doe", "ann@example.com", "Plumber", "Mike", "Offer Sent", "80")
    assert row.status_date == date(2026, 11, 1)


def test_unknown_extra_column_is_reported_not_fatal(config, write_csv):
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-01,80,Twitter",
                              header=HEADER + ",Source"))
    result = read_export(path, config, AS_OF)
    assert len(result.rows) == 1
    assert result.unknown_columns == ["Source"]


def test_missing_required_column_is_a_clear_error(config, write_csv):
    header = "Candidate Name,Email,Job Title,Hiring Manager,Status Date"
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,2026-11-01", header=header))
    with pytest.raises(ExportError) as err:
        read_export(path, config, AS_OF)
    message = str(err.value)
    assert "Status" in message and "Columns found" in message


def test_optional_columns_may_be_missing(config, write_csv):
    header = "Candidate Name,Job Title,Hiring Manager,Status,Status Date"
    path = write_csv(csv_text("Ann Doe,Plumber,Mike,Offer Sent,2026-11-01", header=header))
    (row,) = read_export(path, config, AS_OF).rows
    assert row.email == "" and row.score == ""


def test_headers_match_ignoring_case_spaces_and_aliases(config, write_csv):
    header = "  candidate NAME ,E-mail,JOB title,hiring_manager,  STAGE,Status  Date,Score"
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,  offer SENT ,2026-11-01,80", header=header))
    (row,) = read_export(path, config, AS_OF).rows
    assert row.status == "Offer Sent" and row.manager == "Mike" and row.score == "80"


def test_values_are_trimmed(config, write_csv):
    path = write_csv(csv_text("  Ann   Doe ,  ANN@example.com ,Plumber , Mike  Torres ,Offer Sent,2026-11-01,"))
    (row,) = read_export(path, config, AS_OF).rows
    assert row.name == "Ann Doe" and row.manager == "Mike Torres" and row.email == "ANN@example.com"


def test_utf8_bom_is_handled(config, write_csv):
    path = write_csv(("﻿" + csv_text("Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-01,")).encode("utf-8"))
    result = read_export(path, config, AS_OF)
    assert len(result.rows) == 1 and result.unknown_columns == []


def test_windows_encoded_file_is_read_with_a_note(config, write_csv):
    path = write_csv(csv_text("Zoë Doe,zoe@example.com,Plumber,Mike,Offer Sent,2026-11-01,").encode("cp1252"))
    result = read_export(path, config, AS_OF)
    assert result.rows[0].name == "Zoë Doe"
    assert any("encoding" in note.lower() for note in result.notes)


# --- empty files ---------------------------------------------------------------------------

@pytest.mark.parametrize("content", [b"", b"  \n\n", (HEADER + "\n").encode(), HEADER.encode()])
def test_empty_files_give_zero_rows(config, write_csv, content):
    result = read_export(write_csv(content), config, AS_OF)
    assert result.data_rows == 0 and result.rows == [] and result.issues == []
