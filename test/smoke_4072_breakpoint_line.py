"""Row 205: the breakpoint dialog says "سطر 12" in an Arabic session, not "Line 12".

The dialog is built after the language is known, so T() at creation is the right call -
but "Line %d" had one language and no pair, so it could only ever be English. Both sides
carry the %d now.

Run: python3 test/smoke_4072_breakpoint_line.py
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication, QDialog, QLabel

app = QApplication.instance() or QApplication([])

from zcode.mainwindow import MainWindow

fails, checks = [], []


def check(name, ok, detail=""):
    checks.append((name, ok, detail))
    if not ok:
        fails.append(name)


w = MainWindow()
w._offer_recovery = lambda: None
try:
    w.recovery.clear_all()
except Exception:
    pass
w.show()
for _ in range(40):
    app.processEvents()

seen = {}


def grab_and_close(tag):
    def f():
        d = QApplication.activeModalWidget()
        if d is None:
            for t in app.topLevelWidgets():
                if isinstance(t, QDialog) and t.isVisible():
                    d = t
                    break
        if d is None:
            seen[tag] = None
            return
        labels = [l.text() for l in d.findChildren(QLabel) if l.text().strip()]
        seen[tag] = {"title": d.windowTitle(), "labels": labels}
        d.reject()
    return f


ed = None
for cand in ("current_editor", "editor"):
    obj = getattr(w, cand, None)
    if callable(obj):
        try:
            ed = obj()
        except Exception:
            ed = None
    elif obj is not None:
        ed = obj
    if ed is not None and hasattr(ed, "edit_breakpoint"):
        break
check("an editor with the breakpoint dialog was found", ed is not None, type(ed).__name__)

for lang in ("ar", "en"):
    if getattr(w, "lang", "en") != lang:
        w.toggle_language()
    for _ in range(40):
        app.processEvents()
    QTimer.singleShot(80, grab_and_close(lang))
    try:
        ed.edit_breakpoint(w)
    except Exception as exc:
        seen[lang] = {"error": str(exc)}

ar = seen.get("ar") or {}
en = seen.get("en") or {}
ar_labels = " | ".join(ar.get("labels") or [])
en_labels = " | ".join(en.get("labels") or [])
check("the Arabic dialog names the line in Arabic", "سطر" in ar_labels and "Line " not in ar_labels,
      ar_labels[:80])
check("the English dialog names the line in English", "Line " in en_labels and "سطر" not in en_labels,
      en_labels[:80])
check("the line number survives the pair", "1" in ar_labels or "2" in ar_labels, ar_labels[:60])

# the counter itself, so the number in the row can never drift again: every T() inside a
# widget constructor carries a pair, or it can never follow a language switch.
import glob
import re


def single_language_constructor_strings():
    widgets = ("QLabel", "QPushButton", "QCheckBox", "QRadioButton", "QGroupBox",
               "QToolButton", "QAction", "QLineEdit", "QComboBox", "QTabWidget", "QDialog")
    out = []
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "zcode")
    for f in sorted(glob.glob(os.path.join(root, "*.py"))):
        src = open(f, encoding="utf-8").read()
        for m in re.finditer(r"\bT\(", src):
            i, depth, j = m.end(), 1, m.end()
            while j < len(src) and depth:
                c = src[j]
                if c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                elif c in "\"'":
                    q = c
                    j += 1
                    while j < len(src) and src[j] != q:
                        if src[j] == "\\":
                            j += 1
                        j += 1
                j += 1
            text = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', src[i:j - 1]))
            if not text.strip() or "|" in text:
                continue
            head = src[src.rfind("\n", 0, m.start()) + 1:m.start()]
            if any(("%s(" % w) in head for w in widgets):
                out.append("%s:%d %r" % (os.path.basename(f), src.count("\n", 0, m.start()) + 1, text[:40]))
    return out


left = single_language_constructor_strings()
check("no widget constructor is built from a single-language string", not left, str(left[:3]))

# and a label whose whole text is one Arabic sentence with no pair: in an English session
# it would print Arabic (found at dbclient.py:3536, "المعاملات: ", while measuring row 62).
AR = re.compile(r"[\u0600-\u06FF]")


def arabic_only_labels():
    out = []
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "zcode")
    for f in sorted(glob.glob(os.path.join(root, "*.py"))):
        src = open(f, encoding="utf-8").read()
        for m in re.finditer(r"\bT\(", src):
            i, depth, j = m.end(), 1, m.end()
            while j < len(src) and depth:
                c = src[j]
                if c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                elif c in "\"'":
                    q = c
                    j += 1
                    while j < len(src) and src[j] != q:
                        if src[j] == "\\":
                            j += 1
                        j += 1
                j += 1
            text = "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', src[i:j - 1]))
            if "|" in text or not AR.search(text) or re.search(r"[A-Za-z]", text):
                continue
            head = src[src.rfind("\n", 0, m.start()) + 1:m.start()]
            if any(k in head for k in ("setText(", "setPlaceholderText(", "setWindowTitle(", "addTab(")):
                out.append("%s:%d %r" % (os.path.basename(f), src.count("\n", 0, m.start()) + 1, text[:40]))
    return out


ar_only = arabic_only_labels()
check("no label is one Arabic sentence with no English side", not ar_only, str(ar_only[:3]))

ok = sum(1 for _n, o, _d in checks if o)
for name, o, detail in checks:
    print(("PASS " if o else "FAIL ") + name + (("  [" + detail + "]") if detail else ""))
print("checks: %d | green: %d | red: %d" % (len(checks), ok, len(checks) - ok))
sys.exit(0 if not fails else 1)
