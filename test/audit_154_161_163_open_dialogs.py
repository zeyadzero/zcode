#!/usr/bin/env python3
"""Rows 154, 161, 163: a dialog that is ALREADY OPEN follows a language change.

Row 154 named the path: a dialog is not a child of the main window, and apply_language only
walked root.findChildren, so a window that was open when the language changed kept the old
language. Rows 161 and 163 are the same family inside the database dialogs - the labels were
collapsed by T() at build, and the Close button of the stock box kept its English label.

This builds the dialogs in English, leaves them OPEN, switches the language, and reads the
titles and the buttons back from the widgets. Then it switches back.

    xvfb-run -a python3 test/audit_154_161_163_open_dialogs.py
    ZC_MUTATE_154=1 xvfb-run -a python3 test/audit_154_161_163_open_dialogs.py   # must go red

The mutation walks only the main window's children, which is the code before the fix.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = os.path.join(os.environ.get("TMPDIR", "/tmp"), "zc_154")
os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication                       # noqa: E402

app = QApplication([])

from zcode import i18n                                         # noqa: E402
import zcode.mainwindow as MW                                  # noqa: E402
from zcode import dbclient                                     # noqa: E402

AR = re.compile(r"[\u0600-\u06ff]")
MUT = os.environ.get("ZC_MUTATE_154", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


def switch(win, lang):
    if MUT:
        # before the fix: only the main window's children were walked
        i18n._CURRENT = lang
        for w in win.findChildren(object):
            try:
                i18n.retranslate_tree(w)
            except Exception:
                pass
        return
    i18n.apply_language(win, lang, app, walk_tops=True)


win = MW.MainWindow()
app.processEvents()
i18n._CURRENT = "en"
i18n.apply_language(win, "en", app, walk_tops=True)
app.processEvents()

sql_dlg = dbclient._SqlTextDialog("definition | التعريف", "select 1", parent=None)
tbl_dlg = dbclient._TableDialog("server status | حالة السيرفر", ["Variable", "Value"],
                                [["Threads_connected", "3"]], note="note", parent=None)
for d in (sql_dlg, tbl_dlg):
    d.show()
app.processEvents()

ck("definition" in sql_dlg.windowTitle(), "0 the dialogs start in English",
   "title=%r" % sql_dlg.windowTitle())

# 1. the language changes while both windows are open
switch(win, "ar")
app.processEvents()

ck(bool(AR.search(sql_dlg.windowTitle())), "1 an open dialog follows the switch (title, row 154)",
   "title=%r" % sql_dlg.windowTitle())
ck(bool(AR.search(tbl_dlg.windowTitle())), "1b the table dialog's title follows too",
   "title=%r" % tbl_dlg.windowTitle())

# 2. row 161: the labels inside those dialogs are Arabic, not just the title
texts = [b.text() for b in sql_dlg.findChildren(type(sql_dlg.view).__mro__[0]) if False]
from PyQt5.QtWidgets import QPushButton, QDialogButtonBox      # noqa: E402
btns = [b.text() for b in sql_dlg.findChildren(QPushButton)]
ck(all(bool(AR.search(t)) for t in btns if t.strip()), "2 every button in the SQL dialog is Arabic",
   "; ".join(btns))
ck(any("نسخ" in t for t in btns), "2b the copy button says نسخ", "; ".join(btns))

# 3. row 163: the stock box's Close label is Arabic in both dialogs
close_tbl = tbl_dlg._bb_close.text() if hasattr(tbl_dlg, "_bb_close") else ""
# the label comes from Qt's own Arabic translation ("أغلق"), not from our pair ("إغلاق");
# either is Arabic, and what the row is about is that it is no longer English "Close"
ck(bool(AR.search(close_tbl)) and "Close" not in close_tbl,
   "3 the table dialog's Close button is Arabic (row 163)", "close=%r" % close_tbl)
close_sql = [t for t in btns if "إغلاق" in t]
ck(bool(close_sql), "3b the SQL dialog's Close button is Arabic", "; ".join(btns))

# 4. and back: both windows return to English without being rebuilt
switch(win, "en")
app.processEvents()
ck("definition" in sql_dlg.windowTitle() and "server status" in tbl_dlg.windowTitle(),
   "4 both open dialogs return to English",
   "sql=%r tbl=%r" % (sql_dlg.windowTitle(), tbl_dlg.windowTitle()))
btns_en = [b.text() for b in sql_dlg.findChildren(QPushButton)]
ck(all(not AR.search(t) for t in btns_en if t.strip()), "4b and their buttons do too", "; ".join(btns_en))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
