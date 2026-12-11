#!/usr/bin/env python3
"""Static gate on a .deb's maintainer scripts, for a machine where we cannot be root.

For every maintainer script in the package it collects the absolute paths the script
touches (chown/chmod/ln/rm/mkdir/cp/mv/install/tee/update-alternatives) and the commands
it runs, then asks three questions per item:

  path     is it inside the package itself, or owned by a package in Depends/Pre-Depends?
  command  does it resolve, and is its package in Depends/Pre-Depends, or Essential?

Anything it cannot answer is printed as UNVERIFIED and the exit code is 1, so the gate is
red. This catches the zterminal class of defect (a postinst promising /usr/bin/zt-clip that
the package never shipped) without needing a root install.

  python3 tools/check_postinst.py dist/z-code_3.92.15_all.deb
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

PATHWORDS = ("chown", "chmod", "chgrp", "ln", "rm", "mkdir", "cp", "mv", "install", "tee",
             "touch", "rmdir", "update-alternatives", "gtk-update-icon-cache", "desktop-file-utils",
             "update-desktop-database", "find", "sed")
ABS = re.compile(r"(?<![\w$])(/[A-Za-z0-9_./*?{}$-]+)")
SKIP_CMDS = {"if", "then", "else", "elif", "fi", "case", "esac", "for", "do", "done", "while",
             "exit", "set", "shift", "return", "local", "true", "false", "[", "test", "echo",
             "printf", "command", "exec", "eval", "read", "cd", "export", "unset", "trap", "."}


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def control(deb):
    d = tempfile.mkdtemp(prefix="ctl")
    sh(["dpkg-deb", "-e", deb, d])
    return d


def pkg_files(deb):
    r = sh(["dpkg-deb", "-c", deb])
    out = []
    for ln in (r.stdout or "").splitlines():
        parts = ln.split(None, 5)
        if len(parts) == 6:
            out.append("/" + parts[5].lstrip("./"))
    return out


def deps(deb):
    r = sh(["dpkg-deb", "-f", deb, "Depends", "Pre-Depends"])
    txt = (r.stdout or "").replace("\n", ",")
    names = set()
    for part in txt.split(","):
        n = part.strip().split(" ")[0].split("(")[0].strip()
        if n and n not in ("Depends:", "Pre-Depends:"):
            names.add(n.split(":")[0])
    return names


def essential(pkg):
    r = sh(["dpkg", "-s", pkg])
    return "Essential: yes" in (r.stdout or "")


def owner(path):
    for arg in (path, "*/" + os.path.basename(path)):
        r = sh(["dpkg", "-S", arg])
        if r.returncode == 0 and (r.stdout or "").strip():
            first = (r.stdout or "").strip().splitlines()[0]
            return first.split(":")[0].split(",")[0].strip()
    return None


def main(argv):
    if len(argv) != 1:
        print("usage: check_postinst.py <deb>")
        return 2
    deb = argv[0]
    files = set(pkg_files(deb))
    dep = deps(deb)
    ctl = control(deb)
    paths, cmds = {}, {}
    scripts = ("preinst", "postinst", "prerm", "postrm", "config", "triggers")
    for name in sorted(os.listdir(ctl)):
        p = os.path.join(ctl, name)
        if name not in scripts or not os.path.isfile(p):
            continue
        try:
            txt = open(p, encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for ln in txt.splitlines():
            ln = ln.split("#", 1)[0]
            for m in ABS.finditer(ln):
                cand = m.group(1).rstrip(".,;")
                paths.setdefault(cand, set()).add(name)
            if re.match(r"^[\w|*?.-]+\)\s*$", ln.strip()):
                continue          # a case label line, not a command
            for tok in re.split(r"[|;&]|\$\(", ln):
                tok = tok.strip()
                if tok.endswith(")"):          # a case label, not a command
                    continue
                w = tok.split()
                if not w:
                    continue
                c = w[0].strip("'\"")
                if c in SKIP_CMDS or c.startswith("-") or "=" in c or c.startswith("/"):
                    if c.startswith("/") and len(w) > 1:
                        c = os.path.basename(c)
                    else:
                        continue
                if re.match(r"^[a-z][a-z0-9._-]+$", c):
                    cmds.setdefault(c, set()).add(name)

    bad_p, ok_p = [], []
    for pth in sorted(paths):
        if pth.startswith("/dev/"):
            ok_p.append(pth)
            continue
        base = pth.rstrip("/*")
        inside = any(f == base or f.startswith(base + "/") or base.startswith(os.path.dirname(f) + "/")
                     for f in files if f.startswith("/opt") or f.startswith("/usr") or f.startswith("/etc"))
        if inside:
            ok_p.append(pth)
            continue
        own = owner(pth)
        if own and (own in dep or essential(own)):
            ok_p.append(pth)
        else:
            bad_p.append((pth, own))

    guarded = set()
    for name in scripts:
        fp = os.path.join(ctl, name)
        if os.path.isfile(fp):
            for m in re.finditer(r"command -v ([a-z][a-z0-9._-]+)", open(fp, errors="replace").read()):
                guarded.add(m.group(1))
    bad_c, ok_c = [], []
    for c in sorted(cmds):
        if c in guarded:
            ok_c.append(c)
            continue
        exe = shutil.which(c)
        if not exe:
            bad_c.append((c, "not on this machine"))
            continue
        own = owner(exe)
        if own and (own in dep or essential(own)):
            ok_c.append(c)
        else:
            bad_c.append((c, own))

    print("postinst: paths=%d ok=%d unverified=%d | commands=%d ok=%d unverified=%d"
          % (len(paths), len(ok_p), len(bad_p), len(cmds), len(ok_c), len(bad_c)))
    for pth, own in bad_p:
        print("  PATH UNVERIFIED %-46s owner=%s" % (pth, own or "no package"))
    for c, own in bad_c:
        print("  CMD  UNVERIFIED %-24s owner=%s" % (c, own or "no package"))
    if bad_p or bad_c:
        print("BUILD STOPPED: the maintainer scripts touch %d path(s) and %d command(s) no dependency guarantees"
              % (len(bad_p), len(bad_c)))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
