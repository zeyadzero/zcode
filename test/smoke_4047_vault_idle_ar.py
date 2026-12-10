"""Row 25: the two things that were UNPROVEN - the idle auto-lock and the clipboard.

The idle lock is driven for real: the timer is shortened to 60 ms, the vault is
unlocked, and the test waits for the timer to fire on its own. The clipboard is
read back with QApplication.clipboard(), so the value on it is the evidence.
"""
import os
import re
import sys
import tempfile
import time

home = tempfile.mkdtemp(prefix="zc-4047-home-")
os.environ["HOME"] = home
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import i18n, vaultpanel  # noqa: E402
from zcode.vaultpanel import VaultPage  # noqa: E402

AR = re.compile(u"[\u0600-\u06ff]")
fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    if not ok:
        fails.append(what)
        print("FAIL", what)


i18n._CURRENT = "ar"
panel = VaultPage()
panel.store.path = os.path.join(home, "vault.enc")
panel.store.create("master-password-123")
panel.store.add("github", "ghp_SECRET_VALUE", "work")
panel.store.save()
panel._refresh()
ck(not panel.store.locked(), "vault starts unlocked after create")

# --- clipboard read-back
panel.table.selectRow(0)
panel.copy_entry()
app.processEvents()
ck(QApplication.clipboard().text() == "ghp_SECRET_VALUE",
   "clipboard carries the value (%r)" % QApplication.clipboard().text())
ck(bool(AR.search(panel.status.text())) and "copied" not in panel.status.text(),
   "status after copy is Arabic (%r)" % panel.status.text())
ck("github" in panel.status.text(), "status names the entry")

# --- idle auto-lock, driven by the real timer
vaultpanel.IDLE_MS = 60
panel._touch()
ck(panel.timer.isActive(), "idle timer armed")
deadline = time.time() + 5
while time.time() < deadline and not panel.store.locked():
    app.processEvents()
    time.sleep(0.02)
ck(panel.store.locked(), "vault locked itself when the timer fired")
ck(panel.timer.isActive() is False, "timer stops once locked")
ck(bool(AR.search(panel.status.text())), "status after idle lock is Arabic (%r)" % panel.status.text())
ck("5" in panel.status.text(), "status says how many minutes (%r)" % panel.status.text())
ck("دقائق" in panel.status.text(), "the count takes the plural of five, not the singular (%r)" % panel.status.text())
ck(panel.body.isVisible() is False, "entries hidden after the idle lock")
ck(" | " not in panel.pw.placeholderText() and bool(AR.search(panel.pw.placeholderText())),
   "the unlock field asks in one language (%r)" % panel.pw.placeholderText())
ck(" | " not in panel.unlock_btn.text() and bool(AR.search(panel.unlock_btn.text())),
   "the unlock button says one language (%r)" % panel.unlock_btn.text())

# a locked vault does not arm the timer again
panel._touch()
ck(not panel.timer.isActive(), "no timer while locked")

print("status at idle lock: %r" % panel.status.text())
if os.environ.get("SHOT"):
    app.processEvents(); time.sleep(0.3)
    import subprocess; subprocess.run(["scrot", "-o", os.environ["SHOT"]])
i18n._CURRENT = "en"
print("%d checks, %d failed" % (len(checks), len(fails)))
sys.exit(1 if fails else 0)
