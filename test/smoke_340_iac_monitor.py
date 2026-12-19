"""smoke_340: IaC cost estimator + ansible role/vault, Monitor SSH remote."""
import os, sys, tempfile, shutil
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

FAILS = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)

# pure logic first
from zcode.monitor import parse_remote, load_hosts, save_hosts
SAMPLE = """LOAD
 05:26:01 up 12 days,  3:14,  2 users,  load average: 0.42, 0.35, 0.29
MEM
              total        used        free      shared  buff/cache   available
Mem:           3791        1523         945          12        1322        2100
Swap:             0           0           0
DISK
Filesystem      Size  Used Avail Use% Mounted on
/dev/sda1        40G   12G   28G  30% /
CPU
4
HOST
web-1
"""
info = parse_remote(SAMPLE)
check("parse: load", info and info["load"].startswith("0.42"))
check("parse: mem", info and info["mem"] == "1523/3791 MB")
check("parse: disk", info and info["disk"] == "30% used (12G/40G)")
check("parse: cpu+host", info and info["cpu"] == "4" and info["host"] == "web-1")
check("parse: garbage -> None", parse_remote("ssh: connect failed") is None)

tmp = tempfile.mkdtemp()
import zcode.monitor as mon
mon.HOSTS_FILE = os.path.join(tmp, "hosts.json")
save_hosts(["a@1.2.3.4", "b@5.6.7.8"])
check("hosts roundtrip", load_hosts() == ["a@1.2.3.4", "b@5.6.7.8"])

# GUI offscreen
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["HOME"] = tmp
os.environ["XDG_CONFIG_HOME"] = os.path.join(tmp, ".config")
from PyQt5.QtWidgets import QApplication, QInputDialog
app = QApplication.instance() or QApplication([])

from zcode import i18n
from zcode.iacpanel import IaCPanel
from zcode.monitor import MonitorTabsPanel, SSHRemotePage

term_calls = []
iac = IaCPanel(run_in_terminal=lambda c: term_calls.append(c))
tabs = [iac.findChild(type(iac.ansible)).__class__]  # noqa - presence smoke
names = [iac.findChildren(type(iac.ansible))[0]]
# tab titles
from PyQt5.QtWidgets import QTabWidget
tw = iac.findChild(QTabWidget)
titles = [tw.tabText(i) for i in range(tw.count())]
# 19 Dec 14:15: the old list expected the raw "EN | AR" pair, so it called a label correct
# while a person was reading the pipe. Measured on 53abfa78: four tabs were already split by
# T() and two ("Inventory | الجرد", "Cost | التكلفة") were not, so one screen showed two
# languages at once. Both are T() now, and this checks each language on its own.
check("iac: tab set (en)", titles == ["Ansible", "Terraform", "Terraform generate",
                                      "Ansible generate", "Galaxy", "Inventory", "Cost"])
if titles != ["Ansible", "Terraform", "Terraform generate", "Ansible generate", "Galaxy",
              "Inventory", "Cost"]:
    print("  tabs were:", repr(titles))
check("no tab label shows the pair separator", not any(" | " in t for t in titles))
i18n.apply_language(iac, "ar")
titles_ar = [tw.tabText(i) for i in range(tw.count())]
check("iac: tab set (ar)", titles_ar == ["Ansible", "Terraform", "توليد Terraform",
                                        "توليد Ansible", "جالاكسي", "الجرد", "التكلفة"])
if titles_ar != ["Ansible", "Terraform", "توليد Terraform", "توليد Ansible", "جالاكسي",
                 "الجرد", "التكلفة"]:
    print("  ar tabs were:", repr(titles_ar))
i18n.apply_language(iac, "en")   # the checks below read the English text

# cost calc with the preset rows
iac._calc_cost()
txt = iac.cost_out.text()
check("cost: estimate shown", txt.startswith("~$") and "/ month" in txt)
# bad row skipped
iac.cost_table.setItem(0, 1, None) if False else None
from PyQt5.QtWidgets import QTableWidgetItem
iac.cost_table.setItem(0, 1, QTableWidgetItem("junk"))
iac._calc_cost()
check("cost: bad row skipped", "skipped" in iac.cost_out.text())

# role scaffold with mocked dialog
proj = tempfile.mkdtemp()
iac.ansible.dir.setText(proj)
_orig = QInputDialog.getText
QInputDialog.getText = staticmethod(lambda *a, **k: ("web", True))
try:
    iac._role_scaffold()
finally:
    QInputDialog.getText = _orig
role = os.path.join(proj, "roles", "web")
check("role: tasks/main.yml", os.path.exists(os.path.join(role, "tasks", "main.yml")))
check("role: meta + defaults", os.path.exists(os.path.join(role, "meta", "main.yml"))
      and os.path.exists(os.path.join(role, "defaults", "main.yml")))
body = open(os.path.join(role, "tasks", "main.yml")).read()
check("role: real task content", "hello from web" in body)
QInputDialog.getText = staticmethod(lambda *a, **k: ("web", True))
try:
    iac._role_scaffold()  # same name again: must refuse
finally:
    QInputDialog.getText = _orig
check("role: refuses existing", "refused" in iac.ansible.out.toPlainText())

# vault goes to terminal, not QProcess
import zcode.iacpanel as ip
_orig_dlg = ip.QFileDialog.getOpenFileName
ip.QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("/tmp/secrets.yml", ""))
try:
    iac._vault("encrypt")
finally:
    ip.QFileDialog.getOpenFileName = _orig_dlg
check("vault: terminal got command",
      term_calls == [["ansible-vault", "encrypt", "/tmp/secrets.yml"]])

# monitor wrapper
monw = MonitorTabsPanel()
check("monitor: 2 tabs", monw.tabs.count() == 2)
check("monitor: cpu passthrough", monw.cpu is monw.local.cpu)
check("monitor: tick passthrough", callable(monw.tick))
monw.remote.host.setText("u@srv")
monw.remote._add()
check("remote: row added", monw.remote.table.rowCount() == 3
      and monw.remote.table.item(2, 0).text() == "u@srv")
check("remote: saved", load_hosts()[-1] == "u@srv")
# real ssh path only when ssh exists: collect from an unreachable host
if shutil.which("ssh"):
    monw.remote._collect(2, "u@srv")
    p, h, buf = monw.remote._procs.get(2, (None, None, []))
    check("remote: ssh launched with BatchMode", p is not None
          and "BatchMode=yes" in p.arguments())
    # mid-refresh close: shutdown must kill + disconnect cleanly
    monw.remote.shutdown()
    check("remote: shutdown clears procs", monw.remote._procs == {})
    monw.remote._done(2, 0)  # late callback after shutdown: no crash
    check("remote: late callback safe", True)
else:
    check("remote: ssh launched with BatchMode (skipped, no ssh)", True)
    monw.remote.shutdown()

monw.remote.shutdown()
shutil.rmtree(tmp, ignore_errors=True)
print("TOTAL FAILS: %d" % len(FAILS))
sys.exit(1 if FAILS else 0)
