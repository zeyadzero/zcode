"""One rule, one place: a child that died is not a failed measurement.

smoke_4060 called bar.mode() on a bar class that has no mode(), the child died before its
first line, and the test read "no WIDE line" as eight failed checks - so a broken harness was
reported for months as a passing row, and later as a regression (found 16 Dec 16:22).

A test that spawns a child and then judges its output calls require_line()/require_lines()
before it judges anything. A missing line exits 2 with the child's stderr printed: the suite
counts that as HARNESS, never as a failure of the code under test.
"""
import sys


def harness_error(what, proc=None, extra=""):
    """Print why the harness could not measure, and leave with a code that is not a FAIL."""
    sys.stdout.flush()
    print("HARNESS ERROR: %s" % what)
    if proc is not None:
        print("  child exit: %s" % getattr(proc, "returncode", "?"))
        err = (getattr(proc, "stderr", "") or "").strip()
        if err:
            print("  child stderr:\n%s" % err[-1500:])
    if extra:
        print("  %s" % extra)
    sys.stdout.flush()
    sys.exit(2)


def require_line(stdout, proc, tag, what=""):
    """Return stdout only when the measurement line the test parses is actually in it."""
    if tag not in (stdout or ""):
        harness_error(what or ("the child printed no %r line" % tag), proc)
    return stdout


def require_lines(stdout, proc, tags, what=""):
    for t in tags:
        require_line(stdout, proc, t, what)
    return stdout

def app_text(pair, lang=None):
    """The app's own rendering of an 'EN | AR' pair, for a test that asserts on UI text.

    Six of the seven unrepeatable rows failed because the test kept a copy of the app's
    wording and the wording moved (row 400's audit, 16 Dec). A test compares against this,
    against the app's constant, or against the text of the widget it just built - never
    against a literal it typed itself. `test/lint_copied_ui_text.py` finds the copies that
    are still in the suite.
    """
    from zcode.i18n import T, apply_language, current_lang
    if lang is not None:
        return pair.split(" | ")[0 if lang == "en" else -1]
    return T(pair)
