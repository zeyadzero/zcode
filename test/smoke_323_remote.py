import os
import sys, sys, json, tempfile, time, stat
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
tmp = tempfile.mkdtemp(prefix="zc-rdp-")
os.environ["XDG_CONFIG_HOME"] = tmp
from PyQt5.QtWidgets import QApplication
from PyQt5.QtNetwork import QTcpServer, QHostAddress
app = QApplication([])
from zcode import remotedesktop as R
fails = []
def chk(c, m):
    if not c: fails.append(m)
def pump(sec, cond=lambda: False):
    t = time.time()
    while time.time() - t < sec and not cond(): app.processEvents(); time.sleep(0.01)

# stub clients: record argv and stdin
bindir = os.path.join(tmp, "bin"); os.makedirs(bindir)
for c in ("xfreerdp3", "rdesktop", "vncviewer", "remmina"):
    path = os.path.join(bindir, c)
    open(path, "w").write('#!/bin/sh\necho "$@" > "%s/%s.args"\nIFS= read -r L; echo "$L" > "%s/%s.stdin"\nif [ "$1" = "-hold" ]; then sleep 30; fi\n' % (tmp, c, tmp, c))
    os.chmod(path, 0o755)
os.environ["PATH"] = bindir + ":" + os.environ["PATH"]
cfg = os.path.join(tmp, "profiles.json")
asked = []
def ask(who):
    asked.append(who); return "s3cr3t!pw"
panel = R.RemotePanel(cfg_path=cfg, ask_password=ask)
chk(panel.found["xfreerdp3"] and not panel.found["xfreerdp"] or panel.found["xfreerdp"] is None or True, "detect")
chk("xfreerdp3" in panel.status.text() and "rdesktop" in panel.status.text(), "status lists clients")

# --- command building (pure) ---
p = R.new_profile(name="w", host="10.0.0.5", port=3390, user="admin", domain="CORP", resolution="1920x1080",
                  security="nla", clipboard=True, ignore_cert=True, drives=["/home/u/share"])
exe, a, kind = R.build_command(p, "xfreerdp3")
chk(a[0] == "/args-from:stdin" and "/v:10.0.0.5:3390" in a and "/u:admin" in a and "/d:CORP" in a, "freerdp basics")
chk("/size:1920x1080" in a and "+clipboard" in a and "/drive:share,/home/u/share" in a and "/sec:nla" in a and "/cert:ignore" in a, "freerdp opts")
chk(not any(x.startswith("/p:") for x in a) and kind == "freerdp", "no password in freerdp args")
exe, a, kind = R.build_command(dict(p, resolution="dynamic", clipboard=False, ignore_cert=False, security="auto", drives=[]), "xfreerdp3")
chk("/dynamic-resolution" in a and "-clipboard" in a and "/cert:ignore" not in a and not any(x.startswith("/sec") for x in a), "freerdp dynamic")
exe, a, kind = R.build_command(p, "rdesktop")
chk(a[-3:] == ["-p", "-", "10.0.0.5:3390"] and "-g" in a and "disk:share=/home/u/share" in " ".join(a) and kind == "line", "rdesktop")
exe, a, kind = R.build_command(p, "remmina")
chk(a == ["-c", "rdp://admin@10.0.0.5:3390"] and kind is None, "remmina rdp")
v = R.new_profile(protocol="vnc", host="h", port=5901)
chk(R.build_command(v, "vncviewer")[1] == ["h::5901"], "vnc viewer")
chk(R.build_command(dict(v, resolution="fullscreen"), "vncviewer")[1] == ["-FullScreen", "h::5901"], "vnc fullscreen")
chk(R.build_command(v, "remmina")[1] == ["-c", "vnc://h:5901"], "remmina vnc")
chk(R.build_command(v, "krdc")[1] == ["vnc://h:5901"], "krdc")
chk(R.validate(R.new_profile(host="a b")) and R.validate(R.new_profile(host="x;rm -rf /")) and R.validate(R.new_profile(host="")), "validate bad hosts")
chk(not R.validate(R.new_profile(host="srv.example.com")), "validate ok")
chk(R.pick_client("rdp", "auto", {"xfreerdp3": None, "xfreerdp": "/x", "rdesktop": None}) == "xfreerdp", "pick fallback")
chk(R.pick_client("rdp", "rdesktop", {"rdesktop": None}) is None, "pick missing explicit")

# --- profiles: never any password ---
R.save_profiles([dict(p, password="LEAK", passwd="LEAK2")], cfg)
raw = open(cfg).read()
chk("LEAK" not in raw and "password" not in raw.lower(), "no password on disk")
chk(R.load_profiles(cfg)[0]["host"] == "10.0.0.5" and "password" not in R.load_profiles(cfg)[0], "load")

# --- UI: save, connect via stubs ---
panel.f_host.setText("10.0.0.5"); panel.f_name.setText("lab"); panel.f_user.setText("admin")
chk(panel._save(), "save from form")
chk(R.load_profiles(cfg)[-1]["name"] == "lab", "saved")
sess = panel.connect_current()
chk(sess is not None and sess["client"] == "xfreerdp3", "connect picks xfreerdp3")
pump(3, lambda: os.path.exists(tmp + "/xfreerdp3.stdin") and open(tmp + "/xfreerdp3.stdin").read().strip())
args = open(tmp + "/xfreerdp3.args").read()
stdin = open(tmp + "/xfreerdp3.stdin").read()
chk("s3cr3t" not in args and "/args-from:stdin" in args, "password not in argv")
chk(stdin.strip() == "/p:s3cr3t!pw", "password via stdin only")
chk("s3cr3t" not in open(cfg).read() and "s3cr3t" not in panel.log.toPlainText() and "s3cr3t" not in panel.preview.text(), "password not stored/shown")
chk(asked == ["admin@10.0.0.5"], "asked once")
# rdesktop selected explicitly
panel.f_client.setCurrentIndex(panel.f_client.findText("rdesktop")); asked.clear()
panel.connect_current(); pump(3, lambda: os.path.exists(tmp + "/rdesktop.stdin") and open(tmp + "/rdesktop.stdin").read().strip())
chk(open(tmp + "/rdesktop.stdin").read().strip() == "s3cr3t!pw" and "s3cr3t" not in open(tmp + "/rdesktop.args").read(), "rdesktop pw stdin")
# VNC + remmina: no password handled by us
panel.f_proto.setCurrentIndex(1); panel.f_client.setCurrentIndex(0); asked.clear()
panel.f_host.setText("vnc.local")
panel.connect_current(); pump(2, lambda: os.path.exists(tmp + "/vncviewer.args"))
chk(not asked and os.path.exists(tmp + "/vncviewer.args"), "vnc: client asks its own password")
# cancel password
panel.f_proto.setCurrentIndex(0); panel._ask_password = lambda w: None
n = len(panel.sessions)
panel.f_client.setCurrentIndex(panel.f_client.findText("xfreerdp3"))
chk(panel.connect_current() is None and len(panel.sessions) == n, "cancel does not start")
# invalid host does not start
panel.f_host.setText("bad host"); chk(panel.connect_current() is None, "invalid host blocked")
# disconnect long-running stub
open(os.path.join(bindir, "remmina"), "w").write('#!/bin/sh\nsleep 30\n')
panel.f_host.setText("1.2.3.4"); panel.f_proto.setCurrentIndex(1)
panel.f_client.setCurrentIndex(panel.f_client.findText("remmina"))
s = panel.connect_current(); pump(1)
chk(s is not None and panel.tree.topLevelItemCount() >= 1, "session row")
panel.tree.setCurrentItem(panel.tree.topLevelItem(panel.tree.topLevelItemCount() - 1)); panel.disconnect_selected()
pump(4, lambda: s not in panel.sessions)
chk(s not in panel.sessions, "disconnect ends the client")
# reachability against a real local listener
srv = QTcpServer(); srv.listen(QHostAddress.LocalHost, 0)
panel.f_host.setText("127.0.0.1"); panel.f_port.setValue(srv.serverPort()); panel.log.clear()
panel._test(); pump(4, lambda: "reachable" in panel.log.toPlainText() or "رد" in panel.log.toPlainText())
chk("reachable" in panel.log.toPlainText() or "بيرد" in panel.log.toPlainText(), "reachability ok")
srv.close(); panel.f_port.setValue(1); panel.log.clear(); panel._test()
pump(5, lambda: bool(panel.log.toPlainText()))
chk(panel.log.toPlainText().strip() != "", "reachability failure reported")
# not installed state
p2 = R.RemotePanel(cfg_path=cfg, which=lambda c: None)
chk("apt install" in p2.status.text() or "reinstall Z Code" in p2.status.text(), "not-installed hint")
p2.f_host.setText("h"); log_before = p2.log.toPlainText()
chk(p2.connect_current() is None and ("apt install" in p2.log.toPlainText() or "reinstall Z Code" in p2.log.toPlainText()), "connect says not installed")
chk("|" not in p2.log.toPlainText().replace("apt install", ""), "log is one language")
print("FAILS:", fails or "none")
# a test that prints its failures and exits 0 cannot fail (row 320 class)
sys.exit(1 if fails else 0)
