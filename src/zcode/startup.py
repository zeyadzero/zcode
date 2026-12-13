"""Where the first seconds of startup go, in a file.

Row 307: the Windows window answered nothing for 15 seconds on one run and was
fine on the next. The marks that name the phases live here rather than in
main.py because the frozen Windows build runs the entry file as __main__, not as
zcode.main: a relative import of main from a panel raised, was swallowed by the
guard, and the Windows artifact came back with six marks and none of the section
marks that were added to mainwindow and i18n. A module of its own cannot fail
that way.

A windowed build has no stderr, so every mark is a line in the file named by
ZCODE_STARTUP_LOG; with the variable unset this costs one getenv per mark.
"""
import os
import time

T0 = None


def mark(label):
    path = os.environ.get("ZCODE_STARTUP_LOG")
    if not path:
        return
    t = time.time()
    t0 = T0 if T0 is not None else t
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write("%.3f %s (+%.3fs)\n" % (t, label, t - t0))
    except Exception:
        pass
