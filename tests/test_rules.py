from datetime import date, timedelta

import pytest

from conftest import SAMPLE, SAMPLE_AS_OF, csv_text
from stucklib.parse import Row, read_export
from stucklib.rules import classify, evaluate

AS_OF = date(2026, 11, 30)


def make_row(status, days_ago=None, score="", manager="Mike", line=2):
    status_date = None if days_ago is None else AS_OF - timedelta(days=days_ago)
    return Row(line=line, name="Ann Doe", email="ann@example.com", job="Plumber", manager=manager,
               status=status, status_date=status_date,
               date_text="" if status_date is None else status_date.isoformat(), score=score, raw=())


def run(path, config, as_of=AS_OF):
    return evaluate(read_export(path, config, as_of), config, as_of)


# --- one rule per status, both sides of the 7-day line ------------------------------

OPEN = {
    "New candidate": ("Not reviewed yet", "Send the assessment, or reject"),
    "Send Assessment": ("Assessment not finished", "Send a reminder, or close"),
    "Assessment Completed": ("Finished the assessment, nobody called", "Call them (score: 85)"),
    "Interview Requested": ("Invited to interview, never booked", "Call to book a time"),
    "Interview Scheduled": ("Interview likely passed, no outcome recorded", "Record the outcome"),
    "Offer Sent": ("No answer to the offer", "Follow up"),
}


@pytest.mark.parametrize("status", OPEN)
def test_open_status_is_stuck_after_more_than_7_days(config, status):
    entry = classify(make_row(status, days_ago=8, score="85"), config, AS_OF)
    assert entry.category == "stuck"
    assert entry.days == 8
    assert (entry.why, entry.action) == OPEN[status]


@pytest.mark.parametrize("status", OPEN)
def test_open_status_is_not_stuck_at_exactly_7_days(config, status):
    entry = classify(make_row(status, days_ago=7), config, AS_OF)
    assert entry.category == "not_stuck"
    assert entry.days == 7


def test_rejected_is_never_stuck(config):
    assert classify(make_row("Rejected", days_ago=300), config, AS_OF).category == "closed"
    assert classify(make_row("Rejected"), config, AS_OF).category == "closed"


def test_blank_date_stays_on_the_list_with_days_unknown(config):
    entry = classify(make_row("Offer Sent"), config, AS_OF)
    assert entry.category == "stuck"
    assert entry.days is None
    assert "days unknown, check the date" in entry.why


def test_missing_score_is_said_plainly(config):
    entry = classify(make_row("Assessment Completed", days_ago=10), config, AS_OF)
    assert entry.action == "Call them (score: not recorded)"


def test_per_status_threshold_from_config(config):
    config.status("Offer Sent").threshold_days = 2
    assert classify(make_row("Offer Sent", days_ago=3), config, AS_OF).category == "stuck"
    assert classify(make_row("New candidate", days_ago=3), config, AS_OF).category == "not_stuck"


def test_as_of_date_is_respected(config, write_csv):
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-20,"))
    assert run(path, config, date(2026, 11, 27)).counts["stuck"] == 0
    assert run(path, config, date(2026, 11, 28)).counts["stuck"] == 1


# --- duplicates and conflicts on the sample --------------------------------------------

@pytest.fixture
def sample(config):
    return evaluate(read_export(SAMPLE, config, SAMPLE_AS_OF), config, SAMPLE_AS_OF)


def entries_for(result, name, job=None):
    return [e for e in result.entries if e.row.name == name and (job is None or e.row.job == job)]


def test_exact_duplicate_is_merged_and_reported(sample):
    assert len(entries_for(sample, "Hana Lee", "HVAC Technician")) == 1
    (issue,) = [i for i in sample.issues if i.line == 47]
    assert issue.left_out and "exact duplicate of line 5" in issue.reason


def test_conflict_latest_status_date_wins_tara_reyes(sample):
    (entry,) = entries_for(sample, "Tara Reyes", "HVAC Technician")
    assert entry.row.status == "New candidate" and entry.row.line == 24
    (issue,) = [i for i in sample.issues if i.line == 25]
    assert issue.left_out and "line 24" in issue.reason and "Offer Sent" in issue.reason


def test_conflict_latest_status_date_wins_rosa_lopez(sample):
    (entry,) = entries_for(sample, "Rosa Lopez", "Plumber")
    assert entry.row.status == "New candidate" and entry.row.line == 48
    assert any(i.line == 6 and i.left_out and "line 48" in i.reason for i in sample.issues)


def test_same_person_on_several_jobs_keeps_one_entry_per_job(sample):
    assert sorted(e.row.job for e in entries_for(sample, "Lena Lee")) == [
        "Electrician", "HVAC Technician", "Plumber"]
    assert len(entries_for(sample, "Rosa Lopez")) == 2


def test_sample_counts(sample):
    assert sample.counts == {"rows": 47, "stuck": 24, "not_stuck": 16, "closed": 4, "flagged": 3}


def test_sample_stuck_lists_per_manager(sample):
    dana = {e.row.name for e in sample.by_manager["Dana Wu"]}
    mike = {(e.row.name, e.row.job) for e in sample.by_manager["Mike Torres"]}
    assert dana == {"Kai Lopez", "Nia Brown", "Omar Patel", "Pia Lee", "Pia Patel", "Tara Lee", "Dev Garcia",
                    "Carla Garcia", "Ana Patel", "Sam Santos", "Ana Kim", "Quinn Santos"}
    assert mike == {("Lena Lee", "HVAC Technician"), ("Carla Nguyen", "HVAC Technician"),
                    ("Hana Lee", "HVAC Technician"), ("Rosa Lopez", "HVAC Technician"),
                    ("Kai Brown", "Plumber"), ("Lena Lee", "Plumber")}
    assert all(e.category == "stuck" for e in sample.by_manager["Mike Torres"])


def test_eight_days_in_the_sample_is_stuck(sample):
    (eli,) = entries_for(sample, "Eli Garcia")
    assert (eli.days, eli.category) == (8, "stuck")


def test_no_hiring_manager_list_holds_every_electrician(sample):
    electricians = {e.row.name for e in sample.entries if e.row.job == "Electrician"}
    assert len(electricians) == 10
    assert {e.row.name for e in sample.no_manager} == electricians
    assert sum(e.category == "stuck" for e in sample.no_manager) == 6
    assert "" not in sample.by_manager


def test_stuck_list_sorted_most_days_first_unknown_last(sample):
    days = [e.days for e in sample.by_manager["Dana Wu"]]
    known = [d for d in days if d is not None]
    assert known == sorted(known, reverse=True)
    assert days[-2:] == [None, None]


def test_every_manager_is_known_even_with_nothing_stuck(config, write_csv):
    path = write_csv(csv_text(
        "Ann Doe,ann@example.com,Plumber,Mike Torres,Offer Sent,2026-11-01,",
        "Bo Ray,bo@example.com,Clerk,Dana Wu,Offer Sent,2026-11-29,",
    ))
    result = run(path, config)
    assert result.managers == ["Dana Wu", "Mike Torres"]
    assert result.by_manager["Dana Wu"] == []


def test_unknown_status_stays_on_the_managers_list_marked_check_the_status(config, write_csv):
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,Hired,2026-11-25,"))
    result = run(path, config)
    (entry,) = result.by_manager["Mike"]
    assert entry.category == "stuck" and entry.days == 5  # listed even inside 7 days: someone must fix it
    assert "check the status" in entry.why and "Hired" in entry.why
    assert entry.action == "Check the status in the system"
    (issue,) = result.issues
    assert not issue.left_out and "unknown status 'Hired'" in issue.reason
    assert issue.outcome == "On Mike's list, marked 'check the status'"
    assert result.counts == {"rows": 1, "stuck": 1, "not_stuck": 0, "closed": 0, "flagged": 0}


def test_blank_status_stays_on_the_list_marked_check_the_status(config, write_csv):
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,Mike,,2026-11-01,"))
    result = run(path, config)
    (entry,) = result.by_manager["Mike"]
    assert "No status" in entry.why and "check the status" in entry.why
    assert [i.reason for i in result.issues] == ["no status"]


@pytest.mark.parametrize("date_text, reason", [
    ("31/11/2026", "unreadable date '31/11/2026'"),
    ("2026-12-05", "status date 2026-12-05 is after today (2026-11-30)"),
])
def test_bad_date_stays_on_the_list_marked_check_the_date(config, write_csv, date_text, reason):
    path = write_csv(csv_text(f"Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,{date_text},"))
    result = run(path, config)
    (entry,) = result.by_manager["Mike"]
    assert entry.days is None and entry.why == "No answer to the offer (days unknown, check the date)"
    (issue,) = result.issues
    assert not issue.left_out and reason in issue.reason
    assert issue.outcome == "On Mike's list, marked 'days unknown, check the date'"


def test_unknown_status_and_bad_date_with_no_manager_go_on_the_no_manager_list(config, write_csv):
    path = write_csv(csv_text("Ann Doe,ann@example.com,Plumber,,On Hold,someday,"))
    result = run(path, config)
    (entry,) = result.no_manager
    assert "check the status" in entry.why and "check the date" in entry.why
    reasons = sorted(i.reason for i in result.issues)
    assert reasons[:2] == ["no hiring manager", "unknown status 'On Hold' (not in the settings file)"]
    assert reasons[2].startswith("unreadable date 'someday'")
    assert not any(i.left_out for i in result.issues)


def test_only_blank_rows_duplicates_and_nameless_rows_are_left_out(config, write_csv):
    good = "Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-01,"
    path = write_csv(csv_text(
        good, good,                                               # exact duplicate
        "Ann Doe,ann@example.com,Plumber,Mike,New candidate,2026-10-01,",  # older conflicting status
        ",,,,,,",                                                 # blank row
        ",,Plumber,Mike,Offer Sent,2026-11-01,",                  # no name, no email
        "Bo Ray,bo@example.com,Plumber,Mike,Hired,2026-11-01,",   # unknown status: kept
        "Cy Park,cy@example.com,Plumber,Mike,Offer Sent,2026-02-30,",  # impossible date: kept
        "Di Moss,di@example.com,Plumber,Mike,Offer Sent,2027-01-01,",  # future date: kept
        "Ed Fry,ed@example.com,Plumber,Mike,,2026-11-01,",        # no status: kept
    ))
    result = run(path, config)
    assert sorted(i.line for i in result.issues if i.left_out) == [3, 4, 5, 6]
    assert sorted(e.row.name for e in result.by_manager["Mike"]) == ["Ann Doe", "Bo Ray", "Cy Park", "Di Moss",
                                                                     "Ed Fry"]


def test_unknown_status_in_a_conflict_does_not_crash_and_known_status_wins_a_tie(config, write_csv):
    path = write_csv(csv_text(
        "Ann Doe,ann@example.com,Plumber,Mike,Hired,2026-11-05,",
        "Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-05,",
    ))
    (entry,) = run(path, config).entries
    assert entry.row.status == "Offer Sent"


def test_blank_date_and_no_manager_are_warned_but_kept(sample):
    warnings = [i for i in sample.issues if not i.left_out]
    assert any(i.line == 3 and "no status date" in i.reason for i in warnings)  # Lena Lee, HVAC
    assert any(i.line == 8 and "no hiring manager" in i.reason for i in warnings)  # Rosa Smith


# --- duplicates and conflicts on hand-made rows ---------------------------------------------

def left_out_reason(result, line):
    (issue,) = [i for i in result.issues if i.line == line and i.left_out]
    return issue.reason


def test_same_date_tie_reason_says_furthest_along_status_kept(config, write_csv):
    path = write_csv(csv_text(
        "Ann Doe,ann@example.com,Plumber,Mike,Send Assessment,2026-11-05,",
        "Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-05,",
    ))
    reason = left_out_reason(run(path, config), 2)
    assert "same date" in reason and "furthest-along status kept" in reason
    assert "latest status date" not in reason


def test_different_dates_reason_says_latest_status_date_kept(config, write_csv):
    path = write_csv(csv_text(
        "Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-01,",
        "Ann Doe,ann@example.com,Plumber,Mike,Send Assessment,2026-11-05,",
    ))
    reason = left_out_reason(run(path, config), 2)
    assert "latest status date kept" in reason and "furthest-along" not in reason


def test_dated_row_beats_blank_date_reason(config, write_csv):
    path = write_csv(csv_text(
        "Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-05,",
        "Ann Doe,ann@example.com,Plumber,Mike,New candidate,,",
    ))
    reason = left_out_reason(run(path, config), 3)
    assert "row with a date kept" in reason


def test_rows_differing_only_in_an_ignored_column_are_a_duplicate_not_a_conflict(config, write_csv):
    header = "Candidate Name,Email,Job Title,Hiring Manager,Status,Status Date,Assessment Score,Source"
    path = write_csv(csv_text(
        "Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-05,,web",
        "Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-05,,referral",
        "Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-05,,web",
        header=header))
    result = run(path, config)
    assert len(result.entries) == 1 and result.entries[0].row.line == 2
    assert left_out_reason(result, 3) == "duplicate of line 2 (differs only in columns the tool ignores)"
    assert left_out_reason(result, 4) == "exact duplicate of line 2"
    assert not any("conflicting" in i.reason for i in result.issues)

def test_same_email_ignoring_case_and_spaces_is_the_same_person(config, write_csv):
    path = write_csv(csv_text(
        "Ann Doe,ANN@Example.com,Plumber,Mike,Offer Sent,2026-11-01,",
        "Ann Doe, ann@example.com ,plumber,Mike,Rejected,2026-11-20,",
    ))
    result = run(path, config)
    (entry,) = result.entries
    assert entry.row.status == "Rejected"
    assert result.counts == {"rows": 2, "stuck": 0, "not_stuck": 0, "closed": 1, "flagged": 1}


def test_name_is_used_when_email_is_blank(config, write_csv):
    path = write_csv(csv_text(
        "Ann Doe,,Plumber,Mike,Offer Sent,2026-11-01,",
        "ann  doe,,Plumber,Mike,New candidate,2026-11-05,",
        "Bo Ray,,Plumber,Mike,New candidate,2026-11-05,",
    ))
    result = run(path, config)
    assert sorted(e.row.name for e in result.entries) == ["Bo Ray", "ann doe"]


def test_same_name_different_email_are_different_people(config, write_csv):
    path = write_csv(csv_text(
        "Ann Doe,ann1@example.com,Plumber,Mike,Offer Sent,2026-11-01,",
        "Ann Doe,ann2@example.com,Plumber,Mike,New candidate,2026-11-05,",
    ))
    assert len(run(path, config).entries) == 2


def test_same_date_conflict_keeps_the_status_furthest_along(config, write_csv):
    path = write_csv(csv_text(
        "Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-05,",
        "Ann Doe,ann@example.com,Plumber,Mike,Send Assessment,2026-11-05,",
    ))
    (entry,) = run(path, config).entries
    assert entry.row.status == "Offer Sent"


def test_dated_row_beats_blank_date_in_a_conflict(config, write_csv):
    path = write_csv(csv_text(
        "Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-05,",
        "Ann Doe,ann@example.com,Plumber,Mike,New candidate,,",
    ))
    result = run(path, config)
    (entry,) = result.entries
    assert entry.row.status == "Offer Sent"
    assert any(i.line == 3 and i.left_out for i in result.issues)


def test_three_way_duplicate_and_conflict_accounts_for_every_row(config, write_csv):
    row = "Ann Doe,ann@example.com,Plumber,Mike,Offer Sent,2026-11-05,"
    path = write_csv(csv_text(row, row, "Ann Doe,ann@example.com,Plumber,Mike,New candidate,2026-11-06,"))
    result = run(path, config)
    assert len(result.entries) == 1 and result.counts["flagged"] == 2
    assert sorted(i.line for i in result.issues if i.left_out) == [2, 3]


def test_manager_names_are_grouped_ignoring_case_and_spaces(config, write_csv):
    path = write_csv(csv_text(
        "Ann Doe,ann@example.com,Plumber,Mike Torres,Offer Sent,2026-11-01,",
        "Bo Ray,bo@example.com,Plumber, mike  TORRES ,Offer Sent,2026-11-01,",
    ))
    result = run(path, config)
    assert result.managers == ["Mike Torres"]
    assert len(result.by_manager["Mike Torres"]) == 2


def test_issues_are_in_line_order(sample):
    lines = [i.line for i in sample.issues]
    assert lines == sorted(lines)


def test_no_manager_list_shows_stuck_first(sample):
    categories = [e.category for e in sample.no_manager]
    assert categories == ["stuck"] * 6 + ["not_stuck"] * 4
    assert sample.no_manager[5].row.name == "Eli Kim"  # stuck, days unknown: last of the stuck
