"""Every external command gets a ceiling.

Row 305: the UI thread called external programs with no timeout, so a tool that
hung took the window with it. The rule from the owner (18:24): no external call
on the main thread without a timeout, and not on the critical path either.

Two classes are checked:
  * blocking calls  - subprocess.run / check_output / call / check_call must pass
                      timeout=. Without it the caller waits forever.
  * background ones - Popen does not block by itself, so the check looks for the
                      communicate()/wait() that follows it and asks the same
                      question of that.

Both families count: subprocess and Qt's QProcess. A QProcess started and read
through signals never blocks the UI thread; what blocks is a synchronous wait, so
each waitFor* must name its ceiling, and QProcess.execute (blocking, no ceiling
possible) is refused outright.

    python3 tools/check_subprocess_timeouts.py            # report
    python3 tools/check_subprocess_timeouts.py --strict   # exit 1 on any finding
"""
import ast
import glob
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(os.path.dirname(HERE), "src", "zcode")
BLOCKING = {"run", "check_output", "call", "check_call"}
MODULES = {"subprocess", "_sp", "sp"}


def calls(path):
    tree = ast.parse(io.open(path, encoding="utf-8", errors="replace").read())
    src = io.open(path, encoding="utf-8", errors="replace").read().split("\n")
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        f = node.func
        if not isinstance(f, ast.Attribute) or not isinstance(f.value, ast.Name):
            continue
        if f.value.id not in MODULES:
            continue
        yield node, f.attr, src[node.lineno - 1].strip()


def has_timeout(node):
    return any(k.arg == "timeout" for k in node.keywords)


QT_WAITS = {"waitForFinished", "waitForReadyRead", "waitForStarted", "waitForBytesWritten"}


def qt_waits(path):
    """Synchronous QProcess waits: each one must name how long it will wait."""
    tree = ast.parse(io.open(path, encoding="utf-8", errors="replace").read())
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        attr = node.func.attr
        if attr in QT_WAITS:
            if not node.args and not any(k.arg for k in node.keywords):
                out.append((node.lineno, "%s() with no ceiling" % attr))
        elif attr == "execute" and isinstance(node.func.value, ast.Name) \
                and node.func.value.id == "QProcess":
            # only Qt's static blocking call; a database cursor .execute() is not this
            out.append((node.lineno, "QProcess.execute() blocks with no ceiling"))
    return out


def main(argv):
    strict = "--strict" in argv
    blocking, background = [], []
    for path in sorted(glob.glob(os.path.join(SRC, "*.py"))):
        for node, attr, line in calls(path):
            # An exception is allowed only where it is written down next to the
            # call, with its reason: an interactive shell the user ends themselves.
            text = io.open(path, encoding="utf-8", errors="replace").read().split("\n")
            near = "\n".join(text[max(0, node.lineno - 3):node.lineno + 1])
            if "no-timeout:" in near:
                continue
            if attr in BLOCKING and not has_timeout(node):
                blocking.append("%s:%d %s() with no timeout"
                                % (os.path.basename(path), node.lineno, attr))
            elif attr == "Popen":
                text = io.open(path, encoding="utf-8", errors="replace").read()
                tail = text.split("\n")[node.lineno - 1: node.lineno + 12]
                joined = "\n".join(tail)
                if (".communicate(" in joined or ".wait(" in joined) and "timeout=" not in joined:
                    background.append("%s:%d Popen then communicate/wait with no timeout"
                                      % (os.path.basename(path), node.lineno))
    print("blocking calls with no timeout: %d" % len(blocking))
    for b in blocking:
        print("   " + b)
    print("background calls whose wait has no timeout: %d" % len(background))
    for b in background:
        print("   " + b)
    qt = []
    for path in sorted(glob.glob(os.path.join(SRC, "*.py"))):
        for line, why in qt_waits(path):
            qt.append("%s:%d %s" % (os.path.basename(path), line, why))
    print("QProcess synchronous waits with no ceiling: %d" % len(qt))
    for q in qt:
        print("   " + q)
    print("SUBPROCESS: %d blocking, %d background | QPROCESS: %d"
          % (len(blocking), len(background), len(qt)))
    return 1 if (strict and (blocking or background or qt)) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
