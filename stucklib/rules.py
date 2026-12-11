"""Decide who is stuck: merge duplicates, settle conflicts, apply the status rules, group by hiring manager.

Every data row ends in exactly one group: stuck, not_stuck, closed, or flagged (left out, see issues).
"""

from dataclasses import dataclass, field
from datetime import date

from stucklib.parse import Issue, clean

STUCK, NOT_STUCK, CLOSED = "stuck", "not_stuck", "closed"
DAYS_UNKNOWN = "days unknown, check the date"
CHECK_STATUS = "check the status"


class AccountingError(Exception):
    """The counts do not add up to the rows read. A bug: never expected."""


@dataclass
class Entry:
    row: object
    category: str
    days: object  # int, or None when the status date is blank
    why: str
    action: str
    threshold: int = 0  # days allowed in this status before stuck


@dataclass
class Result:
    as_of: date
    entries: list = field(default_factory=list)
    issues: list = field(default_factory=list)
    counts: dict = field(default_factory=dict)
    managers: list = field(default_factory=list)
    by_manager: dict = field(default_factory=dict)   # manager -> stuck entries
    no_manager: list = field(default_factory=list)   # every open entry with no hiring manager
    unknown_columns: list = field(default_factory=list)
    notes: list = field(default_factory=list)
    threshold_days: int = 7


def classify(row, config, as_of):
    status = config.status(row.status) if not row.status_problem else None
    if status is None:
        # Unknown or blank status: always listed, so someone fixes it in the system.
        why = f"Status '{row.status}' is not a known status" if row.status else "No status"
        days = _days(row, as_of)
        why = f"{why} ({CHECK_STATUS}{'; ' + DAYS_UNKNOWN if days is None else ''})"
        return Entry(row, STUCK, days, why, "Check the status in the system", config.threshold_days)
    if status.closed:
        return Entry(row, CLOSED, _days(row, as_of), "", "")
    action = status.action.replace("{score}", row.score or "not recorded")
    days = _days(row, as_of)
    if days is None:
        return Entry(row, STUCK, None, f"{status.why} ({DAYS_UNKNOWN})", action, status.threshold_days)
    category = STUCK if days > status.threshold_days else NOT_STUCK
    return Entry(row, category, days, status.why, action, status.threshold_days)


def evaluate(parsed, config, as_of):
    result = Result(as_of=as_of, unknown_columns=list(parsed.unknown_columns), notes=list(parsed.notes),
                    threshold_days=config.threshold_days)
    issues = list(parsed.issues)
    kept = _merge_duplicates(parsed.rows, config, issues)
    result.entries = [classify(row, config, as_of) for row in kept]

    managers = {}
    for entry in result.entries:
        if entry.category == CLOSED:
            continue
        if not entry.row.manager:
            result.no_manager.append(entry)
            issues.append(_warning(entry, "no hiring manager", "On the No hiring manager list"))
        where = f"On {entry.row.manager}'s list" if entry.row.manager else "On the No hiring manager list"
        if entry.row.status_problem:
            issues.append(_warning(entry, entry.row.status_problem, f"{where}, marked '{CHECK_STATUS}'"))
        if entry.days is None:
            reason = entry.row.date_problem or "no status date"
            issues.append(_warning(entry, reason, f"{where}, marked '{DAYS_UNKNOWN}'"))

    for entry in result.entries:
        if entry.row.manager:
            name = managers.setdefault(clean(entry.row.manager).casefold(), clean(entry.row.manager))
            result.by_manager.setdefault(name, [])
            if entry.category == STUCK:
                result.by_manager[name].append(entry)
    result.managers = sorted(result.by_manager, key=str.casefold)
    for name in result.by_manager:
        result.by_manager[name].sort(key=_most_days_first)
    result.no_manager.sort(key=lambda e: (e.category != STUCK, *_most_days_first(e)))

    result.issues = sorted(issues, key=lambda i: (i.line, not i.left_out))
    counts = {"rows": parsed.data_rows, STUCK: 0, NOT_STUCK: 0, CLOSED: 0,
              "flagged": sum(1 for i in result.issues if i.left_out)}
    for entry in result.entries:
        counts[entry.category] += 1
    if counts[STUCK] + counts[NOT_STUCK] + counts[CLOSED] + counts["flagged"] != counts["rows"]:
        raise AccountingError(f"Counts do not add up: {counts}")
    result.counts = counts
    return result


def _days(row, as_of):
    return None if row.status_date is None else (as_of - row.status_date).days


def _most_days_first(entry):
    return (entry.days is None, -(entry.days or 0), entry.row.name.casefold())


def _warning(entry, reason, outcome):
    return Issue(line=entry.row.line, reason=reason, outcome=outcome, values=entry.row.values, left_out=False)


def _person(row):
    email = row.email.strip().casefold()
    return ("email", email) if email else ("name", clean(row.name).casefold())


def _merge_duplicates(rows, config, issues):
    first_seen = {}
    unique = []
    for row in rows:
        first = first_seen.get(row.known or row.raw)
        if first is None:
            first_seen[row.known or row.raw] = row
            unique.append(row)
            continue
        if row.raw == first.raw:
            reason = f"exact duplicate of line {first.line}"
        else:
            reason = f"duplicate of line {first.line} (differs only in columns the tool ignores)"
        issues.append(Issue(line=row.line, reason=reason, outcome="Counted once (merged)", values=row.values))

    groups = {}
    for row in unique:
        groups.setdefault((_person(row), clean(row.job).casefold()), []).append(row)

    def newest(row):
        status = None if row.status_problem else config.status(row.status)
        return (row.status_date is not None, row.status_date or date.min, status.rank if status else -1, row.line)

    winners = set()
    for group in groups.values():
        winner = max(group, key=newest)
        winners.add(id(winner))
        for row in group:
            if row is winner:
                continue
            if row.status_date == winner.status_date:
                kept = "same date; furthest-along status kept"
            elif row.status_date is None:
                kept = "row with a date kept"
            else:
                kept = "latest status date kept"
            issues.append(Issue(
                line=row.line,
                reason=(f"conflicting status '{row.status}' ({row.date_text or 'no date'}) for the same "
                        f"candidate and job as line {winner.line} ('{winner.status}', "
                        f"{winner.date_text or 'no date'}); {kept}"),
                outcome=f"Left out; line {winner.line} used instead",
                values=row.values))
    return [row for row in unique if id(row) in winners]
