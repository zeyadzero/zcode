"""Row 42, batch 2: the small English words that sit in the window chrome.

A status bar, a combo box entry, a "not installed" suffix. They are not config
files -- they are what the person reads -- so in Arabic mode they say Arabic.
"""
import os, sys, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from zcode import i18n

fails, checks = [], []


def ck(ok, what):
    checks.append(what)
    print("ok" if ok else "FAIL", what)
    if not ok:
        fails.append(what)


i18n._CURRENT = "ar"

# --- the remote-desktop client list: "not installed" must read Arabic ---
from zcode.remotedesktop import RemotePanel
p = RemotePanel(cfg_path="/tmp/rd_4029.json", which=lambda n: None)
p._fill_clients()
items = [p.f_client.itemText(i) for i in range(p.f_client.count())]
print("items:", items[:6])
ck(any("مش متثبت" in i for i in items), "a missing client is marked in Arabic")
ck(not any("not installed" in i for i in items), "no English 'not installed' left in the list")
ck(any(i.startswith("auto") for i in items), "the list still has its first entry")

# --- the status bar line for a generated file ---
line = i18n.T("تم التوليد:  | generated: ") + "/home/x/nginx.conf"
ck(" | " not in line and "generated" not in line, "generated line is Arabic only (%r)" % line)
ck("/home/x/nginx.conf" in line, "the path survives untouched")
ck(line.split("/home")[0].endswith(" "), "a space separates the Arabic label from the path")

# --- packages: loading and upgrade notices ---
load = (i18n.T("جارٍ التحميل…  | Loading… ") + "pip").strip()
ck("Loading" not in load, "loading notice is Arabic (%r)" % load)
up = i18n.T("ترقية واحدة واحدة، ونبدأ بـ  | Upgrading one at a time; starting with ") + "requests"
ck("Upgrading" not in up, "upgrade notice is Arabic (%r)" % up)
ck("requests" in up, "the package name survives untouched")

# --- ansible: "wrote role" ---
role = i18n.T("اتكتب role | wrote role") + " %s:\n" % "web" + "tasks/main.yml"
ck("wrote" not in role, "ansible notice is Arabic (%r)" % role.splitlines()[0])
ck("web" in role, "the role name survives untouched")

# --- frame: the real combo box ---
p.resize(560, 320)
p.show()
i18n.apply_language(p, "ar")
p._fill_clients()
app.processEvents()
shot = os.path.join("/downloads/reports", "r42-rdp-clients-ar.png")
p.grab().save(shot)
ck(os.path.getsize(shot) > 3000, "frame written (%d bytes)" % os.path.getsize(shot))
print("frame:", shot)

# the list itself, open, so the frame shows the Arabic suffix and not just the code
p.f_client.showPopup()
app.processEvents()
pop = p.f_client.view().window()
pop.resize(260, 140)
app.processEvents()
shot2 = os.path.join("/downloads/reports", "r42-rdp-list-ar.png")
pop.grab().save(shot2)
p.f_client.hidePopup()
ck(os.path.getsize(shot2) > 2000, "list frame written (%d bytes)" % os.path.getsize(shot2))
print("frame2:", shot2)

print("%d checks, %d failed" % (len(checks), len(fails)))
if fails:
    print("FAILS:", " | ".join(fails))
    sys.exit(1)
