#!/usr/bin/env python3
"""Does every flag we describe exist in the command's own documentation?

For each flag in devops_command_ar.json the base token (`-r` out of `-R {depth=2}`)
is looked for in `command --help`, then in `man command`. Three outcomes:

  verified     found in --help or man  -> the meaning can be written from that line
  label-only   documented nowhere here -> the meaning comes from the product's own
                                          English label, and `src` says `label: ...`
  LIE          `src` claims a help line but the flag is not in the docs -> a defect

  python3 tools/check_cmd_flags.py [--strict]
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from zcode import devcmd_engine as E  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
DATA = os.path.join(os.path.dirname(HERE), "src", "zcode", "data", "devops_command_ar.json")
CMDS = {"linux:18": "find", "linux:47": "tar", "systemd:0": "systemctl", "linux:33": "awk",
        "linux:32": "sed", "linux:39": "chmod", "users:16": "ssh", "net:28": "curl",
        "linux:56": "ps", "systemd:24": "journalctl",
        "dnf:0": "dnf", "dnf:1": "dnf", "dnf:5": "dnf", "dnf:6": "dnf", "dnf:7": "dnf", "dnf:8": "dnf",
        "dnf:9": "dnf", "dnf:10": "dnf", "dnf:11": "dnf", "dnf:12": "dnf", "dnf:13": "dnf", "dnf:14": "dnf",
        "dnf:18": "dnf", "dnf:20": "dnf", "dnf:21": "dnf", "dnf:25": "dnf", "dnf:29": "dnf", "dnf:33": "dnf",
        "dnf:34": "rpm", "dnf:40": "rpm", "dnf:41": "rpm", "dnf:49": "dnf"}
FLAG = re.compile(r"(?<![\w-])(--[A-Za-z0-9][A-Za-z0-9-]*|-[A-Za-z0-9])(?=[\s,=\]]|$)")


DOCS = os.environ.get("ZC_DOCS") or "/downloads/clipnotes/docs"


def cached_docs(cmd):
    """Man pages extracted from the distribution packages, kept under tools/docs."""
    out = []
    if os.path.isdir(DOCS):
        for fn in sorted(os.listdir(DOCS)):
            if cmd in fn or fn.startswith(cmd):
                out.append(open(os.path.join(DOCS, fn), encoding="utf-8", errors="replace").read())
    return "\n".join(out)


def docs(cmd):
    out = []
    for args in ([cmd, "--help"], [cmd, "-h"]):
        try:
            r = subprocess.run(args, capture_output=True, text=True, timeout=15,
                               env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "C", "MANWIDTH": "100"})
            out.append((r.stdout or "") + (r.stderr or ""))
        except (OSError, subprocess.SubprocessError):
            pass
    try:
        r = subprocess.run(["man", cmd], capture_output=True, text=True, timeout=20,
                           env={"PATH": "/usr/bin:/bin", "LANG": "C", "MANWIDTH": "110",
                                "MANPAGER": "cat", "PAGER": "cat"})
        out.append((r.stdout or "") + (r.stderr or ""))
    except (OSError, subprocess.SubprocessError):
        pass
    out.append(cached_docs(cmd))
    return "\n".join(out)


SKIP = {"sudo", "{", "echo", "printf", "for", "if", "while", "true", "export", "set", "|",
        "cd", "type", "umask", "time", "history", "alias", "read", "ulimit", "jobs", "fg", "bg", "wait"}
_TPL = {}


def cmd_for(cid):
    """The program a command runs: CMDS first, else the first word of its template."""
    if cid in CMDS:
        return CMDS[cid]
    if not _TPL:
        for t in E.load_tools():
            for c in t["cmds"]:
                tpl = str(c["tpl"]).replace("{*}", " ")
                for tok in tpl.split():
                    if tok in SKIP or tok.startswith("{") or tok.startswith("-") or "}" in tok or "=" in tok:
                        continue
                    _TPL[c["id"]] = tok.strip("'\"")
                    break
    return _TPL.get(cid, "")


def main(argv):
    d = json.load(open(DATA, encoding="utf-8"))
    flags = d.get("flags", {})
    tot = ver = lab = lie = 0
    bad = []
    for cid, fl in flags.items():
        cmd = cmd_for(cid)
        text = docs(cmd) if cmd else ""
        found = set(m.group(1) for m in FLAG.finditer(text))
        for key, val in fl.items():
            tot += 1
            m0 = re.match(r"(--?[A-Za-z][\w-]*)", key)
            base = val.get("doc") or (m0.group(1) if m0 else re.split(r"[ {=]", key)[0])
            src = (val.get("src") or "")
            claims = val.get("v", "unverified")
            if re.search(r"(?<![\w-])" + re.escape(base) + r"(?![\w-])", text):
                ver += 1
                if claims != "help":
                    lie += 1
                    bad.append((cid, key, "found in docs but marked %s" % claims))
            elif claims == "help":
                lie += 1
                bad.append((cid, key, "marked help but not in the docs: " + src[:50]))
            else:
                lab += 1
    print("cmd_flags: total=%d verified=%d unverified=%d lie=%d" % (tot, ver, lab, lie))
    for b in bad[:20]:
        print("  LIE %-12s %-26s src=%s" % b)
    if "--strict" in argv and lie:
        print("BUILD STOPPED: %d flag(s) claim a help line that does not contain them" % lie)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
