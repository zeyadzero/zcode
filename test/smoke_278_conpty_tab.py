"""Row 278: a terminal tab on Windows must show what the shell answers.

The window opened on the runner and the tab's title named a process, but the
screen inside the tab was black - no prompt, no line. A title is not a working
terminal, so this asks the only question that settles it: type a command into the
tab and read the reply off the view.

Runs on windows-latest with PyQt5 and pywinpty installed; offscreen, so no
desktop is needed. On Linux it skips, because there the tab is a real pty and
test/audit_j_terminal_resize.py already drives it.
"""
import os
import sys
import tempfile
import time

if os.name != "nt":
    print("SKIP: this is the Windows tab check")
    sys.exit(0)

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv[:1])
from zcode.terminal import PtyTerminal  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


def text(t):
    v = t.view
    for attr in ("toPlainText", "text"):
        if hasattr(v, attr):
            return getattr(v, attr)()
    return ""


def wait_for(t, needle, seconds=25):
    end = time.time() + seconds
    seen = ""
    while time.time() < end:
        app.processEvents()
        time.sleep(0.1)
        seen = " ".join(text(t).split())
        if needle in seen:
            return seen
    return seen


tmp = tempfile.mkdtemp(prefix="zctab-")
tab = None
try:
    tab = PtyTerminal(cwd=tmp)
    tab.resize(120, 40)
    tab.show()
    app.processEvents()
    # The tab starts its shell after showEvent's settle timer (measured 0.18s locally),
    # so waiting is removing a race, not forgiving a failure: if it is still None after
    # five seconds the test fails with the reason, as before (owner, 20 Dec 05:10).
    deadline = time.time() + 5.0
    while time.time() < deadline and tab._conpty is None:
        app.processEvents()
        time.sleep(0.05)
    if tab._conpty is None:
        # "conpty is None" is the result, not the reason: the app writes the reason
        # into the view, so read it back instead of guessing (owner, 20 Dec 05:04)
        said = " ".join(text(tab).split())
        print("DIAGNOSIS: the tab never got a ConPTY backend after 5s")
        print("DIAGNOSIS: what the tab says:", repr(said[-400:]) or "(empty)")
        print("DIAGNOSIS: argv it tried:", getattr(tab, "_last_argv_env", (None,))[0])
        print("DIAGNOSIS: pending spawn:", getattr(tab, "_pending_conpty", None) is not None,
              "| view fitted:", getattr(tab.view, "_fitted", "?"), "| height:", tab.height())
        for _k in ("WT_SESSION", "TERM", "SHELL", "COMSPEC", "PATH"):
            _v = os.environ.get(_k)
            print("DIAGNOSIS: env %s = %r" % (_k, (_v[:120] + "...") if _v and len(_v) > 120 else _v))
        try:
            import winpty
            print("DIAGNOSIS: winpty", getattr(winpty, "__version__", "?"), "at", winpty.__file__)
        except Exception as _ex:
            print("DIAGNOSIS: winpty import failed:", type(_ex).__name__, _ex)
    check("the tab has a ConPTY backend on Windows", tab._conpty is not None,
          "conpty is None after 5s: the shell never spawned; see DIAGNOSIS above")
    time.sleep(2.0)
    app.processEvents()
    first = " ".join(text(tab).split())
    check("the tab shows something before anything is typed", bool(first), repr(first[:120]))
    tab.write(b"echo ZCODE-TAB-OK\r\n")
    seen = wait_for(tab, "ZCODE-TAB-OK")
    check("a command typed in the tab comes back on the screen", "ZCODE-TAB-OK" in seen,
          repr(seen[-200:]))
finally:
    if tab is not None:
        try:
            tab.shutdown()
        except Exception:
            pass

print("")
print("checks: %d, failed: %d" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
