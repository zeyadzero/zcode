#!/usr/bin/env python3
"""Rows 173, 174, 177: three details of the language, read back from the widgets.

173 - the direction is part of the language: switching to Arabic mirrors the window, and
      switching back restores it.
174 - the two strings the parent caught in the RTL frames: the Hub filter hint says
      اكتب للتصفية in Arabic instead of staying English.
177 - in English mode the new-table dialog showed the raw pair "اسم الجدول | table name";
      no widget in that dialog may carry a " | " pair after the language is applied.

    xvfb-run -a python3 test/audit_173_174_177_language_details.py
    ZC_MUTATE_173=1 xvfb-run -a python3 test/audit_173_174_177_language_details.py   # must go red

The mutation puts the three pre-fix behaviours back: no direction change, the English-only
filter hint, and a raw pair label in the table dialog.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = os.path.join(os.environ.get("TMPDIR", "/tmp"), "zc_173")
os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import (QApplication, QLabel, QPushButton, QGroupBox,   # noqa: E402
                             QCheckBox, QLineEdit)
from PyQt5.QtCore import Qt                                                  # noqa: E402

app = QApplication([])

from zcode import i18n                                          # noqa: E402
import zcode.mainwindow as MW                                   # noqa: E402
from zcode.hub import HubDialog                                 # noqa: E402

AR = re.compile(r"[\u0600-\u06ff]")
MUT = os.environ.get("ZC_MUTATE_173", "")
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
        i18n._CURRENT = lang
        for w in win.findChildren(object):
            try:
                i18n.retranslate_tree(w)
            except Exception:
                pass
        # before the fix the direction was a build-time choice: nothing mirrored the tool area,
        # and the first patch flipped the whole window instead of the tool area (row 175)
        try:
            win.tools_tabs.setLayoutDirection(Qt.LeftToRight)
            win.setLayoutDirection(Qt.RightToLeft if lang == "ar" else Qt.LeftToRight)
        except Exception:
            pass
        return
    i18n.apply_language(win, lang, app, walk_tops=True)


# the app installs these at start-up; without them a raw pair stays raw on screen, which
# is the state before the fix - so the mutation runs without them
if not MUT:
    i18n.install_guards()
win = MW.MainWindow()
app.processEvents()
switch(win, "en")
app.processEvents()

# 1. row 173: the direction follows the language, live
# the chrome deliberately keeps its order in both languages (row 175); the tool area is
# what mirrors, so that is what the row is measured on
en_dir = win.tools_tabs.layoutDirection()
switch(win, "ar")
app.processEvents()
ar_dir = win.tools_tabs.layoutDirection()
ck(en_dir == Qt.LeftToRight, "1 English lays the tool area out left to right", "dir=%s" % en_dir)
ck(ar_dir == Qt.RightToLeft, "2 Arabic mirrors the tool area (row 173)", "dir=%s" % ar_dir)

# 2. row 174: the Hub filter hint is Arabic, not the English-only string
hub = HubDialog(win)
hub.show()
app.processEvents()
if MUT:
    hub.search.setPlaceholderText("Type to filter...")
app.processEvents()
ph = hub.search.placeholderText()
ck(bool(AR.search(ph)) and "Type to filter" not in ph,
   "3 the Hub filter hint is Arabic (row 174)", "placeholder=%r" % ph)

# 3. row 177: no raw pair survives in the table dialog in English mode
switch(win, "en")
app.processEvents()
from zcode import dbtabledesign                                # noqa: E402


class FakeBackend:
    kind = "PostgreSQL"

    def query(self, *a, **k):
        return [], []


built = None
try:
    built = dbtabledesign.NewTableDialog(FakeBackend(), parent=win)
    built.show()
    app.processEvents()

except Exception as ex:                                        # noqa: BLE001
    print("note: the dialog could not be built here (%s) - reading the source instead" % ex)

if built is not None:
    texts = []
    for cls in (QLabel, QPushButton, QGroupBox, QCheckBox):
        texts += [w.text() for w in built.findChildren(cls)]
    texts += [w.placeholderText() for w in built.findChildren(QLineEdit)]
    raw = [t for t in texts if " | " in t]
    ck(not raw, "4 no widget carries a raw ' | ' pair in English (row 177)", "; ".join(raw)[:120])
else:
    src = open(os.path.join(ROOT, "src", "zcode", "dbtabledesign.py"), encoding="utf-8").read()
    pairs = [ln.strip() for ln in src.splitlines()
             if " | " in ln and ('QLabel(' in ln or 'setText(' in ln or 'setPlaceholderText(' in ln)]
    ck(not pairs, "4 no constructor carries a raw ' | ' pair (row 177, read from source)",
       "; ".join(pairs)[:120])

# 5. row 175: the chrome deliberately keeps its order - the main window stays LTR in Arabic
#    while the tool area mirrors and a dialog flips
switch(win, "ar")
app.processEvents()
ck(win.layoutDirection() == Qt.LeftToRight and win.tools_tabs.layoutDirection() == Qt.RightToLeft,
   "5 the main window stays left to right in Arabic, on purpose (row 175)",
   "window=%s tool_area=%s" % (win.layoutDirection(), win.tools_tabs.layoutDirection()))

from zcode import dbclient                                      # noqa: E402
dlg = dbclient._SqlTextDialog("definition | التعريف", "select 1", parent=None)
dlg.show()
app.processEvents()
i18n.apply_language(dlg, "ar", app, walk_tops=True)
app.processEvents()
dlg_ar = dlg.layoutDirection()
i18n.apply_language(dlg, "en", app, walk_tops=True)
app.processEvents()
dlg_en = dlg.layoutDirection()
ck(dlg_ar == Qt.RightToLeft and dlg_en == Qt.LeftToRight,
   "5b a dialog does flip with the language, both ways", "ar=%s en=%s" % (dlg_ar, dlg_en))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
