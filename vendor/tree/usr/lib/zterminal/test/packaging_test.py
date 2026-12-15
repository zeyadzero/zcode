#!/usr/bin/env python3
"""0.9.271: packaging guard - a .deb that cannot be run is not a release.

0.9.269 shipped without /usr/bin/zterminal: the desktop file said Exec=zterminal
and there was no such file, so a clean install gave no command to run. Nothing
caught it because the rig had the path from update-alternatives, not from the
package.

usage: packaging_test.py /path/to/zterminal_X_all.deb

Checks, all against the .deb itself (no install, so it runs anywhere):
  1. the data archive carries /usr/bin/zterminal and a .desktop file
  2. the control archive carries postinst
  3. every Exec= in every shipped .desktop resolves to a path inside the same
     package (or to the alternative the postinst registers for it)
  4. postinst and prerm are valid shell
  5. the launcher, run from the unpacked tree, prints the package version and
     exits 0
  6. postinst runs clean inside a throwaway root with a stub alternatives tool
"""
import os
import re
import shutil
import subprocess
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate
import tempfile

FAIL = []
CHECKS = 0


def fail(msg):
    global CHECKS
    CHECKS += 1
    FAIL.append(msg)
    print("FAIL: " + msg)


def ok(msg):
    global CHECKS
    CHECKS += 1
    print("ok: " + msg)


def run(argv, **kw):
    return subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, **kw)


def main(deb):
    if not os.path.isfile(deb):
        print("no such deb: " + deb)
        return 2
    tmp = tempfile.mkdtemp(prefix="ztpkg-")
    root = os.path.join(tmp, "root")
    ctl = os.path.join(tmp, "ctl")
    os.makedirs(root)
    os.makedirs(ctl)

    data = run(["dpkg-deb", "-c", deb])
    if data.returncode != 0:
        fail("dpkg-deb -c failed: " + data.stdout[-300:])
        return 1
    entries = data.stdout.splitlines()
    paths = {}
    for line in entries:
        parts = line.split()
        if len(parts) < 6:
            continue
        mode, owner, path = parts[0], parts[1], parts[5]
        paths[path.lstrip("./")] = (mode, owner, line)

    # 1. launcher and desktop file
    if "usr/bin/zterminal" not in paths:
        fail("the package has no usr/bin/zterminal")
    else:
        mode = paths["usr/bin/zterminal"][0]
        if not mode.startswith("l"):
            fail("usr/bin/zterminal is not a symlink (" + mode + ")")
        else:
            ok("usr/bin/zterminal is a symlink")
    desktops = [p for p in paths if p.startswith("usr/share/applications/")
                and p.endswith(".desktop")]
    if not desktops:
        fail("the package ships no .desktop file")
    else:
        ok("%d desktop file(s)" % len(desktops))

    # 2. maintainer scripts
    ex = run(["dpkg-deb", "-e", deb, ctl])
    if ex.returncode != 0:
        fail("could not extract the control archive")
    for script in ("postinst", "prerm"):
        p = os.path.join(ctl, script)
        if not os.path.isfile(p):
            fail("the control archive has no " + script)
        else:
            ok(script + " present")

    # 3. every Exec= resolves inside the package (or to the alternative)
    unpacked = run(["dpkg-deb", "-x", deb, root])
    if unpacked.returncode != 0:
        fail("dpkg-deb -x failed: " + unpacked.stdout[-300:])
    postinst_txt = ""
    p = os.path.join(ctl, "postinst")
    if os.path.isfile(p):
        postinst_txt = open(p, encoding="utf-8", errors="replace").read()
    for d in desktops:
        full = os.path.join(root, d)
        try:
            txt = open(full, encoding="utf-8", errors="replace").read()
        except OSError as e:
            fail("cannot read %s: %s" % (d, e))
            continue
        for m in re.finditer(r"^Exec=(\S+)", txt, re.M):
            exe = m.group(1).lstrip("-")
            exe = os.path.basename(exe.split()[0])
            inside = ("usr/bin/" + exe) in paths
            alt = ("/" + "usr/bin/" + exe) in postinst_txt
            if inside or alt:
                ok("Exec=%s resolves (%s)" % (exe, "shipped" if inside else "postinst alternative"))
            else:
                fail("Exec=%s in %s resolves to nothing in the package" % (exe, d))

    # 4. maintainer scripts parse
    for script in ("postinst", "prerm"):
        p = os.path.join(ctl, script)
        if os.path.isfile(p):
            chk = run(["sh", "-n", p])
            if chk.returncode != 0:
                fail(script + " is not valid shell: " + chk.stdout[-200:])
            else:
                ok(script + " parses")

    # 5. the launcher prints the version
    ver = ""
    zv = os.path.join(root, "usr/lib/zterminal/zversion.py")
    if os.path.isfile(zv):
        m = re.search(r'^VERSION = "([^"]+)"', open(zv, encoding="utf-8").read(), re.M)
        ver = m.group(1) if m else ""
    launcher = os.path.join(root, "usr/bin/zterminal")
    if os.path.exists(launcher):
        env = dict(os.environ, PYTHONPATH=os.path.join(root, "usr/lib/zterminal"))
        got = run([launcher, "--version"], env=env, timeout=60)
        out = (got.stdout or "").strip().splitlines()
        first = out[0] if out else ""
        if got.returncode == 0 and ver and ver in first:
            ok("launcher --version -> " + first)
        else:
            fail("launcher --version rc=%s out=%r (expected %s)" % (got.returncode, first, ver))
    else:
        fail("no launcher to run after unpacking")

    # 6. postinst runs in a throwaway root
    p = os.path.join(ctl, "postinst")
    if os.path.isfile(p):
        stub = os.path.join(tmp, "stub")
        os.makedirs(stub, exist_ok=True)
        for tool in ("update-alternatives", "dpkg-query"):
            fp = os.path.join(stub, tool)
            with open(fp, "w") as fh:
                fh.write("#!/bin/sh\nexit 0\n")
            os.chmod(fp, 0o755)
        env = dict(os.environ, DPKG_ROOT=root, PATH=stub + ":" + os.environ.get("PATH", ""))
        got = run(["sh", p, "configure"], env=env, timeout=120)
        if got.returncode == 0:
            ok("postinst configure rc=0")
        else:
            fail("postinst configure rc=%s: %s" % (got.returncode, (got.stdout or "")[-300:]))


    # 7. every zt-* helper the package ships must be reachable by name.
    # 0.9.272 shipped zt-clip / zt-msg / zt-askpass only under
    # /usr/lib/zterminal while the postinst promised /usr/bin/zt-clip, so a
    # shell that called the helper by name found nothing. The postinst's
    # `|| true` hid it.
    helpers = [p for p in paths
               if p.startswith("usr/lib/zterminal/zt-")
               and "/" not in p[len("usr/lib/zterminal/"):]]
    if not helpers:
        fail("no zt-* helper shipped under usr/lib/zterminal")
    for h in helpers:
        name = os.path.basename(h)
        target = "usr/bin/" + name
        if target not in paths:
            fail("%s is shipped but not reachable as %s" % (name, target))
        else:
            ok("%s reachable in /usr/bin" % name)
    # and every path the postinst chmods must exist in the package
    for m in re.finditer(r"chmod\s+755\s+([^\n\\]+)", postinst_txt):
        for tok in m.group(1).split():
            rel = tok.lstrip("/")
            if rel.startswith("usr/") and rel not in paths:
                fail("postinst chmods %s, which the package does not ship" % tok)
    ok("postinst chmod paths checked")

    # 0.9.296: a path built from __file__ must go through realpath. The
    # installed launcher is a symlink, so abspath(__file__) points at
    # /usr/bin and a helper next to the module looks missing (RUNBOOK-REC-1:
    # the recorder handed the shell hook a ZR_PY that did not exist, and the
    # hook swallowed the error).
    import io
    main_py = os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), "zterminal.py")
    if not os.path.exists(main_py):
        ok("no usr/lib/zterminal/zterminal.py in the package to scan")
        return _gate.finish("packaging_test", CHECKS, len(FAIL))
    with io.open(main_py, encoding="utf-8") as f:
        src = f.read()
    bad = []
    for m in re.finditer(r"os\.path\.(?:dirname|join)\([^)\n]*__file__[^)\n]*\)", src):
        seg = m.group(0)
        if "realpath" in seg:
            continue
        bad.append(seg)
    if bad:
        for seg in bad[:5]:
            fail("__file__ path without realpath: %s" % seg.replace("\n", " ")[:90])
    else:
        ok("every __file__ path is resolved with realpath")

    shutil.rmtree(tmp, ignore_errors=True)
    return _gate.finish("packaging_test", CHECKS, len(FAIL))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        # A package cannot check itself: this test needs the .deb beside it,
        # and inside an installed copy there is none. That is N/A, not a
        # failure - `zterminal --self-test` reads a SKIP and never turns a
        # healthy copy red. Run it as `packaging_test.py <deb>` from the build.
        print("SKIP: no .deb path given - this test checks a package from the "
              "outside; run it as packaging_test.py /path/to/zterminal_X.deb")
        print("SKIP packaging_test")
        sys.exit(0)
    sys.exit(main(sys.argv[1]))
