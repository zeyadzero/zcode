#!/bin/sh
# Run the whole test suite headless, one file at a time, and remember what ran.
#
# Zeyad's decision (9 Dec 00:18): the suite runs with QT_QPA_PLATFORM=offscreen from
# the runner, and the 143 test files that do not set the guard themselves are left
# alone. A file that still crashes under offscreen is the exception to fix, not the rule.
#
# Usage: sh tools/run_suite.sh [seconds]
#   seconds - how long to keep going (default 600). The log is appended and already
#   recorded files are skipped, so the next call resumes where this one stopped.
#   FILE_LIMIT=n in the environment raises the per-file cap (default 60s): the files
#   recorded as "hit the 60s limit" are long tests, not failures, and need this pass.
set -u
LOG=${SUITE_LOG:-/tmp/suite_offscreen.log}
BUDGET=${1:-600}
FILE_LIMIT=${FILE_LIMIT:-60}
export QT_QPA_PLATFORM=offscreen
cd "$(dirname "$0")/.." || exit 1
start=$(date +%s)
ran=0
for f in test/*.py; do
    name=$(basename "$f" .py)
    if grep -q "^$name rc=" "$LOG" 2>/dev/null; then
        continue
    fi
    now=$(date +%s)
    if [ $((now - start)) -ge "$BUDGET" ]; then
        echo "budget reached after $ran file(s); run again to continue"
        exit 0
    fi
    timeout "$FILE_LIMIT" python3 "$f" > /tmp/suite_one.out 2>&1
    rc=$?
    plat=offscreen
    # The offscreen platform has no OpenGL at all, so a file that opens a real
    # WebEngine view dies with "Failed to create OpenGL context" (rc 134). That is
    # the runner's limit, not the app's: retry that file once on the Xvfb display
    # and record which platform it needed. The platform has to be switched too: the
    # runner exports QT_QPA_PLATFORM=offscreen, so setting DISPLAY alone kept the file
    # on offscreen and a test that measures the screen size failed for the wrong reason.
    if [ "$rc" -eq 134 ] && grep -q "Failed to create OpenGL context" /tmp/suite_one.out; then
        QT_QPA_PLATFORM=xcb DISPLAY=:99 timeout "$FILE_LIMIT" python3 "$f" > /tmp/suite_one.out 2>&1
        rc=$?
        plat="display:99"
    fi
    line=$(grep -E "checks,|FAILS[: ]|^PASS:|: [0-9]+ +FAIL: [0-9]+| OK$|^OK$" /tmp/suite_one.out | tail -1)
    # A script that only works with command-line arguments is a tool, not a test:
    # record it as "args" so it is counted apart instead of looking like a failure.
    if [ "$rc" -ne 0 ] && grep -q "sys.argv\[1\]" "$f" && grep -q "IndexError: list index out of range" /tmp/suite_one.out; then
        echo "$name rc=args :: needs arguments, not a standalone test" >> "$LOG"
        ran=$((ran + 1))
        continue
    fi
    [ "$rc" -eq 124 ] && line="hit the ${FILE_LIMIT}s limit"
    echo "$name rc=$rc plat=$plat :: $line" >> "$LOG"
    ran=$((ran + 1))
done
echo "all files recorded in $LOG ($ran run this pass)"
