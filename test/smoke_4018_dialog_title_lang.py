"""A dialog shown with show() shows one language, not a raw "EN | AR" pair.

The guards split dialogs in exec_, so a dialog that never runs exec_ (a preview,
a non-modal editor) kept both sides on screen. This drives the real thing: a
dialog with a raw pair is shown, and its title and labels are measured in both
languages. The check is proven able to fail by switching the split off and
showing the same dialog again.
"""
import os, sys
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import re
from PyQt5.QtWidgets import QApplication, QDialog, QInputDialog, QLabel
app = QApplication([])
from zcode import i18n

AR = re.compile(r"[\u0600-\u06FF]")
fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


i18n.install_guards()


def build():
    """A dialog built by hand with raw pairs, the way a preview or a small editor
    is built, and shown without exec_ - the shape that kept both languages."""
    d = QInputDialog()
    d.setWindowTitle("rename snippet | غيّر اسم المقتطف")
    d.setLabelText("new name: | الاسم الجديد:")
    d.setTextValue("old name")
    return d, d.findChildren(QLabel)[0]


def pair_left(s):
    return " | " in s and bool(AR.search(s))


# 1) the guard off: the raw pair really reaches the screen (proves the check can fail)
i18n._SHOW_GUARD = False
d, lab = build()
d.show()
app.processEvents()
raw_title, raw_label = d.windowTitle(), lab.text()
ck(pair_left(raw_label), "with the split off the label is a raw pair: " + raw_label)
ck(not pair_left(raw_title),
   "the title is split even with the switch off (setWindowTitle goes through T()): " + raw_title)
d.close()

# 2) the guard on: one language only
i18n._SHOW_GUARD = True
for lang in ("ar", "en"):
    i18n._CURRENT = lang
    d, lab = build()
    d.show()
    app.processEvents()
    title, label = d.windowTitle(), lab.text()
    ck(not pair_left(title), "%s: the title is one language: %s" % (lang, title))
    ck(not pair_left(label), "%s: the label is one language: %s" % (lang, label))
    ck(bool(title.strip()), "%s: the title is not blank" % lang)
    if lang == "ar":
        ck(bool(AR.search(title)), "ar: the title is the Arabic side: " + title)
    else:
        ck(not AR.search(title), "en: the title is the Latin side: " + title)
    d.close()

print("\n%d checks, %d failed" % (len(checks), len(fails)))
sys.exit(1 if fails else 0)
