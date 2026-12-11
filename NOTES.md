# Notes: what next, and what other customers can reuse

## What I would build next

In order of the time it would save you:

1. **Run every Monday by itself.** Today you export a CSV and run the tool by hand. Next, it would read applicants
   straight from Discovered, so the drafts are waiting on Monday morning. That needs access to Discovered's data.
2. **Fill in the "To" line.** The export has no manager email addresses, so drafts open with "To" blank. A list of
   managers and addresses in the settings file would fix that.
3. **Show who was also stuck last week.** Each run starts fresh. Keeping last week's list would make repeats stand
   out.
4. **Settle the open questions** in DEFINITION.md (for example, should offers get a follow-up sooner than 7 days?).
   Most answers are a settings change, not a code change.

## What Discovered's other 200 customers can reuse

The same for every customer:

- Reading the export by column name, in any order. Extra columns are ignored.
- Deciding who is stuck from the settings file, not from rules in the code.
- Handling messy rows: a bad date or status stays on the list marked "check the date" or "check the status".
  Only blank rows, duplicates, rows with no name and no email, and rows broken by an extra comma are left out.
  Every problem is listed in issues.csv.
- The email drafts, report.html, and the check that every row is counted exactly once.

Different for each customer: the settings file, with their status names, "why stuck" and next-action text, days
before stuck (one number, or one per status), column names and date formats.

Still needs work:

- To change one status or one column name, a settings file must repeat the whole list.
- The tool knows seven columns, and the export must have a Hiring Manager column (blank managers are fine: they go
  on the "No hiring manager" list). Using any other column needs a code change.
- A blank job title is shown as "(no job title)" but not listed as a problem.
- The email wording is the same for everyone.
- There is no way yet to keep 200 settings files and run them all.

Test runs on the sample, a messy file, an empty file and a 10,000-row file are in evidence/.
