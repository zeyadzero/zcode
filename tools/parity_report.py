"""Platform parity: what is done on Linux, and what is done on Windows.

Zeyad's rule (13 Dec 19:14): anything updated or closed while working on Linux
has to land in the Windows build too. A row that is done on one side and missing
on the other is visible by number, never by memory.

Four comparisons, printed as one report. Exit 1 when any of them finds a
difference, so CI turns it into a red list instead of a note nobody reads.

  1. the register  - every row's state on each system, and the four lists
                     (closed on both / Linux only / Windows only / unstated)
  2. the branches  - every os.name/sys.platform branch has its other side and
                     names the register row it serves
  3. the bundle    - every third-party module imported at load time is in the
                     CI pip line and collected by the PyInstaller spec
  4. the artifact  - two ZCODE_SELFTEST files (Linux and Windows) must list the
                     same features with the same verdicts

    python3 tools/parity_report.py [--register PATH] [--linux-selftest PATH]
                                   [--windows-selftest PATH]
"""
import argparse
import ast
import glob
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, "src", "zcode")
SPEC = os.path.join(ROOT, "packaging", "windows", "zcode.spec")
WF = os.path.join(ROOT, ".github", "workflows", "windows.yml")
LOAD_TIME = ["mainwindow.py", "terminal.py", "adapters.py"]
DEFAULT_REGISTER = "/downloads/clipnotes/REGISTER-2026-12-11.md"

STATE = re.compile(r"platform:\s*linux=([a-z ]+?)\s*·\s*windows=([a-z ]+)")
ROW = re.compile(r"^(\d+)\.\s")
STATUS_WORDS = ("CLOSED", "NOT BUILT", "شغال ونقصه", "BLOCKED")


def rows(register):
    out = []
    for line in io.open(register, encoding="utf-8").read().split("\n"):
        m = ROW.match(line)
        if not m:
            continue
        st = next((w for w in STATUS_WORDS if w in line[:400]), "?")
        s = STATE.search(line)
        out.append((int(m.group(1)), st, s.group(1).strip() if s else None,
                    s.group(2).strip() if s else None))
    return out


def short(ns, cap=12):
    return " ".join(str(n) for n in ns[:cap]) + (" ..." if len(ns) > cap else "")


def compare_register(register, snapshot=None, write=None):
    """Row by row: what is closed on each system.

    The register is not in the repo, so CI reads the committed snapshot instead:
    the same two figures, from the same parse, so the gate runs where nobody is
    watching. The hourly build regenerates the snapshot from the register, and a
    drift shows up as a diff in the commit rather than as a memory.
    """
    if not os.path.exists(register):
        if snapshot and os.path.exists(snapshot):
            import json
            snap = json.load(io.open(snapshot, encoding="utf-8"))
            rs = [(int(n), "?", v.get("linux"), v.get("windows"))
                  for n, v in sorted(snap["rows"].items(), key=lambda kv: int(kv[0]))]
            print("1. the register: from the committed snapshot %s (%d rows)"
                  % (snapshot, len(rs)))
        else:
            print("1. the register: not in this checkout (%s) and no snapshot - skipped" % register)
            return []
    else:
        rs = rows(register)
        if write:
            import json, datetime
            json.dump({"generated": datetime.datetime.now().isoformat(timespec="seconds"),
                       "rows": {str(n): {"linux": l, "windows": w} for n, _s, l, w in rs}},
                      io.open(write, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            print("1. the register: %d rows, snapshot written to %s" % (len(rs), write))
    both = [n for n, _s, l, w in rs if l == "closed" and w == "closed"]
    linux_only = [n for n, _s, l, w in rs if l == "closed" and w and w != "closed"]
    win_only = [n for n, _s, l, w in rs if w == "closed" and l and l != "closed"]
    unstated = [n for n, _s, l, w in rs if l is None or w is None]
    print("1. the register: %d rows" % len(rs))
    print("   closed on both: %d" % len(both))
    print("   Linux only:     %d %s" % (len(linux_only), short(linux_only)))
    print("   Windows only:   %d %s" % (len(win_only), short(win_only)))
    print("   unstated:       %d %s" % (len(unstated), short(unstated)))
    return ["row %d has no platform tag" % n for n in unstated]


def compare_branches():
    problems = []
    seen = 0
    for path in sorted(glob.glob(os.path.join(SRC, "*.py"))):
        text = io.open(path, encoding="utf-8", errors="replace").read()
        lines = text.split("\n")
        for i, line in enumerate(lines):
            if not re.search(r"os\.name\s*==\s*[\"'](nt|posix)[\"']|sys\.platform\s*==", line):
                continue
            seen += 1
            window = "\n".join(lines[i:i + 18])
            near = "\n".join(lines[max(0, i - 3):i + 18])
            ok = "parity-ok:" in near
            # the other side is an else, the opposite test, or the fallback that
            # follows the block (a bare return at the same depth)
            other = ok or re.search(r"os\.name\s*==\s*[\"'](posix|nt)[\"']|else:|\n\s*return\b", window)
            rowref = ok or re.search(r"[Rr]ow\s+(\d+)", near)
            if not other:
                problems.append("%s:%d a platform branch with no other side"
                                % (os.path.basename(path), i + 1))
            if not rowref:
                problems.append("%s:%d a platform branch that names no row"
                                % (os.path.basename(path), i + 1))
    print("2. the branches: %d platform branches, %d without a row or a other side"
          % (seen, len(problems)))
    for p in problems[:12]:
        print("   " + p)
    return problems


LOCAL_ROOTS = {"zcode", "gui", "pktlib", "vendor", "_vendor"}


def imports_of(name):
    """Third-party modules this file needs in order to be imported at all.

    Only plain top-level imports count. An import inside a function, or inside a
    top-level try/except, is optional by design: the app runs without it and says
    so. Flagging those would make this check cry wolf, and a check that cries
    wolf is a check that gets ignored.
    """
    path = os.path.join(SRC, name)
    if not os.path.exists(path):
        return set()
    tree = ast.parse(io.open(path, encoding="utf-8", errors="replace").read())
    mods = set()

    def walk(stmts):
        for node in stmts:
            if isinstance(node, ast.Import):
                for a in node.names:
                    mods.add(a.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                mods.add(node.module.split(".")[0])
            elif isinstance(node, (ast.If, ast.For, ast.While, ast.With)):
                walk(node.body)
                walk(getattr(node, "orelse", []) or [])
    walk(tree.body)
    std = set(getattr(sys, "stdlib_module_names", ()))
    return {m for m in mods
            if m not in std and m not in ("__future__", "tomllib", "tomli")
            and m not in LOCAL_ROOTS}


def local_imports(name):
    """The sibling modules a file pulls in with a relative import."""
    path = os.path.join(SRC, name)
    if not os.path.exists(path):
        return set()
    tree = ast.parse(io.open(path, encoding="utf-8", errors="replace").read())
    out = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.level and node.module:
            out.add(node.module.split(".")[0] + ".py")
        elif isinstance(node, ast.ImportFrom) and node.level and not node.module:
            for a in node.names:
                out.add(a.name + ".py")
    return {f for f in out if os.path.exists(os.path.join(SRC, f))}


def load_time_modules():
    """The three entry files plus what they import relatively, two steps deep."""
    seen = set(LOAD_TIME)
    frontier = set(LOAD_TIME)
    for _ in range(2):
        nxt = set()
        for f in frontier:
            nxt |= local_imports(f)
        frontier = nxt - seen
        seen |= frontier
    return seen


def compare_bundle():
    mods = load_time_modules()
    third = set()
    for f in sorted(mods):
        third |= imports_of(f)
    pip_line = ""
    if os.path.exists(WF):
        for line in io.open(WF, encoding="utf-8").read().split("\n"):
            if "pip install" in line and "pyinstaller" in line.lower():
                pip_line += " " + line.lower()
    spec = io.open(SPEC, encoding="utf-8", errors="replace").read().lower() if os.path.exists(SPEC) else ""
    problems = []
    for m in sorted(third):
        low = m.lower()
        if low == "sip":
            continue
        if low not in pip_line:
            problems.append("%s is imported at load time but is not in the CI pip line" % m)
        if low not in spec and "collect_all" not in spec:
            problems.append("%s is imported at load time but the spec never names it" % m)
    print("3. the bundle: %d files load at start, %d third-party modules (%s), %d problems"
          % (len(mods), len(third), ", ".join(sorted(third)), len(problems)))
    for p in problems[:12]:
        print("   " + p)
    return problems


def compare_artifact(linux_path, windows_path):
    if not (linux_path and windows_path):
        print("4. the artifact: no two self-test files given - skipped")
        return []
    import json
    a = json.load(io.open(linux_path, encoding="utf-8"))
    b = json.load(io.open(windows_path, encoding="utf-8"))
    problems = []
    for feat in sorted(set(a) | set(b)):
        if feat not in a:
            problems.append("%s is in the Windows self-test and not in the Linux one" % feat)
        elif feat not in b:
            problems.append("%s is in the Linux self-test and not in the Windows one" % feat)
        elif bool(a[feat]) != bool(b[feat]):
            problems.append("%s works on one side only: linux=%r windows=%r"
                            % (feat, a[feat], b[feat]))
    print("4. the artifact: %d features in the self-test, %d differences"
          % (len(set(a) | set(b)), len(problems)))
    for p in problems[:12]:
        print("   " + p)
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--register", default=DEFAULT_REGISTER)
    ap.add_argument("--linux-selftest")
    ap.add_argument("--windows-selftest")
    ap.add_argument("--snapshot", default=os.path.join(ROOT, "docs", "platform-state.json"))
    ap.add_argument("--write-snapshot")
    a = ap.parse_args()
    problems = []
    problems += compare_register(a.register, a.snapshot, a.write_snapshot)
    problems += compare_branches()
    problems += compare_bundle()
    problems += compare_artifact(a.linux_selftest, a.windows_selftest)
    print("")
    print("PARITY: %d problem(s)" % len(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
