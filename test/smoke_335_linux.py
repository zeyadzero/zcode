"""3.35.0 Linux tab: pure parsers, pages with injected fakes, backup command
building, SSH config roundtrip, wiring, i18n sweep. Offscreen-safe."""
import faulthandler
import os
import re
import sys
import tempfile

# a smoke that hangs is an unknown, not a red: print the stacks and fail loudly
faulthandler.dump_traceback_later(int(os.environ.get("SMOKE_TIMEOUT", "120")), exit=True)
# and no confirmation may block a test: the app's dialogs answer "yes" here, except where a
# check stubs the answer itself to prove it is read
os.environ.setdefault("ZCODE_DIALOG_ANSWER", "yes")

os.environ["HOME"] = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication

app = QApplication(sys.argv)
from zcode.i18n import install_guards
install_guards()
from zcode.linuxpanel import (LinuxTabsPanel, OverviewPage, SystemdPage, ProcessPage,
                              DiskPage, BackupPage, SSHConfigPage,
                              parse_meminfo, parse_df, parse_systemctl_services,
                              parse_timers, read_processes, ssh_config_hosts)

fails = []

def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)

AR = re.compile(r"[؀-ۿ]")

# 1. parsers
mem = "MemTotal:        8000000 kB\nMemAvailable:    6000000 kB\n"
check("parse_meminfo", parse_meminfo(mem) == (7812, 1953))
df = "Filesystem     1024-blocks    Used  Avail Capacity Mounted on\n/dev/sda1      100000000 50000000 40000000      56% /\n"
check("parse_df", parse_df(df) == [("/dev/sda1", "100000000", "50000000", "56%", "/")])
sc = "sshd.service loaded active running OpenSSH server\ncron.service loaded active exited Cron\nnotaservice x y z\n"
check("parse_systemctl_services", len(parse_systemctl_services(sc)) == 2
      and parse_systemctl_services(sc)[0][0] == "sshd.service")
tm = "Mon 2026-12-03 02:00:00 EET 12h left apt-daily.timer\nnope\n"
check("parse_timers", parse_timers(tm)[0][2] == "apt-daily.timer")
check("read_processes real /proc", len(read_processes(10)) > 0
      and read_processes(10)[0][2] >= 0)
cfg = "Host prod\n  HostName 1.2.3.4\n  User deploy\n\n# comment\nHost *\n  ServerAliveInterval 30\n"
check("ssh_config_hosts", [h for h, _ in ssh_config_hosts(cfg)] == ["prod", "Host *".split()[-1] if False else "*"])

# 2. Overview with injected facts
ov = OverviewPage(facts_fn=lambda: [("host | الهوست", "testbox"), ("kernel | النواة", "6.8")])
check("overview rows", ov.table.rowCount() == 2 and ov.table.item(0, 1).text() == "testbox")
ov.reload()

# 3. SystemdPage render + filter (no systemctl needed)
sp = SystemdPage()
sp._got("sshd.service loaded active running OpenSSH\nnginx.service loaded inactive dead Web server\n", 0)
check("systemd render", sp.table.rowCount() == 2)
sp.filter.setText("sshd")
check("systemd filter", sp.table.rowCount() == 1
      and sp.table.item(0, 0).text() == "sshd.service")
sp._got_timers("Mon 2026-12-03 02:00:00 EET 12h left apt-daily.timer\n", 0)
check("timers render", sp.table.rowCount() == 1
      and sp.table.item(0, 0).text() == "apt-daily.timer")
sp.out.clear()
sp.table.setCurrentCell(-1, 0)
sp._act("start")
check("action needs selection", "first" in sp.out.toPlainText())

# 4. ProcessPage with injected rows + killer
killed = []
pp = ProcessPage(reader=lambda: [(123, "zeyad", 500, "chrome"), (124, "root", 100, "sshd")],
                 killer=lambda pid, sig: killed.append((pid, sig)))
check("procs render", pp.table.rowCount() == 2 and pp.table.item(0, 0).text() == "123")
pp.filter.setText("sshd")
check("procs filter", pp.table.rowCount() == 1)
pp.table.setCurrentCell(0, 0)
import zcode.linuxpanel as lp
_orig_ask = lp.confirm.ask          # the kill question is the app's dialog now (row 254)
lp.confirm.ask = lambda *a, **k: True
try:
    pp._kill()
finally:
    lp.confirm.ask = _orig_ask
import signal
check("kill confirmed sends SIGTERM", killed == [(124, signal.SIGTERM)])

# 5. DiskPage df render
dp = DiskPage()
dp._got_df(df, 0)
check("df render", dp.table.rowCount() == 1 and dp.table.item(0, 2).text() == "50000000"
      and dp.table.item(0, 3).text() == "56%")
dp._got_du("500M\t/home/zeyad/src\n1.2G\t/home/zeyad\n", 0)
check("du render", dp.table.rowCount() == 2 and dp.table.item(0, 1).text() == "500M")

# 6. BackupPage command building (no restic/borg needed)
sent = []
bp = BackupPage(run_in_terminal=sent.append, which=lambda c: "/usr/bin/restic" if c == "restic" else None)
bp.repo.setText("/mnt/bk/repo")
bp.src.setText("/home/zeyad/src")
check("restic backup cmd", bp.build_cmd("backup") == ["restic", "-r", "/mnt/bk/repo", "backup", "/home/zeyad/src"])
check("restic init cmd", bp.build_cmd("init")[-1] == "init")
bp2 = BackupPage(run_in_terminal=sent.append, which=lambda c: "/usr/bin/borg" if c == "borg" else None)
bp2.repo.setText("/mnt/bk/b")
check("borg create cmd", bp2.build_cmd("backup")[0] == "borg"
      and "{hostname}-{now}" in bp2.build_cmd("backup")[2])
none_bp = BackupPage(which=lambda c: None)
check("no tool honest", none_bp.build_cmd("backup") is None)
_orig_q2 = lp.QMessageBox.question
lp.QMessageBox.question = staticmethod(lambda *a, **k: lp.QMessageBox.Yes)
try:
    bp._go("backup")
finally:
    lp.QMessageBox.question = _orig_q2
check("backup runs in terminal", sent == ["restic -r /mnt/bk/repo backup /home/zeyad/src"])

# 7. SSHConfigPage roundtrip on a temp file
d = tempfile.mkdtemp()
cfgp = os.path.join(d, "config")
with open(cfgp, "w") as f:
    f.write(cfg)
sc_ = SSHConfigPage(path=cfgp)
check("ssh config loads", "Host prod" in sc_.edit.toPlainText()
      and "2 host" in sc_.hosts.text())
sc_.edit.setPlainText("Host new\n  HostName 5.6.7.8\n")
# save() asks through danger.ask (a real QMessageBox.exec_), not QMessageBox.question,
# so patching question left a modal box open and the test hung here (rc=124).
import zcode.danger as _danger
_orig_ask = _danger.ask
_danger.ask = lambda *a, **k: True
try:
    sc_.save()
finally:
    _danger.ask = _orig_ask
check("ssh config saves + bak", open(cfgp).read().startswith("Host new")
      and os.path.isfile(cfgp + ".bak"))

# 8. panel + mainwindow wiring + icon + sweep
p = LinuxTabsPanel()
check("9 sub-tabs (Firewall added in 3.43)", p.tabs.count() == 9)
from zcode.mainwindow import MainWindow
w = MainWindow(tempfile.mkdtemp())
check("mainwindow Linux tool", isinstance(w.sysadmin_panel, LinuxTabsPanel))
titles = [w.tools_tabs.tabText(i) for i in range(w.tools_tabs.count())]
check("Linux tab present, Perms folded", any(t.startswith("Linux") for t in titles)
      and not any(t.startswith("Perms") for t in titles))
from zcode.hub import _tool_icon
check("Linux icon resolves", not _tool_icon("Linux | لينكس", "#E8B33C").isNull())
from zcode.i18n import apply_language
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

apply_language(w, "en", app)
sub = [w.sysadmin_panel.tabs.tabText(i) for i in range(w.sysadmin_panel.tabs.count())]
check("sub-tab labels EN-only", not any(AR.search(t) for t in sub))

print("FAILS: " + (", ".join(fails) if fails else "none"))
print("TOTAL " + ("FAIL" if fails else "PASS"))
sys.exit(1 if fails else 0)
