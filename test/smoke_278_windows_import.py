"""Row 278: on Windows there is no pty, fcntl or termios, and the app must still load.

The frozen Windows exe died before it drew a window:
    File "zcode/terminal.py", line 4, in <module>
    File "pty.py", line 12, in <module>
    File "tty.py", line 5, in <module>
    ModuleNotFoundError: No module named 'termios'
so this test blocks those three modules the way Windows lacks them, and then
imports the module that crashed and the one that pulls it in. The old file fails
at the first import; the fixed one loads and says which backend it has.
"""
import importlib
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

BLOCKED = ("pty", "fcntl", "termios")
fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


class _NoPosix:
    """A finder that makes the POSIX-only modules absent, like on Windows."""

    def find_spec(self, name, path=None, target=None):
        if name in BLOCKED:
            raise ImportError("no module named %r (this is what Windows looks like)" % name)
        return None


for _m in list(sys.modules):
    if _m == "zcode" or _m.startswith("zcode."):
        del sys.modules[_m]
finder = _NoPosix()
sys.meta_path.insert(0, finder)
try:
    term = importlib.import_module("zcode.terminal")
    check("zcode.terminal imports with no pty/fcntl/termios", True)
    check("and it knows it has no POSIX pty", getattr(term, "pty", "missing") is None,
          repr(getattr(term, "pty", "missing")))
    mw = importlib.import_module("zcode.mainwindow")
    check("zcode.mainwindow imports, which is what the exe could not do", mw is not None)
    check("the terminal class is still defined", hasattr(mw, "MainWindow"))
    # The Overview page reads os.uname() while the main window is being built, so
    # on Windows the missing call kept the window from appearing at all. Take the
    # two POSIX-only calls away and ask the page for its facts.
    import zcode.linuxpanel as lp
    real_uname = getattr(os, "uname", None)
    real_load = getattr(os, "getloadavg", None)
    if real_uname is not None:
        del os.uname
    if real_load is not None:
        del os.getloadavg
    try:
        facts = lp.overview_facts()
        check("the Overview page answers with no os.uname and no getloadavg",
              isinstance(facts, list) and len(facts) >= 5, repr(facts)[:120])
        # Windows has no /proc: os.listdir("/proc") raises FileNotFoundError, and
        # that happened inside MainWindow.__init__ too.
        real_listdir = os.listdir

        def _no_proc(path=".", *a, **k):
            if str(path) == "/proc":
                raise FileNotFoundError(2, "The system cannot find the path specified", path)
            return real_listdir(path, *a, **k)
        os.listdir = _no_proc
        try:
            procs = lp.read_processes()
            check("the processes page answers with no /proc",
                  procs == [], repr(procs)[:120])
        finally:
            os.listdir = real_listdir
    finally:
        if real_uname is not None:
            os.uname = real_uname
        if real_load is not None:
            os.getloadavg = real_load
finally:
    sys.meta_path.remove(finder)

for _m in list(sys.modules):
    if _m == "zcode" or _m.startswith("zcode."):
        del sys.modules[_m]
term2 = importlib.import_module("zcode.terminal")
check("on POSIX the pty module is still there, so Linux keeps its backend",
      getattr(term2, "pty", None) is not None)

print("")
print("checks: %d, failed: %d" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
