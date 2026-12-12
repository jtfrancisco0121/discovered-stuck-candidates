# Stuck candidates

Get it:

- Repository: https://github.com/jtfrancisco0121/discovered-stuck-candidates
- Download (the ZIP is attached to the latest release): https://github.com/jtfrancisco0121/discovered-stuck-candidates/releases/latest

To check that it works from a clean computer (Mac or Linux), run `bash scripts/outside-machine-check.sh` from the
tool's folder. It downloads the public ZIP into a new temp folder with no login, runs step 3 below and says PASS or
FAIL, with the time it took.

Turns the weekly applicant export into one "stuck candidates" email draft per hiring manager, ready to send.

Each draft has one short block per candidate: who they are and which job, then their status, why they are stuck, how
many days, and the suggested next action. What "stuck" means, and how messy data is handled, is written down in
[DEFINITION.md](DEFINITION.md).

## Run it (under 10 minutes)

You need Python 3.9 or newer (the `python3` that ships with macOS is 3.9 and works). Nothing else to install.
On Windows, use `py` instead of `python3` in every command below.

1. Open Terminal: press Cmd+Space, type `Terminal`, press Enter. Then check Python:

   ```
   python3 --version
   ```

   You should see `Python 3.9` or higher. On a new Mac, a box may ask to install the "command line developer
   tools" instead: click Install, wait for it to finish (it can take several minutes), then run the command again.
   If Python is still missing, install it from https://www.python.org/downloads/ (on Windows, tick "Add Python to
   PATH").

2. Get the tool: on the repository page, click the green "Code" button, then "Download ZIP". Double-click the ZIP in
   Downloads to unzip it. In Terminal, type `cd ` (with a space after it), drag the unzipped folder from Finder into
   the Terminal window, and press Enter. (Or `git clone` the repository and `cd` into it.)

3. Try it on the sample file that comes with the tool:

   ```
   python3 stuck.py tests/fixtures/sample-export.csv --as-of 2026-11-30
   ```

   The last line should read `Counts: 47 rows = 24 stuck + 16 not stuck + 4 closed + 3 flagged (adds up)`.

4. Now your own file. Export last week's applicants to a CSV file. In Terminal, type `python3 stuck.py ` (with a
   space at the end), drag the CSV file from Finder into the Terminal window, and press Enter. Dragging fills in
   the file's location for you. If you type it instead and the name has spaces, put it in quotes:

   ```
   python3 stuck.py "/Users/you/Downloads/Applicants Export.csv"
   ```

   Days are counted up to today. To count up to another day, for example the day of the export, add
   `--as-of 2026-11-30`.

5. Open the results:

   ```
   open out
   ```

   (On Windows: `start out`.) The `out` folder is inside the tool's folder and holds:

   - `stuck-<manager>.eml`: one email draft per hiring manager who has stuck candidates. Double-click to open it in
     Outlook, Apple Mail or Thunderbird, fill in the "To" address, read it, send. If Apple Mail shows it as a message
     you cannot edit, choose Message > Send Again to turn it into an editable draft.
   - `stuck-no-hiring-manager.eml`: candidates with no hiring manager in the export, for you to assign or forward.
   - `report.html`: everything on one page (counts, every manager, data issues). Opens in any browser.
   - `issues.csv`: every row that could not be handled cleanly, with its line number in the export and the reason.
     Opens in Excel.

   Each run replaces the drafts from the last run.

The last line in the terminal always shows the counts. Every row in the file is in exactly one of those groups, so
nothing is lost without you being told.

## Options

| Option | What it does |
|---|---|
| `--as-of 2026-11-30` | Count days up to this date instead of today (for example, the day of the export). |
| `--out folder` | Write the results to another folder (default: `out`). Old drafts in that folder are replaced. |
| `--config my-settings.json` | Use other settings (see below). |

## Changing the rules

All the rules live in [config.json](config.json), not in the code:

- `threshold_days`: how many days in one status before a candidate is stuck (7). A status can have its own
  `threshold_days`.
- `statuses`: each status name, its other spellings (`aliases`), the "why stuck" text and the next action.
  `"closed": true` means never stuck (Rejected). `{score}` in an action is replaced by the assessment score.
- `columns`: the accepted names for each column. Capitals, spaces and punctuation are ignored.
- `date_formats`: the date formats the export may use.

To change only a few settings, make a small file with just those keys, for example `{"threshold_days": 5}`, and run
with `--config my-settings.json`. Everything else keeps the default.

## If something goes wrong

The tool never sends anything. If it cannot read the file it says why, in plain words, and writes nothing:

- `Error: The file has no 'Status' column ...`: the export is missing a column, or it has a name the tool does not
  know. The message lists the columns it found; add the new name to `aliases` in `config.json`.
- `Error: file not found`: check the path to the export.

## Tests (for developers)

The tests check every rule in DEFINITION.md on the sample, on deliberately messy files, and on a generated
12,000-row file.

```
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt      # Windows: .venv\Scripts\pip install -r requirements-dev.txt
.venv/bin/pytest -q                                # Windows: .venv\Scripts\pytest -q
```

The tool itself uses only the Python standard library; pytest is needed only to run the tests.

The tests must pass on Python 3.9 as well as newer versions. To check with the Python that ships with macOS:

```
/usr/bin/python3 -m venv .venv39
.venv39/bin/pip install -r requirements-dev.txt
.venv39/bin/pytest -q
```

## How it is built

| File | What it does |
|---|---|
| `stuck.py` | The command: reads the options, runs the steps below, prints the summary. |
| `stucklib/config.py` | Loads `config.json` (and an optional settings file on top). |
| `stucklib/parse.py` | Reads the CSV: matches columns by name, reads dates, sets aside rows it cannot use. |
| `stucklib/rules.py` | Merges duplicates, settles conflicts, decides who is stuck, groups by hiring manager, checks the counts. |
| `stucklib/output.py` | Writes the email drafts, `report.html` and `issues.csv`. |
| `tests/` | The tests, the sample export and a messy example (all made-up data). |
