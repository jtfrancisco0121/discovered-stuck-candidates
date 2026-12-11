# What "stuck" means, and what "done" means

Written before the tool was built. The tool follows this page; if the two ever disagree, the page is right and the
tool has a bug.

## Who this is for

The office manager, who every Monday exports last week's applicants and emails each hiring manager the candidates
who are not moving. The tool does that sorting for her and prepares the emails. She still reads them and presses Send.

## "Today"

Days are counted up to the day the tool runs. To count up to another day (for example the day the file was
exported), run it with `--as-of 2026-11-30`.

"Days stuck" = today minus the candidate's Status Date, in whole days.

## When a candidate is stuck

A candidate is stuck when they have been in the same open status for **more than 7 days** (8 days or more).
At exactly 7 days they are not stuck yet.

| Status | What it means when it is stuck | Suggested next action |
|---|---|---|
| New candidate | Nobody has reviewed them | Send the assessment, or reject |
| Send Assessment | They have not finished the assessment | Send a reminder, or close |
| Assessment Completed | They finished the assessment but nobody called | Call them (the email shows their score) |
| Interview Requested | Invited to interview, but never booked | Call to book a time |
| Interview Scheduled | The interview has probably happened, but no outcome was recorded | Record the outcome |
| Offer Sent | No answer to the offer | Follow up |
| Rejected | Closed: never stuck | (none) |

The statuses, the 7 days, the wording above and the column names are all in one settings file (`config.json`), so
they can be changed for another customer without touching the code.

## Messy data: what the tool does

| What is in the file | What the tool does |
|---|---|
| No hiring manager | The candidate goes on a separate "No hiring manager" list for the office manager, with every open candidate who has no manager (stuck or not), so nobody is lost. |
| No status date | The candidate stays on the list, marked "days unknown, check the date". Never dropped. |
| A date the tool cannot read | The candidate stays on the list, marked "days unknown, check the date", and the date is listed under data issues with the line number. Never dropped. |
| A date after "today" | Same as a date it cannot read (probably a typo): stays on the list, marked "check the date". |
| A status the tool does not know, or no status | The candidate stays on the manager's list whatever the days, marked "check the status", with the next action "Check the status in the system". Listed under data issues. |
| The same row twice, exactly | Counted once; the extra copy is listed under data issues. |
| The same row twice, differing only in columns the tool ignores | Also a duplicate: counted once, the extra copy listed as "differs only in columns the tool ignores". |
| A row with more values than the header (often a comma inside a name) | Left off the lists. The data issue shows the row as written, not values shifted into the wrong columns. |
| The same person and job twice, with different statuses | The row with the latest status date is used; the others are listed under data issues. On the same date, the status furthest along wins. |
| The same person on two jobs | Two separate entries, one per job. |
| "The same person" | Same email (ignoring capitals and spaces); same name when the email is blank. |
| Dates | `2026-11-30`, `2026/11/30`, `30 Nov 2026`, `Nov 30, 2026` and `11/30/2026`. Slash dates are read US style (month first); a date like `30/11/2026`, where the first number is over 12, can only be day first and is read that way. |
| Columns in another order, or with other capitals or spacing | Matched by name, so it does not matter. Known other names (e.g. "Name" for "Candidate Name") are in the settings file. |
| An extra column the tool does not know | Ignored, and mentioned in the report. |
| A required column missing | The tool stops with a plain message naming the column. Nothing is written. |
| An empty file (or only the header row) | The tool says so, writes an empty report, and finishes normally. |
| 10,000 rows or more | Handled in a few seconds. |

**Nothing is lost silently.** Every row in the file ends up in exactly one of four groups: stuck, not stuck,
closed (rejected), or flagged (left off the lists: only blank rows, duplicates, rows with no name and no email,
and rows with more values than the header). The tool prints the four counts at the end and checks that they add up
to the number of rows in the file.

## What comes out

In the output folder (`out/` unless you choose another):

- One email draft (`.eml`) per hiring manager with at least one stuck candidate. It opens in Outlook, Apple Mail or
  Thunderbird with the "To" left blank: add the address, read it, send. One short block per candidate: name and job,
  then status, why stuck, days stuck, next action. No line is longer than 78 characters, so it reads on a phone.
- `stuck-no-hiring-manager.eml`: the "No hiring manager" list, addressed to the office manager.
- `report.html`: everything on one page, for the office manager: the counts, every manager's list (including managers
  with nothing stuck), the "No hiring manager" list, and every data issue.
- `issues.csv`: every row that could not be handled cleanly, with its line number in the original file, the reason,
  and what the tool did with it. Opens in Excel.

## Done means

- Each rule above is checked by an automated test, on both the clean sample and deliberately messy files, and
  `pytest -q` passes.
- On the sample file, each manager's email lists exactly the stuck candidates this page says it should.
- The counts add up to the number of rows in the file, for every test file, including a 10,000-row one.
- Someone who has not seen the tool can run it on their own machine from the README in under 10 minutes.

## Questions we would ask the customer (and what we assumed until they answer)

1. **What is "today"?** The day the tool runs, or the day of the export? *Assumed: the day it runs; `--as-of` for
   any other day.*
2. **Is 7 days right for every status?** For example, an offer may deserve a follow-up after 3 days, a new candidate
   after 2. *Assumed: 7 days for all; each status can get its own number in the settings file.*
3. **Who should get candidates with no hiring manager** (in the sample, every Electrician)? Is there an owner for
   that job? *Assumed: the office manager, as a separate list.*
4. **When the same person has two rows for the same job with different statuses, which is current?** *Assumed: the
   latest status date.*
5. **Is "Assessment Completed" the "finished the assessment but nobody called" state, and "Interview Requested" the
   "invited but never booked" state?** *Assumed: yes.*
6. **Is the export one week of applicants, or everyone still open?** The sample covers three weeks. *Assumed: treat
   every row as current, whatever its date.*
7. **Is 11/12/2026 the 12th of November (US) or the 11th of December?** *Assumed: US, month first.*
8. **Who sends the emails?** *Assumed: the office manager, after reading them. The tool never sends anything.*
9. **Should candidates with a missing status date go to the manager, or be fixed first?** *Assumed: they go to the
   manager, marked "days unknown, check the date".*
