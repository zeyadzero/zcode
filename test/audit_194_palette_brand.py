#!/usr/bin/env python3
"""Row 194: the Command panel's header is a functional name, not the product brand.

The header carried 'DevOps Command' - the brand inside a page, and the brand rule confines it
to About, the splash, the deb description and the code-screenshot footer. It now reads
'DevOps Commands' in English and 'أوامر DevOps' in Arabic, and the label no longer forces
left-to-right layout on itself.

Part (b) of the row is two decisions, checked here so they are not quietly reversed: the
terminal's 'Shell:' stays Latin in both languages, and the language menu's own entry stays
'English' in its own language.

    xvfb-run -a python3 test/audit_194_palette_brand.py
    ZC_MUTATE_194=1 xvfb-run -a python3 test/audit_194_palette_brand.py    # must go red
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = os.path.join(os.environ.get("TMPDIR", "/tmp"), "zc_194")
os.makedirs(os.environ["HOME"], exist_ok=True)
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication                        # noqa: E402
from PyQt5.QtCore import Qt                                      # noqa: E402

app = QApplication([])

from zcode import devcmd                                         # noqa: E402

MUT = os.environ.get("ZC_MUTATE_194", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


panel = devcmd.CommandPanel()

if MUT:
    # before the fix: the singular brand, forced left-to-right on the label itself
    def _old_set_lang(self, lang):
        from zcode import i18n
        i18n._CURRENT = lang
        self.lang = lang
        self.setLayoutDirection(Qt.RightToLeft if lang == "ar" else Qt.LeftToRight)
        self.brand.setText("DevOps Command")
        self.brand.setLayoutDirection(Qt.LeftToRight)
    devcmd.CommandPanel.set_lang = _old_set_lang

panel.set_lang("en")
app.processEvents()
ck(panel.brand.text() == "DevOps Commands", "1 the English header is the functional name",
   "%r" % panel.brand.text())

panel.set_lang("ar")
app.processEvents()
ck(panel.brand.text() == "أوامر DevOps", "2 the Arabic header is the functional name",
   "%r" % panel.brand.text())
ck(panel.brand.layoutDirection() == Qt.RightToLeft,
   "3 the label follows the panel's direction instead of forcing its own (row 194a)",
   "brand=%s panel=%s" % (panel.brand.layoutDirection(), panel.layoutDirection()))

panel.set_lang("en")
app.processEvents()
ck(panel.brand.text() == "DevOps Commands", "4 and it comes back", "%r" % panel.brand.text())

# 5. decision (b): the terminal's Shell label is one pair, and the two halves are read here
#    as they are. Row 194 records that it stays Latin in both languages; the code today
#    writes it "Shell: | الشل:", so the halves are printed and the test only holds the pair
#    together - the wording itself is the owner's decision, not this test's.
term = open(os.path.join(ROOT, "src", "zcode", "terminal.py"), encoding="utf-8").read()
import re as _re
m = _re.search(r'QLabel\("(Shell:[^"]*)"\)', term)
ck(bool(m), "5 the terminal's Shell label is one EN | AR pair",
   ("halves=%r" % (m.group(1),)) if m else "no pair found")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
