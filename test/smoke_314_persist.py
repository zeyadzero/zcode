"""3.12.0 persistence contract (Zeyad, 7:30-7:31 PM):
- fresh install starts ENGLISH
- switching to Arabic persists across restarts
- theme choice persists across restarts (already implemented - verify)
- editor font/line zoom persists across restarts (already implemented - verify)
Simulates restarts by building a second MainWindow on the same isolated
QSettings store.
"""
import os
import sys
import tempfile

os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="zc-persist-")
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from zcode.mainwindow import MainWindow, DEFAULT_THEME  # noqa: E402

fails = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " - " + name)
    if not cond:
        fails.append(name)


def fresh_window():
    mw = MainWindow()
    app.processEvents()
    return mw


# --- session 1: fresh profile ---
mw1 = fresh_window()
check("fresh install starts in English", mw1.lang == "en")
check("fresh install starts on default theme", mw1.mode == DEFAULT_THEME)
check("fresh install starts at zoom 0", mw1.editor_zoom == 0)

# user changes all three
mw1.toggle_language()                       # -> Arabic
other = "Z Light" if DEFAULT_THEME != "Z Light" else "Dracula"
mw1.apply_theme(other)
mw1.zoom(3)
mw1._save_settings()
mw1.deleteLater()
app.processEvents()

# --- session 2: restart on the same store ---
mw2 = fresh_window()
check("Arabic choice persists across restart", mw2.lang == "ar")
check("theme choice persists across restart", mw2.mode == other)
check("editor zoom persists across restart", mw2.editor_zoom == 3)
ed = mw2.current_editor()
if ed is not None:
    z = ed.SendScintilla(ed.SCI_GETZOOM)
    check("zoom actually applied to editor surface", z == 3)
mw2.deleteLater()
app.processEvents()

# --- session 3: switching back to English persists too ---
mw3 = fresh_window()
mw3.toggle_language()                       # -> English again
mw3._save_settings()
mw3.deleteLater()
app.processEvents()
mw4 = fresh_window()
check("switch back to English persists", mw4.lang == "en")
mw4.deleteLater()
app.processEvents()

print("PASS" if not fails else "FAIL - %d checks" % len(fails))
sys.exit(1 if fails else 0)
