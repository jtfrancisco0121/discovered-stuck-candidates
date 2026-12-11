"""Read the applicant export into clean rows, and list every row that cannot be used.

Each data row ends up either in `rows` (usable) or in `issues` (left out, with the reason and its line number).
A row with a date or status that someone can fix is kept, with the problem noted on the row.
"""

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from stucklib.config import normalize

FIELDS = ["name", "email", "job", "manager", "status", "status_date", "score"]
LABELS = {"name": "Candidate Name", "email": "Email", "job": "Job Title", "manager": "Hiring Manager",
          "status": "Status", "status_date": "Status Date", "score": "Assessment Score"}


class ExportError(Exception):
    """An export that cannot be read at all. The message is meant for the user."""


@dataclass
class Row:
    line: int
    name: str
    email: str
    job: str
    manager: str
    status: str          # the status name from the settings, e.g. "Offer Sent"; as written if unknown
    status_date: object  # datetime.date, or None when blank, unreadable or after today
    date_text: str
    score: str
    raw: tuple           # all original values, trimmed, including columns the tool ignores
    date_problem: str = ""    # e.g. "unreadable date '2026-02-30'": kept, marked "check the date"
    status_problem: str = ""  # e.g. "no status": kept, marked "check the status"
    known: tuple = ()         # the values of the columns the tool reads: used to spot duplicates

    @property
    def values(self):
        return {"name": self.name, "email": self.email, "job": self.job, "manager": self.manager,
                "status": self.status, "status_date": self.date_text, "score": self.score}


@dataclass
class Issue:
    line: int
    reason: str
    outcome: str
    values: dict
    left_out: bool = True  # False: the row is still on a list, this is only a warning


@dataclass
class ParseResult:
    rows: list = field(default_factory=list)
    issues: list = field(default_factory=list)
    data_rows: int = 0
    unknown_columns: list = field(default_factory=list)
    notes: list = field(default_factory=list)


def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def parse_date(text, formats):
    """A date from text in one of the formats; None when blank; ValueError when unreadable."""
    text = clean(text)
    if not text:
        return None
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unreadable date '{text}'")


def read_export(path, config, as_of):
    text, encoding_note = _read_text(Path(path))
    result = ParseResult()
    if encoding_note:
        result.notes.append(encoding_note)
    if not text.strip():
        return result

    reader = csv.reader(io.StringIO(text, newline=""))
    header = next(reader, None)
    if header is None:
        return result
    columns = _match_columns(header, config, result)

    previous_end = reader.line_num
    for record in reader:
        line = previous_end + 1
        previous_end = reader.line_num
        if not record:  # an empty line: not a data row
            continue
        result.data_rows += 1
        _read_row(record, line, len(header), columns, config, as_of, result)
    return result


def _read_text(path):
    data = path.read_bytes()
    try:
        return data.decode("utf-8-sig"), None
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace"), (
            "The file is not UTF-8; it was read with the Windows (cp1252) encoding. "
            "Check that accented names look right.")


def _match_columns(header, config, result):
    by_alias = {}
    for column in config.columns:
        for alias in column.aliases:
            by_alias.setdefault(normalize(alias), column.key)

    positions = {}
    for index, name in enumerate(header):
        key = by_alias.get(normalize(name))
        if key is None:
            if clean(name):
                result.unknown_columns.append(clean(name))
        elif key in positions:
            result.notes.append(
                f"Column '{clean(name)}' repeats '{clean(header[positions[key]])}'; the first one was used.")
        else:
            positions[key] = index

    missing = [c for c in config.columns if c.required and c.key not in positions]
    if missing:
        lines = [f"The file has no '{c.aliases[0]}' column "
                 f"(accepted names: {', '.join(c.aliases)})." for c in missing]
        found = ", ".join(clean(h) for h in header if clean(h)) or "(none)"
        lines.append(f"Columns found: {found}")
        lines.append("Fix the header row, or add the column's name to the settings file (config.json).")
        raise ExportError("\n".join(lines))
    return positions


def _read_row(record, line, width, columns, config, as_of, result):
    raw = tuple(clean(v) for v in record)
    values = {key: (raw[i] if i < len(raw) else "") for key, i in columns.items()}
    shown = {key: values.get(key, "") for key in FIELDS}

    def leave_out(reason, values=shown):
        result.issues.append(Issue(line=line, reason=reason, outcome="Left off all lists", values=values))

    if not any(raw):
        return leave_out("blank row")
    if len(record) > width:
        # The values are shifted, so showing them by column would mislead: show the row as written instead.
        return leave_out(f"row has more values ({len(record)}) than the header has columns ({width}); "
                         f"maybe a comma inside a name; the row as written: \"{','.join(record)}\"",
                         values={key: "" for key in FIELDS})
    if not shown["name"] and not shown["email"]:
        return leave_out("no candidate name or email")
    status = config.status(shown["status"]) if shown["status"] else None
    status_problem = ""
    if not shown["status"]:
        status_problem = "no status"
    elif status is None:
        status_problem = f"unknown status '{shown['status']}' (not in the settings file)"
    date_problem = ""
    try:
        status_date = parse_date(shown["status_date"], config.date_formats)
    except ValueError as exc:
        status_date, date_problem = None, f"{exc}; expected e.g. 2026-11-30, 30 Nov 2026 or 11/30/2026"
    if status_date is not None and status_date > as_of:
        status_date = None
        date_problem = f"status date {shown['status_date']} is after today ({as_of.isoformat()})"

    result.rows.append(Row(
        line=line,
        name=shown["name"] or shown["email"],
        email=shown["email"],
        job=shown["job"],
        manager=shown["manager"],
        status=status.name if status else shown["status"],
        status_date=status_date,
        date_text=shown["status_date"],
        score=shown["score"],
        raw=raw,
        date_problem=date_problem,
        status_problem=status_problem,
        known=tuple(shown[key] for key in FIELDS),
    ))
