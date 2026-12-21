#!/usr/bin/env python3
"""smoke_3738: auto-update UI wiring (3.82.0). Real MainWindow under Xvfb,
local fake GitHub release server, patched install/messagebox steps.

  banner hidden at start, appears with the new tag after a background check,
  Update downloads+verifies and calls install_deb with the verified deb,
  up-to-date manual check informs, no-repo manual check guides, Help menu
  carries both actions.
"""
import hashlib
import http.server
import json
import os
import sys
import tempfile
import threading
import time

os.environ.setdefault("ZCODE_GUIDE_MODE", "0")
tmp_home = tempfile.mkdtemp()
os.environ["HOME"] = tmp_home  # isolate QSettings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

FAIL = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " " + name)
    if not cond:
        FAIL.append(name)


DEB_NAME = "z-code_3.83.0_all.deb"
deb_bytes = b"ui-test-deb" * 100
deb_sha = hashlib.sha256(deb_bytes).hexdigest()
release = {"tag_name": "v3.83.0", "body": "notes", "html_url": "", "assets": [
    {"name": DEB_NAME, "browser_download_url": "BASE/" + DEB_NAME},
    {"name": DEB_NAME + ".sha256", "browser_download_url": "BASE/" + DEB_NAME + ".sha256"}]}


STATE = {"bad_sha": False}


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/release.json":
            body = json.dumps(release).encode()
        elif p == "/" + DEB_NAME:
            body = deb_bytes
        elif p == "/" + DEB_NAME + ".sha256":
            got = "0" * 64 if STATE["bad_sha"] else deb_sha
            body = ("%s  %s" % (got, DEB_NAME)).encode()
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


srv = http.server.HTTPServer(("127.0.0.1", 0), H)
port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
for a in release["assets"]:
    a["browser_download_url"] = a["browser_download_url"].replace("BASE", "http://127.0.0.1:%d" % port)

from PyQt5.QtWidgets import QApplication, QMessageBox  # noqa: E402
from PyQt5.QtCore import QSettings  # noqa: E402
from zcode import updater  # noqa: E402

_real_check = updater.check_for_update
updater.check_for_update = lambda repo, cur, api_template=None: _real_check(
    repo, cur, api_template="http://127.0.0.1:%d/release.json?{repo}" % port)

installed = []


class _Proc(object):
    """stands in for the pkexec/dpkg process: the app must read its exit code"""
    def __init__(self, code, delay=0.0):
        self.code = code
        self.delay = delay

    def wait(self):
        time.sleep(self.delay)
        return self.code


NEXT_CODE = {"v": 0}
_real_install = updater.install_deb
updater.install_deb = lambda path: installed.append(path) or _Proc(NEXT_CODE["v"], 1.2)

messages = []
QMessageBox.information = staticmethod(lambda *a, **k: messages.append(("info", str(a[2]))) or 0)
QMessageBox.warning = staticmethod(lambda *a, **k: messages.append(("warn", str(a[2]))) or 0)

# the update flow's "no repo" guidance goes through confirm.notice, not QMessageBox
# (mainwindow.py:3831), so patching only QMessageBox recorded nothing and the check
# failed while the app was doing exactly what it should.
import zcode.confirm as _confirm  # noqa: E402
_confirm.notice = lambda parent, title, text, **k: messages.append(("info", str(text)))

app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow, CURRENT_VERSION  # noqa: E402
# row 254/257: the app's dialogs replaced the Qt statics, so route the new calls through
# the stubs this file installs. The lambda reads the static at call time, so a later re-stub
# still applies; without this a check that says "it asks first" passes without anything asked.
try:
    from zcode import confirm as _zc_confirm
    _zc_confirm.ask = lambda *a, **k: QMessageBox.question(*a) == QMessageBox.Yes
    _zc_confirm.notice = lambda *a, **k: (QMessageBox.warning(*a) if hasattr(QMessageBox, "warning")
                                          else QMessageBox.information(*a))
except Exception:
    pass


# The fake release must be NEWER than the version this tree builds, otherwise
# the app is right to answer "up to date" and no banner should appear.
_parts = CURRENT_VERSION.split(".")
NEW = ".".join(_parts[:-1] + [str(int(_parts[-1]) + 1)])
release["tag_name"] = "v" + NEW

w = MainWindow()
check("banner exists and hidden at start", hasattr(w, "update_banner") and w.update_banner.isHidden())

def _walk(menu):
    out = []
    for a in menu.actions():
        out.append(a.text())
        if a.menu() is not None:
            out.extend(_walk(a.menu()))   # the update items live one submenu down
    return out


help_texts = []
for m in w.menuBar().actions():
    if "Help" in m.text():
        help_texts = _walk(m.menu())
check("Help menu has Check for updates", any("Check for updates" in t for t in help_texts))
check("Help menu has Set update repo", any("Set update repo" in t for t in help_texts))


def pump(seconds):
    t0 = time.time()
    while time.time() - t0 < seconds:
        app.processEvents()
        time.sleep(0.03)


# 1. no repo -> manual check guides the user
# the app ships a default repo (updater.DEFAULT_REPO), so a fresh config is NOT
# "no repo": the key has to be cleared explicitly, which is what the Set update
# repo dialog does when the field is emptied.
from zcode import updater as _up
from PyQt5.QtCore import QSettings as _QS
_up.set_repo(_QS("Zeyad", "Z Code"), "")
w._update_check(manual=True)
pump(0.5)
check("no repo -> guidance message", any("No update repo" in m[1] for m in messages))
messages.clear()

# 2. set repo, newer release -> banner shows
st = QSettings("Zeyad", "Z Code")
updater.set_repo(st, "owner/name")
w._update_check(manual=False)
pump(3.0)
check("banner shown for newer release", not w.update_banner.isHidden())
check("banner names the tag", NEW in w.update_label.text())
check("update button enabled", w.update_btn.isEnabled())

# 3. click Update -> download + verify + install called with the deb
w.update_btn.click()
pump(0.6)  # the fake process is still "running" here
check("install status line shown while the prompt is up",
      "Installing the verified package" in w.statusBar().currentMessage())
pump(4.4)
check("install_deb called once", len(installed) == 1)
if installed:
    check("installed file is the verified deb",
          os.path.basename(installed[0]) == DEB_NAME and
          hashlib.sha256(open(installed[0], "rb").read()).hexdigest() == deb_sha)
check("banner hidden after install starts", w.update_banner.isHidden())
check("success dialog only after the process exits 0",
      any("new version is installed" in m[1] for m in messages))
messages.clear()

# 3b. the admin prompt is refused (pkexec exit 126) -> nothing claimed, banner back
NEXT_CODE["v"] = 126
w._update_info = _real_check("owner/name", "1.0.0",
                             api_template="http://127.0.0.1:%d/release.json?{repo}" % port)
w._update_restore_banner()
w.update_btn.click()
pump(3.0)
check("refused install warns", any("Nothing was installed" in m[1] for m in messages))
check("banner back after refusal", not w.update_banner.isHidden())
check("Update enabled again after refusal", w.update_btn.isEnabled())
check("no success message on refusal", not any("new version is installed" in m[1] for m in messages))
messages.clear()

# 3c. a checksum mismatch from the banner press must be a dialog, not a status line
STATE["bad_sha"] = True
NEXT_CODE["v"] = 0
w._update_info = _real_check("owner/name", "1.0.0",
                             api_template="http://127.0.0.1:%d/release.json?{repo}" % port)
w._update_restore_banner()
w.update_btn.click()
pump(3.0)
check("checksum refusal warns", any("checksum mismatch" in m[1] for m in messages))
check("banner back after checksum refusal", not w.update_banner.isHidden())
check("Update enabled again after checksum refusal", w.update_btn.isEnabled())
STATE["bad_sha"] = False
messages.clear()

# 4. up-to-date manual check -> message
_updater_real = updater.check_for_update
updater.check_for_update = lambda repo, cur, api_template=None: _real_check(
    repo, "99.0.0", api_template="http://127.0.0.1:%d/release.json?{repo}" % port)
w._update_check(manual=True)
pump(3.0)
check("up-to-date message on manual check", any("up to date" in m[1] for m in messages))

srv.shutdown()
print()
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
print("ALL CHECKS PASSED")
