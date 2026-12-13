# -*- coding: utf-8 -*-
"""Where does Arabic text get drawn, and does that place know about direction?

Row 60/73 follow-up. The app keeps its chrome left-to-right and mirrors the tool
area and the dialogs in Arabic (i18n.apply_direction), and it forces a handful of
widget classes to stay left-to-right because they hold code (`i18n._keeps_ltr`).
A QPlainTextEdit or a QTextEdit therefore never mirrors - which is right for a
terminal and wrong for a page of Arabic prose. This walks every tool tab in
Arabic and lists every such widget that actually holds Arabic, so the places
that need the per-block direction are named instead of guessed.

Usage:  xvfb-run -a python3 test/audit_arabic_text_places.py
Writes /tmp/arabic_places.json and prints one line per place.
"""
import os
import re
import sys
import json
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import (QApplication, QPlainTextEdit, QTextEdit,  # noqa: E402
                             QLabel, QLineEdit, QComboBox, QTabWidget)

app = QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402
from zcode import i18n  # noqa: E402

AR = re.compile(r"[\u0600-\u06ff]")

w = MainWindow()
w._offer_recovery = lambda: None
try:
    w.recovery.clear_all()
except Exception:
    pass
w.resize(1500, 950)
w.show()
w.set_language("ar")


def settle(tabs, seconds=6.0):
    t0 = time.time()
    prev = None
    while time.time() - t0 < seconds:
        app.processEvents()
        try:
            now = (tabs.count(), tuple(tabs.tabText(i) for i in range(tabs.count())))
        except Exception:
            break
        if now == prev and now[0]:
            return True
        prev = now
        time.sleep(0.2)
    return False


places = []


def scan(where, root):
    for wd in root.findChildren(QPlainTextEdit) + root.findChildren(QTextEdit):
        cls = type(wd).__name__
        body = wd.toPlainText() if hasattr(wd, "toPlainText") else ""
        ph = wd.placeholderText() if hasattr(wd, "placeholderText") else ""
        obj = wd.objectName() or "-"
        ar_body = bool(AR.search(body or ""))
        ar_ph = bool(AR.search(ph or ""))
        # what the widget holds, as far as this run can see it
        sample = (body or ph or "").strip().replace("\n", " ⏎ ")[:70]
        places.append(dict(where=where, cls=cls, object=obj, arabic=(ar_body or ar_ph),
                           arabic_content=ar_body, arabic_placeholder=ar_ph,
                           forced_ltr=bool(i18n._keeps_ltr(wd)), sample=sample))
    for wd in root.findChildren(QLabel):
        t = wd.text() or ""
        if AR.search(t) and i18n._keeps_ltr(wd):
            places.append(dict(where=where, cls=type(wd).__name__, object=wd.objectName() or "-",
                               arabic=True, forced_ltr=True, sample=t.strip()[:70]))


for label, tabs in (("tools", w.tools_tabs), ("bottom", w.bottom_tabs)):
    settle(tabs)
    for i in range(tabs.count()):
        name = "%s[%d]:%s" % (label, i, tabs.tabText(i))
        page = tabs.widget(i)
        if page is None:
            continue
        scan(name, page)
        app.processEvents()

json.dump(places, open("/tmp/arabic_places.json", "w"), ensure_ascii=False, indent=1)

bad = [p for p in places if p["arabic"] and p["forced_ltr"]]
content = [p for p in bad if p["arabic_content"]]
ph_only = [p for p in bad if not p["arabic_content"]]
print("\n%d text widgets walked; %d hold Arabic inside a left-to-right widget "
      "(%d with Arabic CONTENT, %d with an Arabic PLACEHOLDER only)"
      % (len(places), len(bad), len(content), len(ph_only)))
print("\n-- Arabic content:")
for p in content:
    print("  %-26s %-16s %r" % (p["where"][:26], p["cls"], p["sample"][:52]))
print("\n-- Arabic placeholder only:")
for p in ph_only:
    print("  %-26s %-16s %r" % (p["where"][:26], p["cls"], p["sample"][:52]))
print("\nRESULT places=%d arabic_in_ltr=%d content=%d placeholder_only=%d"
      % (len(places), len(bad), len(content), len(ph_only)))
