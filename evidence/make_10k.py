#!/usr/bin/env python3
"""Write a made-up 10,000-row applicant export in the same shape as tests/fixtures/sample-export.csv.

Usage: python3 evidence/make_10k.py [output.csv]   (default: evidence/10k/input.csv)

Standard library only. The random seed is fixed, so every run writes the same file.
"""

import csv
import random
import sys
from datetime import date, timedelta
from pathlib import Path

ROWS = 10_000
SEED = 20261130
HEADER = ["Candidate Name", "Email", "Job Title", "Hiring Manager", "Status", "Status Date", "Assessment Score"]

FIRST = ["Kai", "Lena", "Carla", "Hana", "Omar", "Rosa", "Liam", "Nora", "Ezra", "Maya", "Felix", "Iris", "Theo",
         "Uma", "Gwen", "Hugo", "Ada", "Sven", "Pia", "Cora", "Dov", "Nell", "Jonah", "Priya"]
LAST = ["Lopez", "Lee", "Nguyen", "Vance", "Quill", "Cho", "Field", "Bloom", "Ruiz", "Grant", "Lowe", "Marsh",
        "Reyes", "Hart", "Lane", "Kim", "Ott", "Lund", "Banks", "Kerr", "Yu", "Price", "Shah", "Stone"]
JOBS = ["Office Assistant", "HVAC Technician", "Customer Service Rep", "Electrician", "Plumber"]
# Same managers as the sample, plus two more. "" = no hiring manager (in the sample, every Electrician).
MANAGERS = ["Dana Wu", "Mike Torres", "Alex Reed", "Jo Park"]
STATUSES = [("New candidate", 20), ("Send Assessment", 20), ("Assessment Completed", 15),
            ("Interview Requested", 12), ("Interview Scheduled", 12), ("Offer Sent", 6), ("Rejected", 15)]
FIRST_DAY, LAST_DAY = date(2026, 10, 1), date(2026, 11, 30)


def format_date(day, rng):
    style = rng.randrange(3)
    if style == 0:
        return day.isoformat()                          # 2026-11-30
    if style == 1:
        return f"{day.day} {day.strftime('%b %Y')}"     # 30 Nov 2026
    return day.strftime("%m/%d/%Y")                     # 11/30/2026


def make_row(i, rng):
    first, last = rng.choice(FIRST), rng.choice(LAST)
    job = rng.choice(JOBS)
    manager = "" if job == "Electrician" else rng.choice(MANAGERS)
    status = rng.choices([s for s, _ in STATUSES], weights=[w for _, w in STATUSES])[0]
    span = (LAST_DAY - FIRST_DAY).days
    day = FIRST_DAY + timedelta(days=rng.randint(0, span))
    status_date = "" if rng.random() < 0.01 else format_date(day, rng)
    score = str(rng.randint(30, 100)) if status == "Assessment Completed" and rng.random() < 0.9 else ""
    email = f"{first}.{last}.{i:05d}@example.com".lower()
    return [f"{first} {last}", email, job, manager, status, status_date, score]


def main(argv):
    out = Path(argv[1] if len(argv) > 1 else "evidence/10k/input.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(HEADER)
        for i in range(1, ROWS + 1):
            writer.writerow(make_row(i, rng))
    print(f"Wrote {ROWS} rows to {out}")


if __name__ == "__main__":
    main(sys.argv)
