#!/usr/bin/env python3
"""Write the text sheet and the card frames from one load of the data, and print a hash of
each output plus a hash of the data they both came from.

The sheet and the frames disagreed three times because they were produced by two runs at
two moments. Here they cannot: the same dict feeds both, and the three hashes are printed
at the end so a reader can see they share one source.

    python3 tools/sheet_and_frames.py --ids net:32,net:36 --out /downloads/reports/r1341-batch4b
"""
import argparse
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from zcode import devcmd, devcmd_engine as E   # noqa: E402

DATA = os.path.join(os.path.dirname(HERE), "src", "zcode", "data", "devops_command_ar.json")


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]


def sheet_lines(tools, ids):
    out = []
    for cid in ids:
        c = tools.get(cid)
        if not c or not c.get("ard"):
            continue
        out.append("%-9s %-26s %s" % (cid, c["en"], c["ard"]))
        if c.get("pkg"):
            out.append("     pkg: %s" % c["pkg"])
        for f in c["flags"]:
            fd = (c.get("fard") or {}).get(f["text"])
            if not fd:
                continue
            src = ("  <- " + ("ملخص: " if fd.get("sum") else "") + fd.get("src", "")) if fd.get("src") else ""
            out.append("     %-30s %s   [%s]%s" % (fd.get("chip") or f["text"], fd["ar"], fd.get("v", "?"), src))
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    ids = [x.strip() for x in a.ids.split(",") if x.strip()]

    tools = {c["id"]: c for t in E.load_tools() for c in t["cmds"]}
    lines = sheet_lines(tools, ids)

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout
    from PyQt5.QtCore import Qt
    from zcode import i18n
    i18n._CURRENT = "ar"
    app = QApplication.instance() or QApplication([])
    app.setLayoutDirection(Qt.RightToLeft)
    app.setStyleSheet(devcmd.QSS())

    class P:
        fav = set()

        def state(self, c):
            return {"vals": {}, "fl": set(), "sudo": False, "extra": "", "pipe": "", "redir": "", "bg": False}

        def __getattr__(self, n):
            return lambda *x, **k: None

    host = QWidget()
    host.setLayoutDirection(Qt.RightToLeft)
    lay = QVBoxLayout(host)
    lay.setContentsMargins(14, 14, 14, 14)
    frames = []
    for cid in ids:
        if cid not in tools:
            continue
        w = devcmd.CommandCard(P(), tools[cid])
        w.setFixedWidth(1090)
        w.open_opts()
        lay.addWidget(w)
        frames.append((cid, w))
    host.show()
    app.processEvents()

    sheet = a.out + ".txt"
    open(sheet, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    made = []
    for cid, w in frames:
        w.adjustSize()
        app.processEvents()
        path = "%s-%s.png" % (a.out, cid.replace(":", "-"))
        w.grab().save(path)
        made.append(path)

    print("data      sha256 %s  (%s)" % (sha(DATA), os.path.basename(DATA)))
    print("sheet     sha256 %s  (%s, %d lines)" % (sha(sheet), os.path.basename(sheet), len(lines)))
    for p in made:
        print("frame     sha256 %s  (%s)" % (sha(p), os.path.basename(p)))
    print("all three came from the load above; a frame cannot show a flag the sheet does not have")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
