"""pick_shell must start zeroshell through its launcher, not the raw script.

zeroshell 1.21.259 ships both /usr/lib/zeroshell/zeroshell (a launcher that
puts the bundled prompt_toolkit under ptk/ on PYTHONPATH) and
/usr/lib/zeroshell/zeroshell.py (the script itself). 0.9.314 asked for the
.py name directly, so the tab ran zeroshell without the bundled line editor
and zeroshell printed "the line editor (prompt_toolkit) is not installed ...
emergency basic mode": no colours, no arrow keys, no Home/End.

This test pins the order: an explicit shell from the config first, then the
launcher, then the raw script, then /usr/bin/zeroshell, then $SHELL.

It reads pick_shell out of the real source file instead of importing it, so it
runs on a machine with no Vte and can be part of the build gate.

Run: python3 pick_shell_test.py [/path/to/zterminal.py]
"""
import os
import sys
import types

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate

SRC = sys.argv[1] if len(sys.argv) > 1 else "/usr/lib/zterminal/zterminal.py"

LAUNCHER = "/usr/lib/zeroshell/zeroshell"
SCRIPT = "/usr/lib/zeroshell/zeroshell.py"
BIN = "/usr/bin/zeroshell"

CASES = [
    # (label, files present, conf, expected)
    ("launcher wins over the raw script",
     [LAUNCHER, SCRIPT], {}, LAUNCHER),
    ("raw script still used when it is all there is",
     [SCRIPT], {}, SCRIPT),
    ("a symlinked /usr/bin/zeroshell is used too",
     [BIN], {}, BIN),
    ("nothing installed falls back to $SHELL",
     [], {}, "/bin/zsh"),
    ("an explicit config shell wins over everything",
     [LAUNCHER, "/usr/bin/fish"], {"shell": "/usr/bin/fish"}, "/usr/bin/fish"),
    ("an explicit config shell that no longer exists is ignored",
     [LAUNCHER], {"shell": "/gone/bash"}, LAUNCHER),
]


def source_of(path):
    """The def pick_shell(conf) block, taken from the real file."""
    lines = open(path, encoding="utf-8").read().splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.startswith("def pick_shell("):
            start = i
            break
    if start is None:
        return None
    out = [lines[start]]
    for line in lines[start + 1:]:
        if line.startswith("def ") or line.startswith("class ") \
                or line.startswith("# ---"):
            break
        out.append(line)
    return "\n".join(out) + "\n"


def main():
    src = source_of(SRC)
    if not src:
        print("FAIL pick_shell(conf) not found in %s" % SRC)
        return _gate.finish("pick_shell_test", 0, 0)

    red = 0
    for label, present, conf, expect in CASES:
        fake = types.SimpleNamespace(
            path=types.SimpleNamespace(exists=lambda p, s=set(present): p in s),
            environ={"SHELL": "/bin/zsh"})
        ns = {"os": fake}
        exec(compile(src, SRC, "exec"), ns)
        got = ns["pick_shell"](conf)
        ok = got == expect
        if not ok:
            red += 1
        print("%s %s -> %r" % ("PASS" if ok else "FAIL", label, got), flush=True)
    return _gate.finish("pick_shell_test", len(CASES), red)


if __name__ == "__main__":
    sys.exit(main())
