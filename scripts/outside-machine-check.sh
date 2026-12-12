#!/usr/bin/env bash
# Can someone outside our machines get the tool and run it? Run this on any Mac or Linux computer:
#
#   bash scripts/outside-machine-check.sh            # checks main
#   bash scripts/outside-machine-check.sh <branch|sha>
#
# It downloads the public ZIP with curl (no login, no git) into a fresh temp folder, unzips it, runs README
# step 3 exactly as written with plain python3, and passes only if the output has the exact counts line, out/
# has the five files, and the README still promises that command and that line. Exit 0 = pass, 1 = fail.
# EXPECTED can be set in the environment to check that a wrong line fails.
set -uo pipefail

REPO="jtfrancisco0121/discovered-stuck-candidates"
REF="${1:-main}"
STEP3="python3 stuck.py tests/fixtures/sample-export.csv --as-of 2026-11-30"
EXPECTED="${EXPECTED:-Counts: 47 rows = 24 stuck + 16 not stuck + 4 closed + 3 flagged (adds up)}"
FILES="stuck-dana-wu.eml stuck-mike-torres.eml stuck-no-hiring-manager.eml report.html issues.csv"

fail() { echo "FAIL: $*"; exit 1; }
now() { python3 -c 'import time; print(f"{time.time():.3f}")'; }

start=$(now)
work=$(mktemp -d)
cd "$work" || fail "cannot enter $work"
url="https://github.com/$REPO/archive/$REF.zip"
echo "Folder: $work"
echo "\$ curl -fsSL -o tool.zip $url"
curl -fsSL -o tool.zip "$url" || fail "could not download $url"
unzip -q tool.zip || fail "could not unzip tool.zip"
rm tool.zip
cd "$(find . -mindepth 1 -maxdepth 1 -type d | head -n 1)" || fail "no folder in the ZIP"
echo "\$ python3 --version"
python3 --version || fail "python3 not found"

echo "\$ $STEP3"
$STEP3 | tee ../output.txt
[ "${PIPESTATUS[0]}" -eq 0 ] || fail "README step 3 exited with an error"

grep -Fxq "$EXPECTED" ../output.txt || fail "expected this exact line in the output: $EXPECTED"
for f in $FILES; do
  [ -s "out/$f" ] || fail "out/$f is missing or empty"
done
echo "out/: $(ls out | tr '\n' ' ')"
grep -Fq "   $STEP3" README.md || fail "README step 3 no longer says: $STEP3"
grep -Fq "\`$EXPECTED\`" README.md || fail "README no longer promises: $EXPECTED"

echo "PASS: download to drafts in $(python3 -c "print(f'{$(now) - $start:.1f}')") s ($(uname -s), ref $REF)"
