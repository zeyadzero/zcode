"""webservers_real: real nginx-layout config tree on disk; vhosts table, open, enable/disable commands (sudo NOT executed)."""
import os, sys, time, tempfile, json
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication, QPushButton, QMessageBox
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
app = QApplication(sys.argv)
root = tempfile.mkdtemp()
for d in ("sites-available", "sites-enabled", "conf.d"): os.makedirs(os.path.join(root, d))
open(os.path.join(root, "nginx.conf"), "w").write("events {}\nhttp {\n include /etc/nginx/sites-enabled/*;\n}\n")
open(os.path.join(root, "sites-available", "app.test"), "w").write(
    "server {\n listen 443 ssl;\n server_name app.test www.app.test;\n location / { proxy_pass http://127.0.0.1:3000; }\n}\n")
open(os.path.join(root, "sites-available", "static.test"), "w").write(
    "server {\n listen 80;\n server_name static.test;\n root /var/www/static;\n}\n")
os.symlink(os.path.join(root, "sites-available", "app.test"), os.path.join(root, "sites-enabled", "app.test"))
from zcode.webservers import WebServers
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

cmds, opened = [], []
w = WebServers(open_file=opened.append, run_in_terminal=cmds.append, root_nginx=root); w.resize(1000, 650); w.show()
pg = w.nginx
def pump(t):
    e = time.time() + t
    while time.time() < e: app.processEvents(); time.sleep(.01)
pump(1)
def btn(t): return [b for b in pg.findChildren(QPushButton) if b.text().startswith(t)][0]
res = {}
btn("Enable site").click(); pump(.3); res["enable_no_selection"] = pg.status.text()
res["vhosts"] = [[pg.vhosts.topLevelItem(i).text(c) for c in range(pg.vhosts.columnCount())] for i in range(pg.vhosts.topLevelItemCount())]
res["files"] = [[pg.files.topLevelItem(i).text(c) for c in range(2)] for i in range(pg.files.topLevelItemCount())]
for i in range(pg.files.topLevelItemCount()):
    if pg.files.topLevelItem(i).text(0).endswith("static.test"): pg.files.setCurrentItem(pg.files.topLevelItem(i))
btn("Enable site").click(); pump(.3)
for i in range(pg.files.topLevelItemCount()):
    if pg.files.topLevelItem(i).text(0).endswith("app.test"): pg.files.setCurrentItem(pg.files.topLevelItem(i))
pump(.2); res["status_after_select"] = pg.status.text(); assert pg.status.text() == "", "stale hint"
btn("Disable site").click(); pump(.3)
btn("Open in editor").click(); pump(.3)
res["terminal_commands"] = cmds; res["opened"] = [os.path.basename(x) for x in opened]
pg.grab().save("/downloads/review/fix_shots/webservers_vhosts.png")
json.dump(res, open("/downloads/review/webservers_real.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(res, ensure_ascii=False)[:1500], flush=True)
os._exit(0)
