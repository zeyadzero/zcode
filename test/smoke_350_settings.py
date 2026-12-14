#!/usr/bin/env python3
"""Smoke for 3.50: bilingual stock buttons, settings dialog, keybinding editor."""
import os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication, QMessageBox
from PyQt5.QtCore import QSettings

from zcode.i18n import install_guards, apply_language
install_guards()

fails = []


def chk(cond, name):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


app = QApplication([])
from zcode.mainwindow import MainWindow
from zcode.i18n import relabel_std_buttons

w = MainWindow(tempfile.mkdtemp())

# --- bilingual stock buttons (the 3.50 sweep) -------------------------------
box = QMessageBox(QMessageBox.Question, "t", "text", QMessageBox.Yes | QMessageBox.No, w)
apply_language(w, "ar")
relabel_std_buttons(box)
chk(box.button(QMessageBox.Yes).text() == "نعم" and box.button(QMessageBox.No).text() == "لا",
    "AR mode stock buttons are نعم/لا")
apply_language(w, "en")
relabel_std_buttons(box)
chk(box.button(QMessageBox.Yes).text() == "Yes" and box.button(QMessageBox.No).text() == "No",
    "EN mode stock buttons are Yes/No")
chk(getattr(QMessageBox.exec_, "__name__", "") == "_exec_bilingual_buttons",
    "exec_ relabels on every dialog")

# the 3.50 hole: C++ statics bypass Python patches, so they are rebuilt in
# Python; capture the box via a stubbed exec_ and check its buttons
captured = {}

def _stub_exec(self):
    captured["box"] = self
    return QMessageBox.No

_real_exec = QMessageBox.exec_
QMessageBox.exec_ = _stub_exec
try:
    apply_language(w, "ar")
    r = QMessageBox.question(w, "Z Code", "الملف متغير. تقفله؟ | Close without saving?",
                             QMessageBox.Yes | QMessageBox.No)
    b = captured["box"]
    chk(r == QMessageBox.No and b.button(QMessageBox.Yes).text() == "نعم"
        and b.button(QMessageBox.No).text() == "لا",
        "static question() in AR: نعم/لا buttons")
    chk("|" not in b.text() and "غير" in b.text(), "static question() text is split")
    apply_language(w, "en")
    QMessageBox.question(w, "Z Code", "الملف متغير. تقفله؟ | Close without saving?",
                         QMessageBox.Yes | QMessageBox.No)
    b2 = captured["box"]
    chk(b2.button(QMessageBox.Yes).text() == "Yes", "static question() in EN: Yes/No buttons")
    chk("Close without saving?" in b2.text(), "static question() EN text")
finally:
    QMessageBox.exec_ = _real_exec

# late-built dialogs split at open
d = __import__("PyQt5.QtWidgets", fromlist=["QDialog", "QLabel"]).QDialog(w)
from PyQt5.QtWidgets import QLabel, QVBoxLayout, QPushButton
lay = QVBoxLayout(d)
lab = QLabel("theme | السمة:")
btn = QPushButton("close | اقفل")
lay.addWidget(lab); lay.addWidget(btn)
from PyQt5.QtCore import QTimer
QTimer.singleShot(150, d.accept)
apply_language(w, "en")
d.exec_()
chk(lab.text() == "theme" and btn.text() == "close", "QDialog.exec_ splits constructor pairs (EN)")
d2 = __import__("PyQt5.QtWidgets", fromlist=["QDialog"]).QDialog(w)
lay2 = QVBoxLayout(d2)
lab2 = QLabel("theme | السمة:")
lay2.addWidget(lab2)
QTimer.singleShot(150, d2.accept)
apply_language(w, "ar")
d2.exec_()
chk(lab2.text() == "السمة:", "QDialog.exec_ splits constructor pairs (AR)")
apply_language(w, "en")

# --- shortcut registry --------------------------------------------------------
from zcode.settingspanel import SHORTCUT_TABLE, SettingsDialog

chk(len(w._shortcut_objs) == len(SHORTCUT_TABLE) >= 24, "every shortcut registered")
chk(w._shortcut_objs["fullscreen"].key().toString() == "Ctrl+F11", "default sequence loaded")
w.rebind_shortcut("fullscreen", "Ctrl+Alt+F")
chk(w._shortcut_objs["fullscreen"].key().toString() == "Ctrl+Alt+F", "rebind applies live")
chk(str(QSettings("Zeyad", "Z Code").value("shortcut/fullscreen")) == "Ctrl+Alt+F",
    "rebind persisted")
w2 = MainWindow(tempfile.mkdtemp())
chk(w2._shortcut_objs["fullscreen"].key().toString() == "Ctrl+Alt+F", "override survives restart")
w2.reset_shortcuts()
chk(w2._shortcut_objs["fullscreen"].key().toString() == "Ctrl+F11", "reset restores defaults")
chk(str(QSettings("Zeyad", "Z Code").value("shortcut/fullscreen", "")) in ("", "Ctrl+F11"),
    "reset clears the override")

# --- settings dialog -----------------------------------------------------------
w2.set_language("en")
dlg = SettingsDialog(w2)
chk(dlg.theme.currentText() == w2.mode, "theme combo starts on the current theme")
import zcode.theme as th
other_theme = [t for t in th.THEMES if t != w2.mode][0]
dlg.theme.setCurrentText(other_theme)
chk(w2.mode == other_theme, "theme applies live")
dlg.zoom.setValue(4)
chk(w2.editor_zoom == 4, "zoom applies live")
chk(all(ed.SendScintilla(ed.SCI_GETZOOM) == 4 for ed in w2._all_editors()),
    "zoom reaches open editors")
dlg.autosave.setChecked(True)
chk(w2._autosave_on is True and w2._autosave_timer.isActive(), "autosave on")
dlg.autosave.setChecked(False)
chk(w2._autosave_on is False and not w2._autosave_timer.isActive(), "autosave off")
dlg.render_ws.setChecked(True)
chk(w2._render_ws is True, "render whitespace on")
from PyQt5.Qsci import QsciScintilla
if w2.current_editor() is None:
    w2.new_tab()
ed_ws = w2.current_editor()
chk(ed_ws is not None and ed_ws.whitespaceVisibility() == QsciScintilla.WsVisible,
    "render whitespace reaches the editor (WsVisible enum)")
dlg.render_ws.setChecked(False)
chk(ed_ws is not None and ed_ws.whitespaceVisibility() == QsciScintilla.WsInvisible,
    "render whitespace off again")
dlg.render_ws.setChecked(True)
dlg.lang.setCurrentIndex(dlg.lang.findData("ar"))
chk(w2.lang == "ar", "language applies live")
dlg.lang.setCurrentIndex(dlg.lang.findData("en"))
edit = dlg._edits["fullscreen"]
chk(edit.keySequence().toString() == "Ctrl+F11", "keybinding editor shows current sequence")
from PyQt5.QtGui import QKeySequence
edit.setKeySequence(QKeySequence("Ctrl+F12"))
chk(w2._shortcut_objs["fullscreen"].key().toString() == "Ctrl+F12", "editor capture rebinds live")
w2.reset_shortcuts()

# --- menu entry ------------------------------------------------------------------
def _all_actions(menu):
    out = []
    for a in menu.actions():
        out.append(a.text())
        if a.menu() is not None:
            out.extend(_all_actions(a.menu()))   # the settings entry sits one submenu down
    return out


acts = _all_actions(w2.menuBar())
# the menu is bilingual until the guards split it, and this window was switched to
# Arabic a few lines up - so an exact "Settings" can never match here. Either side.
chk(any(("Settings" in t) or ("الإعدادات" in t) for t in acts), "Settings menu item exists")

print("FAILS: " + (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
