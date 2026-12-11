"""Row 47 -- auto-update: Later remembers the release, checks record their time, a manual
check still shows the release.

Driven on the real MainWindow (offscreen): the banner is what the user sees, so the test
reads the banner's visibility and the stored setting, not a helper's return value.

Run: xvfb-run -a python3 test/test_rows_47.py
"""
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
home = tempfile.mkdtemp(prefix="row47-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(home, "cfg")
os.makedirs(os.environ["XDG_CONFIG_HOME"], exist_ok=True)
os.environ["HOME"] = home
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QMessageBox  # noqa: E402
from PyQt5.QtCore import QSettings  # noqa: E402

app = QApplication([])
from zcode import dbmigrate, updater  # noqa: E402
dbmigrate.preview_migration = lambda *a, **k: []
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)

fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


st = QSettings("Zeyad", "Z Code")
st.clear()
st.sync()

# ---- the settings half: the release the user pressed Later on, and the check time ----
updater.set_repo(st, "zeyad/z-code")
check("47 updates are enabled with a repo", updater.updates_enabled(st), True)
updater.set_last_check(st, time.time() - 25 * 3600)
check("47 a check 25h ago is due", updater.auto_due(st), True)
updater.set_last_check(st, time.time() - 3600)
check("47 a check 1h ago is not due", updater.auto_due(st), False)
check("47 the check time was recorded", abs(updater.last_check(st) - (time.time() - 3600)) < 5, True)

updater.set_skipped(st, "v3.93.0")
check("47 the skipped tag is stored", updater.skipped_tag(st), "v3.93.0")
st.sync()
check("47 and it survives a reload", updater.skipped_tag(QSettings("Zeyad", "Z Code")), "v3.93.0")
check("47 a newer tag is newer", updater.is_newer("v3.93.0", "3.92.16"), True)
check("47 the same tag is not newer", updater.is_newer("v3.92.16", "3.92.16"), False)

# ---- the window half: Later hides the banner; a manual check still reports the release ----
from zcode.mainwindow import MainWindow  # noqa: E402
from zcode import confirm  # noqa: E402

w = MainWindow(home)
w.resize(1200, 800)
w.show()          # isVisible() is False on a window that was never shown
app.processEvents()

info = {"tag": "v3.93.0", "latest": False, "notes": "notes",
        "deb_asset": {"name": "z-code_3.93.0_all.deb", "url": "http://127.0.0.1:9/x.deb"},
        "sha_asset": {"name": "z-code_3.93.0_all.deb.sha256", "url": "http://127.0.0.1:9/x.sha256"}}
seen = []
confirm.notice = lambda *a, **k: seen.append(("notice", a[1] if len(a) > 1 else ""))
confirm.ask = lambda *a, **k: False          # he declines the install, so nothing is downloaded

# automatic check, after Later on this release: nothing is shown
w._update_manual = False
w._update_on_result(dict(info))
app.processEvents()
check("47 automatic check after Later: banner hidden", w.update_banner.isVisible(), False)
check("47 automatic check after Later: no dialog", len(seen), 0)

# manual check for the same release: it is reported again
w._update_manual = True
w._update_on_result(dict(info))
app.processEvents()
check("47 manual check still shows the release", w.update_banner.isVisible(), True)
check("47 and the label names it", "v3.93.0" in w.update_label.text(), True)

# pressing Later stores it and hides the banner
w._update_later()
app.processEvents()
check("47 Later hides the banner", w.update_banner.isVisible(), False)
check("47 Later stored the tag", updater.skipped_tag(QSettings("Zeyad", "Z Code")), "v3.93.0")
check("47 the check time moved forward", (time.time() - updater.last_check(QSettings("Zeyad", "Z Code"))) < 60, True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
