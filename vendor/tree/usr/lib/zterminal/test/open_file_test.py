#!/usr/bin/env python3
"""Opening a file must report when nothing opened it.

0.9.298: seven call sites threw away the answer from
Gio.AppInfo.launch_default_for_uri, which returns False without raising when no
application is registered for the type. On a machine with no browser the Open
HTML button looked dead and said nothing.

Both branches are checked here, for a file and for a link:
  1. a handler exists        -> open_html_file()/_launch_uri() answer True
  2. no handler at all       -> they answer False, so the caller can say what
                                did not open and where it still is

usage: open_file_test.py [path-to-zterminal.py]
exit 0 = both branches behave, 1 = one does not.
"""
import os
import stat
import subprocess
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate
import tempfile

SRC = (sys.argv[1] if len(sys.argv) > 1
       else os.environ.get("ZT_SRC") or "/usr/lib/zterminal/zterminal.py")

DRIVER = r'''
import sys
sys.argv = [sys.argv[0]]
import importlib.util
spec = importlib.util.spec_from_file_location("zt_mod", %r)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
print("RESULT", mod.open_html_file(%r))
print("URI", mod._launch_uri("http://example.invalid/page"))
'''


def run(path, extra_path=None):
    env = dict(os.environ)
    if extra_path:
        env["PATH"] = extra_path + ":" + env.get("PATH", "")
    out = subprocess.run([sys.executable, "-c", DRIVER % (SRC, path)],
                         capture_output=True, text=True, env=env)
    got = {}
    for line in out.stdout.splitlines():
        if line.startswith("RESULT"):
            got["file"] = line.split()[1] == "True"
        elif line.startswith("URI"):
            got["uri"] = line.split()[1] == "True"
    return got


def main():
    bad = 0
    checks = 0
    tmp = tempfile.mkdtemp(prefix="ztopen-")
    target = os.path.join(tmp, "page.html")
    with open(target, "w") as f:
        f.write("<html><body>hi</body></html>")

    # 1. a handler that starts: a stub xdg-open on PATH
    stubdir = os.path.join(tmp, "bin")
    os.makedirs(stubdir)
    stub = os.path.join(stubdir, "xdg-open")
    with open(stub, "w") as f:
        f.write("#!/bin/sh\nexit 0\n")
    os.chmod(stub, os.stat(stub).st_mode | stat.S_IEXEC)
    got = run(target, extra_path=stubdir)
    ok = got.get("file") is True
    print("%s handler present: open_html_file -> %r" % ("PASS" if ok else "FAIL", got.get("file")))
    checks += 1
    bad += 0 if ok else 1
    ok = got.get("uri") is True
    print("%s handler present: _launch_uri -> %r" % ("PASS" if ok else "FAIL", got.get("uri")))
    checks += 1
    bad += 0 if ok else 1

    # 2. nothing registered: an empty PATH directory and a GIO answer of False
    empty = os.path.join(tmp, "empty")
    os.makedirs(empty)
    got = run(target, extra_path=empty)
    ok = got.get("file") is False
    print("%s no handler: open_html_file -> %r (the caller must say so)"
          % ("PASS" if ok else "FAIL", got.get("file")))
    checks += 1
    bad += 0 if ok else 1
    ok = got.get("uri") is False
    print("%s no handler: _launch_uri -> %r (the caller must say so)"
          % ("PASS" if ok else "FAIL", got.get("uri")))
    checks += 1
    bad += 0 if ok else 1

    return _gate.finish("open_file_test", checks, bad)


if __name__ == "__main__":
    sys.exit(main())
