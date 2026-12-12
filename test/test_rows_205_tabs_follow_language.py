"""Row 205 -- the tab labels that are built after a language switch must still follow it.

The row's remaining gap: four addTab labels belong to tabs built after a switch and were said to
stay in the language of the moment they were built. This walks the real window in Arabic and in
English and compares every tool tab's own label, then every inner tab's label, so a tab that does
not follow is named instead of assumed.

Run: xvfb-run -a python3 test/test_rows_205_tabs_follow_language.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QSettings  # noqa: E402
from PyQt5.QtWidgets import QApplication, QTabWidget  # noqa: E402

app = QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402

AR = re.compile(r"[\u0600-\u06FF]")
BIDI = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069]")

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-64s %s  %s %s" % (name, "OK " if ok else "FAIL", got, extra))
    if not ok:
        fails.append(name)


st = QSettings("Zeyad", "Z Code")
st.setValue("hub_detached", [])
st.setValue("pins/list", "[]")
# the bug only shows when the app STARTS in Arabic and is switched to English: a tab labelled
# through T(pair) at build time keeps the half it was built with. Pin the start language.
st.setValue("lang", "ar")
st.sync()
w = MainWindow(); w.resize(1400, 900); w.show(); app.processEvents()


def labels(lang):
    w.set_language(lang); app.processEvents()
    out = []
    for i in range(w.tools_tabs.count()):
        w.tools_tabs.setCurrentIndex(i); app.processEvents()
        out.append(BIDI.sub("", w.tools_tabs.tabText(i)))
        page = w.tools_tabs.widget(i)
        for tw in page.findChildren(QTabWidget):
            for j in range(tw.count()):
                out.append(BIDI.sub("", tw.tabText(j)))
    return out


ar = labels("ar")
en = labels("en")
print("   tab labels collected: %d in Arabic, %d in English" % (len(ar), len(en)))
check("205 the same number of tabs in both languages", len(ar), len(en))

# a label that follows the language either carries Arabic in Arabic mode or is a name that is the
# same in both (Git, JWT, PDF, SQL ...). What must never happen is a label that is English-only in
# Arabic mode while its English twin is the same string - that is a tab stuck in one language.
ALLOW = {"Google Cloud"}   # product names: the same words in both languages by design
stuck = []
for i, (a, e) in enumerate(zip(ar, en)):
    if a == e and re.search(r"[A-Za-z]", a) and not AR.search(a):
        if len(a.split()) >= 2 and a not in ALLOW:   # "Git"/"JWT" are names; "save query" is a label
            stuck.append((i, a))
print("   labels identical in both languages with two or more Latin words: %r" % stuck[:12])
check("205 no multi-word label is stuck in one language", stuck, [])

arabic_in_en = [x for x in en if AR.search(x)]
print("   Arabic labels still present in English mode: %r" % arabic_in_en[:8])
check("205 nothing stays Arabic in English mode", arabic_in_en, [])

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
