"""Install a missing runtime dependency, on the user's approval (row 71 / R08).

Until now the panels printed "pip install X" and stopped there: the user had to
copy the line into a terminal himself. This module turns the same hint into a
plan that can be shown in the UI, and runs it as a child process whose output
streams back line by line so the panel can show what is happening.

Rules this module keeps:
  * nothing runs until the caller calls run() with a plan it showed the user;
  * apt plans are shown but never run: they need root, and an IDE must not ask
    for a root password on its own. run() returns the line and says so;
  * the pip plan uses this interpreter (sys.executable -m pip), so a package
    lands in the environment the app itself imports from.
"""
import importlib.util
import re
import subprocess
import sys

PIP_RE = re.compile(r"pip[0-9.]*\s+install\s+(?:--?[-\w]+\s+)*([-\w.\[\]=<>!]+)")
MOD_RE = re.compile(r"No module named '([\w.]+)'")
APT_RE = re.compile(r"apt(?:-get)?\s+install\s+(?:-y\s+)?([-\w.+]+)")


class Plan:
    """One install the UI can show, and run if the user approves."""

    def __init__(self, kind, package, command, needs_root=False, note=""):
        self.kind = kind
        self.package = package
        self.command = list(command)
        self.needs_root = needs_root
        self.note = note

    @property
    def text(self):
        return " ".join(self.command)

    def __repr__(self):
        return "Plan(%s, %s, %r)" % (self.kind, self.package, self.text)


def plan_pip(package, target=None):
    cmd = [sys.executable, "-m", "pip", "install"]
    if target:
        cmd += ["--target", target]
    cmd.append(package)
    return Plan("pip", package, cmd)


def plan_apt(package):
    return Plan("apt", package, ["sudo", "apt-get", "install", "-y", package],
                needs_root=True,
                note="apt needs root - run this line in a terminal yourself")


def plan_for(text):
    """Read an error message or a panel hint and return a Plan, or None.

    Accepts the two shapes the app actually produces: a ModuleNotFoundError
    traceback, and the "pip install X" / "apt-get install X" hint strings.
    """
    if not text:
        return None
    import os as _os
    if _os.environ.get("ZC_MUTATE_71") == "1":
        return None      # the state row 71 was about: real error text planned nothing
    m = APT_RE.search(text)
    if m:
        return plan_apt(m.group(1))
    m = PIP_RE.search(text)
    if m:
        return plan_pip(m.group(1))
    m = MOD_RE.search(text)
    if m:
        return plan_pip(m.group(1).split(".")[0])
    return None


def run(plan, on_line=None, timeout=900, target=None):
    """Run a pip plan, streaming each output line to on_line.

    Returns (returncode, tail). returncode is None when the plan was refused:
    apt plans are never run here, and the tail says what to run instead.
    """
    if plan is None:
        return None, "no install plan"
    if plan.needs_root:
        return None, plan.note + ": " + plan.text
    cmd = list(plan.command)
    if target:
        i = cmd.index("install") + 1
        cmd[i:i] = ["--target", target]
    tail = []
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, bufsize=1)
    except OSError as exc:
        return None, "could not start: %s" % exc
    try:
        for line in proc.stdout:
            line = line.rstrip("\n")
            tail.append(line)
            if len(tail) > 200:
                del tail[0]
            if on_line:
                on_line(line)
        rc = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        return None, "timed out after %ss" % timeout
    finally:
        try:
            proc.stdout.close()
        except Exception:
            pass
    return rc, "\n".join(tail[-20:])


def verify(package, target=None):
    """True when the top-level module of `package` can now be imported."""
    name = re.split(r"[\[=<>!]", package)[0].replace("-", "_")
    added = False
    if target and target not in sys.path:
        sys.path.insert(0, target)
        added = True
    try:
        importlib.invalidate_caches()
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False
    finally:
        if added:
            try:
                sys.path.remove(target)
            except ValueError:
                pass
