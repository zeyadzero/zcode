#!/usr/bin/env python3
"""Every command a card shows must exist, or the card must name the package that ships it.

For each command that already has an Arabic explanation, take the program it runs (the first
word of its template) and ask:

  installed   the program is on this machine
  declared    it is not here, but the card names the package that provides it
  MISSING     neither -> the card tells the user to run something that is not there

  python3 tools/check_cmd_pkg.py [--strict]
"""
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode import devcmd_engine as E          # noqa: E402

SKIP = {"sudo", "{", "echo", "printf", "for", "if", "while", "true", "export", "set",
        "|", "cd", "type", "umask", "time", "history", "alias", "read", "ulimit", "jobs", "fg", "bg", "wait"}


def program(tpl):
    for tok in str(tpl).replace("{*}", " ").split():
        if tok in SKIP or tok.startswith("{") or tok.startswith("-") or "}" in tok or "=" in tok:
            continue
        return tok.strip("'\"")
    return ""


def main(argv):
    inst = decl = 0
    missing = []
    for t in E.load_tools():
        for c in t["cmds"]:
            if not (c.get("ard") or "").strip():
                continue
            prog = program(c["tpl"])
            if not prog:
                continue
            if shutil.which(prog):
                inst += 1
            elif c.get("pkg"):
                decl += 1
            else:
                missing.append((c["id"], prog))
    print("cmd_pkg: commands=%d installed=%d declared_package=%d missing=%d"
          % (inst + decl + len(missing), inst, decl, len(missing)))
    for cid, prog in missing[:30]:
        print("  MISSING %-12s %s" % (cid, prog))
    if "--strict" in argv and missing:
        print("BUILD STOPPED: %d card(s) run a program that is not on this machine and name no package"
              % len(missing))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
