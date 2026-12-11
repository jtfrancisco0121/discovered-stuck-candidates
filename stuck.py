#!/usr/bin/env python3
"""Turn the weekly applicant export into each hiring manager's stuck-candidates list.

Usage: python3 stuck.py <export.csv> [--as-of YYYY-MM-DD] [--out out/] [--config config.json]
"""

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

from stucklib.config import ConfigError, load_config
from stucklib.output import NO_MANAGER_FILE, format_counts, write_outputs
from stucklib.parse import ExportError, read_export
from stucklib.rules import STUCK, AccountingError, evaluate


def as_of_date(text):
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{text}' is not a date like 2026-11-30 (YYYY-MM-DD)") from None


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="stuck.py",
        description="Find stuck candidates in an applicant export and prepare one email draft per hiring manager.")
    parser.add_argument("export", help="the exported CSV file")
    parser.add_argument("--as-of", type=as_of_date, default=None, metavar="YYYY-MM-DD",
                        help="count days up to this date instead of today")
    parser.add_argument("--out", default="out", help="folder for the results (default: out)")
    parser.add_argument("--config", default=None, help="settings file (default: config.json next to this tool)")
    return parser.parse_args(argv)


def fail(message):
    print(f"Error: {message}", file=sys.stderr)
    return 2


def main(argv=None):
    args = parse_args(argv)
    as_of = args.as_of or date.today()
    export = Path(args.export)
    if not export.is_file():
        return fail(f"file not found: {export}")
    try:
        config = load_config(args.config)
        parsed = read_export(export, config, as_of)
        result = evaluate(parsed, config, as_of)
    except (ConfigError, ExportError) as exc:
        return fail(str(exc))
    except OSError as exc:
        return fail(f"could not read {export}: {exc.strerror or exc}")
    except AccountingError as exc:
        print(f"Internal error, please report it: {exc}", file=sys.stderr)
        return 3

    out = Path(args.out)
    try:
        write_outputs(result, out)
    except OSError as exc:
        return fail(f"could not write to {out}: {exc.strerror or exc}")

    print_summary(result, export, out)
    return 0


def print_summary(result, export, out):
    print(f"Stuck candidates as of {result.as_of.isoformat()} (file: {export.name})")
    if result.counts["rows"] == 0:
        print("The file has no candidate rows. Wrote an empty report.")
    for note in result.notes:
        print(f"  Note: {note}")
    if result.unknown_columns:
        print(f"  Note: ignored unknown column(s): {', '.join(result.unknown_columns)}")
    for manager in result.managers:
        stuck = len(result.by_manager[manager])
        print(f"  {manager}: {stuck} stuck" + ("" if stuck else " (no email needed)"))
    if result.no_manager:
        stuck = sum(1 for e in result.no_manager if e.category == STUCK)
        print(f"  No hiring manager: {len(result.no_manager)} open, {stuck} stuck -> {out / NO_MANAGER_FILE}")
    print(f"  Email drafts: {len(list(out.glob('stuck-*.eml')))} in {out}/")
    left_out = result.counts["flagged"]
    print(f"  Data issues: {len(result.issues)} ({left_out} rows left off the lists) -> {out / 'issues.csv'}")
    print(f"  Full report: {out / 'report.html'}")
    print(f"Counts: {format_counts(result)}")


if __name__ == "__main__":
    sys.exit(main())
