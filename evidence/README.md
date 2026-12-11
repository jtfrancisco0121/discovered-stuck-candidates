# Evidence: four runs of stuck.py

Four test runs: the sample, a deliberately messy file, an empty file and a 10,000-row file. In every run each
row was accounted for and the counts added up.

Each folder holds one run. Every command was run from the repository root, with `--as-of 2026-11-30` so the day
counts do not depend on when it is re-run. Each folder has:

- `terminal.txt`: the exact command, everything it printed, and the exit code.
- `report.html` and `issues.csv`: as written by the tool.
- One hiring manager's `.eml` draft and `stuck-no-hiring-manager.eml`, where the run produced them. The tool writes
  one draft per manager; only one is kept here. The `Date:` header in each draft is the time of the run.

| Run | Input | Counts line |
|---|---|---|
| [sample](sample/) | `tests/fixtures/sample-export.csv` | `47 rows = 24 stuck + 16 not stuck + 4 closed + 3 flagged (adds up)` |
| [messy](messy/) | `messy/input.csv` (made up for this) | `32 rows = 11 stuck + 5 not stuck + 1 closed + 15 flagged (adds up)` |
| [empty](empty/) | `empty/input.csv` (0 bytes) | `0 rows = 0 stuck + 0 not stuck + 0 closed + 0 flagged (adds up)` |
| [10k](10k/) | `10k/input.csv` (from `make_10k.py`) | `10000 rows = 7405 stuck + 1067 not stuck + 1528 closed + 0 flagged (adds up)` |

All four runs ended with exit code 0.

## sample

```
.venv/bin/python stuck.py tests/fixtures/sample-export.csv --as-of 2026-11-30 --out evidence/sample
```

The input is the sample that ships with the tool, `tests/fixtures/sample-export.csv` (not copied here).

```
Counts: 47 rows = 24 stuck + 16 not stuck + 4 closed + 3 flagged (adds up)
```

- Dana Wu: 12 stuck, Mike Torres: 6 stuck, No hiring manager: 10 open, 6 stuck (all Electricians).
- Kept: `stuck-dana-wu.eml` (12 candidates) and `stuck-no-hiring-manager.eml`. `report.png` is a full-page
  screenshot of `report.html`.
- 18 data issues; 3 rows were left off the lists (from `issues.csv`):
  - line 6: `conflicting status 'Interview Scheduled' (2026-11-17) for the same candidate and job as line 48
    ('New candidate', 2026-11-28); the latest status date was kept`
  - line 25: `conflicting status 'Offer Sent' (24 Nov 2026) for the same candidate and job as line 24
    ('New candidate', 30 Nov 2026); the latest status date was kept`
  - line 47: `exact duplicate of line 5`
- The other 15 issues are warnings only (the row is still on a list): 10 `no hiring manager` and 5 `no status date`
  (line 45, Eli Kim, has both).

## messy

```
.venv/bin/python stuck.py evidence/messy/input.csv --as-of 2026-11-30 --out evidence/messy
```

```
Counts: 32 rows = 11 stuck + 5 not stuck + 1 closed + 15 flagged (adds up)
```

`messy/input.csv` is made up (example.com addresses only). It has 32 data rows and:

- Columns in a different order, under other accepted names: `Last Updated, Applicant, Stage, Position, Manager,
  Email Address, Score`.
- Two unknown columns, `Recruiter Notes` and `Source`. The tool printed
  `Note: ignored unknown column(s): Recruiter Notes, Source` and listed both at the top of `issues.csv`.
- Every date format the tool accepts: `2026-11-02`, `18 Nov 2026`, `3 November 2026`, `11/26/2026`, `11/1/2026`.
- Formats it rejects: `2026/11/15`, `30/11/2026` (day first), `Nov 20, 2026`, and an impossible date `2026-02-30`.
- Blank status date (lines 6, 18, 32), blank hiring manager (lines 14, 16, 32), blank job (line 15), blank score
  (line 6), blank name with an email (line 27), blank name and email (line 25), blank status (line 26), and a fully
  blank row (line 29).
- Exact duplicates (line 17 = line 2, line 18 = line 6) and the same candidate with conflicting rows (lines 3/19,
  5/20, 22/23).
- The same person on two jobs (Maya Ruiz, lines 8 and 21), the manager spelled `tom  becker` (line 4), the status
  spelled ` interview  SCHEDULED ` (line 28) and `New` (line 5), and an email with capitals and spaces (line 19).

Results: Sara Lind 5 stuck, Tom Becker 4 stuck, No hiring manager 3 open, 2 stuck. Kept: `stuck-sara-lind.eml` and
`stuck-no-hiring-manager.eml`; `report.png` is a full-page screenshot of `report.html`.

The 15 rows left off the lists, quoted from `issues.csv`:

| Line | Reason |
|---|---|
| 3 | conflicting status 'Send Assessment' (18 Nov 2026) for the same candidate and job as line 19 ('Interview Requested', 2026-11-25); the latest status date was kept |
| 5 | conflicting status 'New candidate' (3 November 2026) for the same candidate and job as line 20 ('Send Assessment', 2026-11-03); the latest status date was kept |
| 10 | unreadable date '2026/11/15'; expected e.g. 2026-11-30, 30 Nov 2026 or 11/30/2026 |
| 11 | unreadable date '30/11/2026'; expected e.g. 2026-11-30, 30 Nov 2026 or 11/30/2026 |
| 12 | unreadable date 'Nov 20, 2026'; expected e.g. 2026-11-30, 30 Nov 2026 or 11/30/2026 |
| 13 | status date 2026-12-05 is after today (2026-11-30) |
| 17 | exact duplicate of line 2 |
| 18 | exact duplicate of line 6 |
| 22 | conflicting status 'Offer Sent' (2026-11-05) for the same candidate and job as line 23 ('Offer Sent', 2026-11-05); the latest status date was kept |
| 24 | unknown status 'On Hold' (not in the settings file) |
| 25 | no candidate name or email |
| 26 | no status |
| 29 | blank row |
| 30 | row has more values (10) than the header has columns (9); maybe a comma inside a name |
| 33 | unreadable date '2026-02-30'; expected e.g. 2026-11-30, 30 Nov 2026 or 11/30/2026 |

Warnings only (the row stays on a list): line 6 `no status date` (on Tom Becker's list, "days unknown"), lines 14
and 16 `no hiring manager`, line 32 both `no hiring manager` and `no status date`.

The tool prints "Data issues: 20" for these 15 + 5 rows. `issues.csv` has 22 rows: those 20 plus the 2 unknown
columns noted at the top.

Other things the run shows:

- Line 15 (blank job) is on Sara Lind's list as `Hugo Lane, (no job title)`; a blank job is not listed as a data
  issue.
- Line 27 (blank name) is listed under its email, `zed.ash@example.com`.
- Line 6 (blank score, Assessment Completed) gets `Call them (score: not recorded)`.
- Line 7 is exactly 7 days old and is not stuck; line 8 is 8 days old and is stuck (Maya Ruiz, 8 days).
- Line 4 (`tom  becker`) is counted under Tom Becker, not as a separate manager.
- Line 19 (` OMAR.VANCE@example.com `, job `plumber`) is matched to line 3 and wins on the later date.
- Line 20 wins over line 5 on the same date because Send Assessment is further along than New candidate. The
  reason text still says "the latest status date was kept".
- Lines 22 and 23 differ only in the ignored `Source` column. They are reported as a "conflicting status", although
  status and date are the same; one is counted, as for an exact duplicate.
- Line 30 has an unquoted comma in the name (`Lou, Bea`), so its values in `issues.csv` are shifted one column to
  the right (name `Lou`, status `Bea`). The reason says so.

## empty

```
.venv/bin/python stuck.py evidence/empty/input.csv --as-of 2026-11-30 --out evidence/empty
```

```
Counts: 0 rows = 0 stuck + 0 not stuck + 0 closed + 0 flagged (adds up)
```

`empty/input.csv` is 0 bytes. The tool printed `The file has no candidate rows. Wrote an empty report.`, wrote no
email drafts, a `report.html` that says "The file has no candidate rows. Nothing to send.", and an `issues.csv`
with only the header row. Exit code 0.

A file with only the header row (`empty/header-only.csv`, the sample's header) behaves the same: same messages and
counts line (`empty/terminal-header-only.txt`), and byte-for-byte the same `report.html` and `issues.csv`. That run
was made first into the same folder; the files kept here are from the 0-byte run. (A header-only file whose header
lacks a required column stops with the "no 'Status' column" style error instead, as the top-level README says.)

## 10k

```
time .venv/bin/python stuck.py evidence/10k/input.csv --as-of 2026-11-30 --out evidence/10k
```

```
Counts: 10000 rows = 7405 stuck + 1067 not stuck + 1528 closed + 0 flagged (adds up)
```

Timing (from `10k/terminal.txt`, one run on the machine that made this folder). It took under a second:

```
real	0.299s
user	0.279s
sys	0.012s
```

`10k/input.csv` is made by `make_10k.py` (standard library, fixed seed, same file every time; 895,912 bytes):

```
python3 evidence/make_10k.py
```

It has the sample's columns, statuses and date formats, the sample's managers Dana Wu and Mike Torres plus Alex Reed
and Jo Park, every Electrician with no hiring manager (as in the sample), and 82 rows with a blank status date
(a 1% chance per row). Every email is unique, so there are no duplicates and nothing is flagged.

- Alex Reed 1480 stuck, Dana Wu 1469, Jo Park 1496, Mike Torres 1510; No hiring manager 1659 open, 1450 stuck.
- 1729 data issues, all warnings: 1659 `no hiring manager` and 70 `no status date` (the other 12 blank-date rows
  are Rejected, so closed).
- Kept: `stuck-dana-wu.eml` (1469 candidates) and `stuck-no-hiring-manager.eml`. `report.html` is 1,526,642 bytes.
