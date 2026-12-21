"""PATH-TILDE class guard: a path that came from the user must be expanded before it is used.

Two rows closed on 21 Dec were the same string in two places: the terminal handed "~/proj" to
Popen(cwd=...) and the explorer stored it as the tree root. 126 expanduser calls in the project
and no shared resolver, so the next one is a matter of time.

This guard is deliberately narrow (owner, 21 Dec 16:08): it looks only at variables assigned
from user input - a text field, a file dialog, argv, a saved setting - and only at the four
sinks where such a path gets used. A guard that shouts at 40 lines gets ignored; this one has
to stay short enough to be believed.
"""
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.join(os.path.dirname(HERE), "src", "zcode")

INPUT_PATTERNS = [
    r"\.text\(\)",              # a QLineEdit / QLabel the user typed into
    r"QFileDialog\.get",        # the folder/file chooser
    r"getExistingDirectory",
    r"getOpenFileName",
    r"getSaveFileName",
    r"sys\.argv",
]
SINKS = [
    ("Popen(cwd=", r"Popen\([^)]*cwd\s*=\s*([A-Za-z_][\w\.\[\]'\"]*)"),
    ("set_root(", r"set_root\(\s*([A-Za-z_][\w\.\[\]'\"]*)"),
    ("chdir(", r"(?:os\.)?chdir\(\s*([A-Za-z_][\w\.\[\]'\"]*)"),
    ("QDir(", r"QDir\(\s*([A-Za-z_][\w\.\[\]'\"]*)"),
]

# Every entry needs a reason on its own line. Empty is the goal.
ALLOW = [
    # QFileDialog.getExistingDirectory always returns an absolute path - there is no way for a
    # tilde to reach this variable, so the sink cannot be handed one (checked 21 Dec 16:13).
    ("vaultui.py", "d", "QFileDialog returns an absolute path; a tilde cannot reach it"),
]


def scan(path):
    src = open(path, encoding="utf-8").read()
    lines = src.split("\n")
    from_input = set()
    for ln in lines:
        if any(re.search(p, ln) for p in INPUT_PATTERNS):
            m = re.match(r"\s*([A-Za-z_]\w*)\s*=", ln)
            if m:
                from_input.add(m.group(1))
    bad = []
    for i, ln in enumerate(lines, 1):
        if "expanduser" in ln:
            continue
        for label, pat in SINKS:
            m = re.search(pat, ln)
            if not m:
                continue
            var = m.group(1).split(".")[0].strip("'\"")
            if var in from_input:
                if any(a[0] == os.path.basename(path) and a[1] == var for a in ALLOW):
                    continue
                bad.append((os.path.basename(path), i, label, var, ln.strip()[:90]))
    return bad


fails = []
for name in sorted(os.listdir(PKG)):
    if not name.endswith(".py"):
        continue
    fails.extend(scan(os.path.join(PKG, name)))

for f in fails:
    print("FAIL  %s:%d  %s%s  <- %s" % f)
print("RESULT: %d unexpanded user path(s) at a sink" % len(fails))
raise SystemExit(1 if fails else 0)
