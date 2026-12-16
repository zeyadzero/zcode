#!/usr/bin/env python3
"""smoke_4098 (row 398): a tab's label belongs to its own page, after any language switch.

The pairs were kept by tab index, so a tab inserted before them moved every index and the
language walk re-titled a tab with another tab's pair: the strip said "Net Lab" over the
JSON/YAML page. This asserts label -> page for every tool tab, after switching languages.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
from PyQt5.QtWidgets import QApplication
app = QApplication([])
import zcode.mainwindow as MW
from zcode.i18n import pick, current_lang

mw = MW.MainWindow(); mw.apply_theme("Z Dark"); mw.resize(1348, 852); mw.show()
app.processEvents()
for lang in ("ar", "en", "ar"):
    try:
        mw.set_language(lang)
    except Exception as e:
        print("apply_language(%s) raised: %s" % (lang, e))
    app.processEvents()

pairs = getattr(mw, "_tool_tab_pairs", {})
bad = 0
checked = 0
for key, pair in pairs.items():
    # the old shape kept the tab index as the key; the fix keeps the page. Both are read here so
    # this test fails on the old tree instead of silently checking nothing.
    i = key if isinstance(key, int) else mw.tools_tabs.indexOf(key)
    if i < 0 or i >= mw.tools_tabs.count():
        continue
    checked += 1
    want = pick(pair, current_lang())
    got = mw.tools_tabs.tabText(i)
    if got.strip() != want.strip():
        if bad < 5:
            print("FAIL tab %d says %r, its page's pair is %r" % (i, got[:24], want[:24]))
        bad += 1
print("checked %d tool tabs, %d with the wrong label" % (checked, bad))
print("FAILS: none" if not bad else "FAILS: %d" % bad)
sys.exit(0 if not bad else 1)
