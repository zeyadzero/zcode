"""Row 238 -- the Severity header is not elided, measured by its drawn ink in both languages.

The row: the first column of the scan tree had to show "Severity | الخطورة" whole in both
languages, and the check had to measure the ink the header actually draws, not the column width.
This builds the panel, applies each language, and compares the header's own font metrics with the
column it is drawn in.

Run: xvfb-run -a python3 test/test_rows_238_header_ink.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import securityscan, i18n  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


panel = securityscan.SecurityScanPanel()
panel.resize(1100, 700)
panel.show()
app.processEvents()

for lang in ("en", "ar"):
    i18n.apply_language(panel, lang)
    app.processEvents()
    head = panel.tree.header()
    item = panel.tree.headerItem()
    for col in range(head.count()):
        text = item.text(col)
        ink = head.fontMetrics().horizontalAdvance(text)
        width = head.sectionSize(col)
        print("   [%s] col %d %-24r ink=%d width=%d" % (lang, col, text, ink, width))
        check("238 [%s] col %d shows its whole header" % (lang, col), width >= ink + 6, True,
              extra="ink=%d width=%d" % (ink, width))

# the severity column is the one the row is about: its words must be on screen in Arabic
i18n.apply_language(panel, "ar")
app.processEvents()
head = panel.tree.header()
text0 = panel.tree.headerItem().text(0)
print("   arabic header 0: %r" % text0)
check("238 the severity header is Arabic in Arabic mode", any("\u0600" <= ch <= "\u06ff" for ch in text0), True)
check("238 and it fits its column", head.sectionSize(0) >= head.fontMetrics().horizontalAdvance(text0) + 6, True)

panel.close()
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
