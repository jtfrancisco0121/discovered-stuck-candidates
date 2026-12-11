"""Write the results: one email draft per hiring manager, the No hiring manager draft, report.html, issues.csv."""

import csv
import html
import re
import textwrap
from email.message import EmailMessage
from email.utils import formatdate
from pathlib import Path

from stucklib.rules import NOT_STUCK, STUCK

TABLE_HEADERS = ["Candidate", "Job", "Status", "Why stuck", "Days stuck", "Next action"]
ISSUE_HEADERS = ["Line", "Reason", "What the tool did", "Left Off Lists", "Candidate Name", "Email", "Job Title",
                 "Hiring Manager", "Status", "Status Date", "Assessment Score"]
ISSUE_FIELDS = ["name", "email", "job", "manager", "status", "status_date", "score"]
NO_MANAGER_FILE = "stuck-no-hiring-manager.eml"
EMAIL_WIDTH = 78  # longest line in an email body; wider lines wrap badly in Mail, Outlook and on phones
BLOCK_LABELS = ["Status", "Why stuck", "Days stuck", "Next action"]


def nice_date(day):
    return f"{day.day} {day.strftime('%b %Y')}"


def format_counts(result):
    c = result.counts
    return (f"{c['rows']} rows = {c[STUCK]} stuck + {c[NOT_STUCK]} not stuck + {c['closed']} closed + "
            f"{c['flagged']} flagged (adds up)")


def write_outputs(result, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("stuck-*.eml"):
        old.unlink()
    written = []
    used = set()
    for manager in result.managers:
        entries = result.by_manager[manager]
        if not entries:
            continue
        path = out / f"stuck-{_unique_slug(manager, used)}.eml"
        _write_eml(path, _manager_email(manager, entries, result))
        written.append(path)
    if result.no_manager:
        path = out / NO_MANAGER_FILE
        _write_eml(path, _no_manager_email(result))
        written.append(path)
    written.append(_write_report(result, out / "report.html"))
    written.append(_write_issues(result, out / "issues.csv"))
    return written


# --- emails ----------------------------------------------------------------------------------

def _row_cells(entry, no_manager=False):
    days = "unknown" if entry.days is None else str(entry.days)
    why, action = entry.why, entry.action
    if no_manager:
        if entry.category != STUCK:
            why = f"Not stuck yet (within {entry.threshold} days)"
            action = "Find the hiring manager"
        else:
            action = f"Find the hiring manager, then: {action[0].lower()}{action[1:]}"
    return [entry.row.name, entry.row.job or "(no job title)", entry.row.status or "(no status)", why, days, action]


def _wrap(text, indent="", first_indent=None):
    """Wrap text to EMAIL_WIDTH; a word longer than a line is split rather than allowed to overflow."""
    return textwrap.fill(text, EMAIL_WIDTH, initial_indent=indent if first_indent is None else first_indent,
                         subsequent_indent=indent, break_on_hyphens=False)


def candidate_block(cells):
    """One candidate as a short block: name and job, then status, why stuck, days stuck, next action."""
    name, job, status, why, days, action = cells
    label_width = max(len(label) for label in BLOCK_LABELS) + 2  # "Next action: "
    lines = [_wrap(f"{name}, {job}", indent="    ", first_indent="")]
    for label, value in zip(BLOCK_LABELS, [status, why, days, action]):
        first = f"  {label + ':':<{label_width}}"
        # An empty value would wrap to nothing and drop the label, splitting the block in two.
        lines.append(_wrap(str(value) or "-", indent=" " * len(first), first_indent=first))
    return "\n".join(lines)


def candidate_blocks(rows):
    return "\n\n".join(candidate_block(cells) for cells in rows)


def _limit_text(entries):
    limits = {e.threshold for e in entries}
    return f"more than {limits.pop()} days" if len(limits) == 1 else "longer than their status allows"


def _manager_email(manager, entries, result):
    first_name = manager.split()[0]
    count = len(entries)
    noun = "candidate" if count == 1 else "candidates"
    these = f"These {count} candidates have" if count != 1 else "This candidate has"
    lines = [
        f"Hi {first_name},",
        "",
        _wrap(f"{these} been in the same status for {_limit_text(entries)} "
              f"(counted to {nice_date(result.as_of)}). Each one says why, and the next step."),
        "",
        candidate_blocks([_row_cells(e) for e in entries]),
        "",
    ]
    if any(e.days is None for e in entries):
        lines += [_wrap("Days stuck 'unknown': the status date is missing in the system. Please check it."), ""]
    lines += ["Thanks,", ""]
    subject = f"{manager}: {count} stuck {noun} (as of {nice_date(result.as_of)})"
    return subject, "\n".join(lines)


def _no_manager_email(result):
    entries = result.no_manager
    stuck = sum(1 for e in entries if e.category == STUCK)
    lines = [
        "Hi,",
        "",
        _wrap(f"These {len(entries)} open candidates have no hiring manager in the export, so nobody was "
              f"emailed about them. {stuck} of them have been in the same status for more than "
              f"{result.threshold_days} days (counted to {nice_date(result.as_of)})."),
        "",
        candidate_blocks([_row_cells(e, no_manager=True) for e in entries]),
        "",
        _wrap("Please add the hiring manager in the system, or forward this list to the right person."),
        "",
        "Thanks,",
        "",
    ]
    subject = f"No hiring manager: {len(entries)} open candidates, {stuck} stuck (as of {nice_date(result.as_of)})"
    return subject, "\n".join(lines)


def _write_eml(path, subject_body):
    subject, body = subject_body
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["Date"] = formatdate(localtime=True)
    msg["X-Unsent"] = "1"  # opens as an unsent draft in Outlook
    msg.set_content(body)
    path.write_bytes(msg.as_bytes())


def _unique_slug(name, used):
    base = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-") or "manager"
    slug, n = base, 1
    while slug in used or slug == "no-hiring-manager":
        n += 1
        slug = f"{base}-{n}"
    used.add(slug)
    return slug


# --- issues.csv ---------------------------------------------------------------------------------

def _file_level_issues(result):
    rows = [[1, f"unknown column '{name}' (ignored)", "Ignored", "no"] for name in result.unknown_columns]
    rows += [[1, note, "Read anyway", "no"] for note in result.notes]
    return rows


def _write_issues(result, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(ISSUE_HEADERS)
        for row in _file_level_issues(result):
            writer.writerow(row + [""] * len(ISSUE_FIELDS))
        for issue in result.issues:
            writer.writerow([issue.line, issue.reason, issue.outcome, "yes" if issue.left_out else "no",
                             *(issue.values.get(k, "") for k in ISSUE_FIELDS)])
    return path


# --- report.html ------------------------------------------------------------------------------------

STYLE = """
body { font-family: -apple-system, Segoe UI, Arial, sans-serif; margin: 24px; color: #1a1a1a; background: #fff; }
h1 { font-size: 22px; } h2 { font-size: 18px; margin-top: 32px; border-bottom: 1px solid #ccc; }
table { border-collapse: collapse; margin: 8px 0 16px; font-size: 14px; }
th, td { border: 1px solid #ccc; padding: 4px 8px; text-align: left; vertical-align: top; }
th { background: #f0f0f0; } .counts td:last-child { text-align: right; }
.note { background: #fff6d6; padding: 8px 12px; border-left: 4px solid #e0b000; }
.muted { color: #666; }
"""


def _h(value):
    return html.escape(str(value))


def _html_table(headers, rows):
    head = "".join(f"<th>{_h(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{_h(c)}</td>" for c in row) + "</tr>" for row in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def _write_report(result, path):
    c = result.counts
    as_of = nice_date(result.as_of)
    parts = [f"<h1>Stuck candidates, as of {_h(as_of)}</h1>"]
    if c["rows"] == 0:
        parts.append('<p class="note">The file has no candidate rows. Nothing to send.</p>')
    parts.append("<h2>Counts</h2>")
    parts.append('<table class="counts">' + "".join(
        f"<tr><td>{_h(label)}</td><td>{value}</td></tr>" for label, value in [
            ("Rows in the file", c["rows"]), ("Stuck", c[STUCK]), ("Not stuck yet", c[NOT_STUCK]),
            ("Closed (rejected)", c["closed"]), ("Flagged (left off the lists, see Data issues)", c["flagged"]),
        ]) + "</table>")
    parts.append(f'<p class="muted">{_h(format_counts(result))}. Stuck means more than '
                 f'{result.threshold_days} days in the same open status.</p>')
    file_notes = _file_level_issues(result)
    if file_notes:
        parts.append('<div class="note">' + "<br>".join(_h(n[1]) for n in file_notes) + "</div>")

    parts.append("<h2>Hiring managers</h2>")
    if not result.managers:
        parts.append("<p>No hiring managers in the file.</p>")
    for manager in result.managers:
        entries = result.by_manager[manager]
        parts.append(f"<h3>{_h(manager)} ({len(entries)} stuck)</h3>")
        if entries:
            parts.append(_html_table(TABLE_HEADERS, [_row_cells(e) for e in entries]))
        else:
            parts.append("<p>Nothing stuck.</p>")

    parts.append(f"<h2>No hiring manager ({len(result.no_manager)} open candidates)</h2>")
    if result.no_manager:
        parts.append(_html_table(TABLE_HEADERS, [_row_cells(e, no_manager=True) for e in result.no_manager]))
    else:
        parts.append("<p>Every open candidate has a hiring manager.</p>")

    parts.append(f"<h2>Data issues ({len(result.issues)})</h2>")
    if result.issues:
        parts.append('<p class="muted">Line = the line in the exported file (line 1 is the header). '
                     "The same list is in issues.csv.</p>")
        parts.append(_html_table(
            ["Line", "Reason", "What the tool did", "Candidate", "Job", "Status", "Status date"],
            [[i.line, i.reason, i.outcome, i.values.get("name", ""), i.values.get("job", ""),
              i.values.get("status", ""), i.values.get("status_date", "")] for i in result.issues]))
    else:
        parts.append("<p>None.</p>")

    page = (f'<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>Stuck candidates {_h(as_of)}</title><style>{STYLE}</style></head>"
            f"<body>{''.join(parts)}</body></html>\n")
    path.write_text(page, encoding="utf-8")
    return path
