#!/usr/bin/env python3
"""Every flag of a command, with the help line that documents it.

    python3 tools/flags_from_help.py find tar systemctl ...

Prints one block per command: the flag, then the English help line it came from,
so an Arabic meaning can be written from the source instead of from memory.
"""
import re
import subprocess
import sys

FLAG = re.compile(r"(?<![\w-])(--[A-Za-z0-9][A-Za-z0-9-]*|-[A-Za-z0-9])(?=[\s,=]|$)")


def help_text(cmd):
    for args in ([cmd, "--help"], [cmd, "-h"]):
        try:
            r = subprocess.run(args, capture_output=True, text=True, timeout=15,
                               env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "C", "MANWIDTH": "100"})
        except (OSError, subprocess.SubprocessError):
            continue
        out = (r.stdout or "") + (r.stderr or "")
        if len(out.strip()) > 400:
            return out
    try:
        r = subprocess.run(["man", cmd], capture_output=True, text=True, timeout=20,
                           env={"PATH": "/usr/bin:/bin", "LANG": "C", "MANWIDTH": "100", "MANPAGER": "cat"})
        return (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.SubprocessError):
        return ""


def flags_of(text):
    seen = {}
    for ln in text.splitlines():
        for m in FLAG.finditer(ln):
            f = m.group(1)
            if f in seen:
                continue
            seen[f] = ln.strip()[:150]
    return seen


def man_text(cmd):
    try:
        r = subprocess.run(["man", cmd], capture_output=True, text=True, timeout=25,
                           env={"PATH": "/usr/bin:/bin", "LANG": "C", "MANWIDTH": "110",
                                "MANPAGER": "cat", "PAGER": "cat"})
        return (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.SubprocessError):
        return ""


def main(argv):
    for cmd in argv:
        t = help_text(cmd) + "\n" + man_text(cmd)
        f = flags_of(t)
        print("=== %s  (%d flags found in help)" % (cmd, len(f)))
        for k in sorted(f):
            print("  %-22s %s" % (k, f[k]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
