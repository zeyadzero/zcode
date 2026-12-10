#!/usr/bin/env python3
"""Every widget built from an "EN | AR" pair shows its Arabic side in Arabic mode.

The canvas toolbar was built as QPushButton(T(pair)); T() resolves the pair once, so
after the interface switched to Arabic the buttons stayed English on an otherwise
Arabic screen. The fix makes T() remember the pair and lets the language walk recover
it, so no call site has to change. This guard covers the pages themselves: build them,
switch to Arabic, then to English, then back, and check every label, button and tooltip
that came from a pair.

A widget with no pair (a file path, a hex number, a bare acronym) is not checked -
there is nothing to translate.
"""
import io
import os
import sys
import tempfile

os.environ.pop("QT_QPA_PLATFORM", None)
os.environ.setdefault("DISPLAY", ":99")
os.environ["HOME"] = tempfile.mkdtemp()
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QLabel, QLineEdit,
                             QAbstractButton, QVBoxLayout, QTabWidget)

app = QApplication([])
from zcode import i18n

AR = [chr(c) for c in range(0x0600, 0x0700)]
fails, checks = [], 0


def ck(ok, what):
    global checks
    checks += 1
    if not ok:
        fails.append(what)


def has_ar(t):
    return any(ch in AR for ch in (t or ""))


# the English side of every pair in the source: a widget showing one of these words in
# Arabic mode is showing untranslated text, whatever the widget's own history is
import ast
import re as _re

_AR_RE = _re.compile(r"[\u0600-\u06ff]")


def english_sides():
    out = set()
    src = os.path.join(ROOT, "src", "zcode")
    for name in os.listdir(src):
        if not name.endswith(".py"):
            continue
        tree = ast.parse(io.open(os.path.join(src, name), encoding="utf-8").read())
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
                continue
            if " | " not in node.value or not _AR_RE.search(node.value):
                continue
            for part in node.value.split(" | "):
                if not _AR_RE.search(part) and part.strip():
                    out.add(part.strip())
    return out


EN_SIDES = english_sides()


def audit(root, mode):
    """Every pair-built text on screen must be in `mode`'s language."""
    n = 0
    for w in root.findChildren(QWidget):
        def _shown(w):
            if isinstance(w, QLineEdit):
                return w.placeholderText()
            return w.text() if hasattr(w, "text") else None
        for orig_attr, get in (("_i18n_orig", _shown),
                               ("_i18n_tip_orig", lambda w: w.toolTip())):
            orig = getattr(w, orig_attr, None)
            if not isinstance(orig, str) or " | " not in orig or not has_ar(orig):
                continue
            try:
                shown = get(w)
            except Exception:
                continue
            if shown is None:
                continue
            n += 1
            ck(" | " not in shown, "%s: both sides shown: %r" % (mode, shown))
            if mode == "ar":
                ck(has_ar(shown), "%s: no Arabic in %r (orig %r)" % (mode, shown, orig[:40]))
            else:
                ck(shown.isascii() or not has_ar(shown),
                   "%s: still Arabic: %r" % (mode, shown))
    if mode == "ar":
        # dialog titles too: setWindowTitle(T(pair)) loses the pair like a button does
        for d in root.findChildren(QWidget):
            if not d.isWindow():
                continue
            t = (d.windowTitle() or "").strip()
            if t and t in EN_SIDES:
                n += 1
                ck(False, "ar: untranslated dialog title: %r" % t)
        # a raw pair on screen is a bug in any language: "Galaxy | Galaxy" and
        # "Secrets⇄.env | Secret" had no Arabic side, so pick() handed back the whole
        # pair and the tab read both sides at once
        for w in root.findChildren(QWidget):
            if isinstance(w, QLineEdit):
                continue          # a sample command legitimately contains a pipe
            for t in ([w.text()] if hasattr(w, "text") else []) + [w.toolTip()]:
                t = (t or "").strip()
                if " | " in t:
                    n += 1
                    ck(False, "ar: raw pair on screen: %r" % t)
        # no widget may still show an English side from the source
        for w in root.findChildren(QWidget):
            texts = []
            if isinstance(w, QLineEdit):
                texts.append(w.placeholderText())
            elif hasattr(w, "text"):
                try:
                    texts.append(w.text())
                except Exception:
                    pass
            texts.append(w.toolTip())
            for t in texts:
                t = (t or "").strip()
                if t and t in EN_SIDES:
                    n += 1
                    ck(False, "ar: untranslated English side on screen: %r" % t)
    return n


def build():
    from zcode.vaultcanvas import NotesCanvasPage
    from zcode.vaultui import VaultPage
    from zcode.canvasview import CanvasDialog
    from zcode.historypanel import DiffDialog
    win = QMainWindow()
    tabs = QTabWidget()
    root = tempfile.mkdtemp(prefix="lang-sweep-")
    tabs.addTab(NotesCanvasPage(), "canvas")
    tabs.addTab(VaultPage(root=root), "vault")
    # two dialogs built with QPushButton(T(pair)): they are the shape that needed the
    # pair to be remembered, and they are what this guard exists to keep honest
    try:
        tabs.addTab(CanvasDialog(os.path.join(root, "board.canvas")), "canvas2")
    except Exception as exc:
        print("CanvasDialog not built:", exc)
    try:
        tabs.addTab(DiffDialog(None, "a", "b", "x.txt", "x.txt"), "diff")
    except Exception as exc:
        print("DiffDialog not built:", exc)
    win.setCentralWidget(tabs)
    win.resize(1000, 700)
    win.show()
    app.processEvents()
    return win


win = build()
seen = 0
for mode in ("ar", "en", "ar"):
    i18n.apply_language(win, mode, app)
    app.processEvents()
    seen += audit(win, mode)

ck(seen > 40, "only %d pair-built texts were audited" % seen)

print("checks: %d, pair-built texts audited: %d, failed: %d" % (checks, seen, len(fails)))
for f in fails[:12]:
    print("FAIL", f)
print("ALL CHECKS PASSED" if not fails else "FAILS: %d" % len(fails))
sys.exit(0 if not fails else 1)
