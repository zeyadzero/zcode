#!/usr/bin/env python3
"""smoke_4091 (row 391): the recorder names the real reason it cannot record.

The hook is a POSIX shell script, so a zeroshell tab cannot take it and was counted as
"skipped". The refusal then said "busy or has unsent input" about a tab that was empty.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.runbookpanel import refusal_reason

fails = 0
def check(tag, text, must, must_not):
    global fails
    ok = all(m in text for m in must) and all(n not in text for n in must_not)
    print("%-28s %s" % (tag, "ok" if ok else "FAIL: " + text[:110]))
    if not ok:
        fails += 1

check("zeroshell tab", refusal_reason(["zeroshell"]),
      ["zeroshell", "sh/bash"], ["busy", "unsent"])
check("mixed bash + zeroshell", refusal_reason(["bash", "zeroshell"]),
      ["zeroshell"], ["busy"])
check("bash only (busy is true here)", refusal_reason(["bash"]),
      ["busy"], ["zeroshell"])
print("FAILS: none" if not fails else "FAILS: %d" % fails)
sys.exit(0 if not fails else 1)
