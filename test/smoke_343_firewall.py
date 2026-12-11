#!/usr/bin/env python3
"""Smoke: firewall panel (3.43). Composition, confirm gating, honest absence."""
import os
import sys
import tempfile

home = tempfile.mkdtemp()
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["HOME"] = home
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication, QMessageBox  # noqa: E402

app = QApplication([])
from zcode.i18n import install_guards  # noqa: E402
install_guards()
from zcode.firewallpanel import FirewallTabs, _have  # noqa: E402

PASS = []
FAIL = []


def check(name, cond):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name)


sent = []
fw = FirewallTabs(run_in_terminal=lambda c: sent.append(c))

# 1. ufw rule composition: dry-run flag first, port + proto
fw.ufw.dry.setChecked(True)
fw.ufw.action.setCurrentText("allow")
fw.ufw.port.setText("443")
fw.ufw.proto.setCurrentText("tcp")
args = fw.ufw.rule_args()
check("ufw dry-run args", args == ["ufw", "--dry-run", "allow", "443", "proto", "tcp"])
fw.ufw.dry.setChecked(False)
args = fw.ufw.rule_args()
check("ufw real args", args == ["ufw", "allow", "443", "proto", "tcp"])

# 2. confirm gating: No means nothing reaches the terminal
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
before = len(sent)
fw.ufw._apply(["ufw", "enable"])
check("confirm No blocks apply", len(sent) == before)

# 3. confirm Yes routes through the terminal with sudo
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
fw.ufw._apply(["ufw", "enable"])
check("confirm Yes -> sudo terminal", sent and sent[-1] == "sudo ufw enable")

# 4. delete needs a number
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
before = len(sent)
fw.ufw.delnum.setText("abc")
fw.ufw._delete()
check("delete needs number", len(sent) == before and "rule number" in fw.ufw.out.toPlainText())
fw.ufw.delnum.setText("3")
fw.ufw._delete()
check("delete routes", sent[-1] == "sudo ufw delete 3")

# 5. iptables composition + apply
fw.iptables.chain.setCurrentText("INPUT")
fw.iptables.proto.setCurrentText("udp")
fw.iptables.port.setText("53")
fw.iptables.target.setCurrentText("DROP")
check("iptables args", fw.iptables.rule_args() ==
      ["iptables", "-A", "INPUT", "-p", "udp", "--dport", "53", "-j", "DROP"])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
before = len(sent)
fw.iptables._flush()
check("iptables flush gated", len(sent) == before)

# 6. nftables composition
fw.nftables.proto.setCurrentText("tcp")
fw.nftables.port.setText("8080")
fw.nftables.verdict.setCurrentText("accept")
check("nft args", fw.nftables.rule_args() ==
      ["nft", "add", "rule", "inet", "filter", "input", "tcp", "dport", "8080", "accept"])

# 7. honest absence on this box (none of the tools installed here):
# fresh pages, since the actions above overwrite the output box
fresh = FirewallTabs(run_in_terminal=lambda c: None)
if not _have("ufw"):
    check("ufw absent hint", "not installed" in fresh.ufw.out.toPlainText())
else:
    check("ufw absent hint (present here, skipped)", True)
if not _have("nft"):
    check("nft absent hint", "not installed" in fresh.nftables.out.toPlainText())
else:
    check("nft absent hint (present here, skipped)", True)
if not _have("iptables"):
    check("iptables absent hint", "not installed" in fresh.iptables.out.toPlainText())
else:
    check("iptables absent hint (present here, skipped)", True)

# 8. real-apply without terminal still shows the command (no crash)
from zcode.firewallpanel import UfwPage
solo = UfwPage(run_in_terminal=None)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
solo._apply(["ufw", "disable"])
check("no-terminal fallback shows command",
      "$ ufw disable" in solo.out.toPlainText())

# 9. CmdRunner.shutdown_all kills in-flight children with no callbacks (the
#    Qt 'still running at teardown' warning class, git panels included)
from zcode.panels import CmdRunner
runner = CmdRunner()
hit = []
runner.run(["sleep", "30"], on_done=lambda o, c: hit.append(c))
import time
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

t0 = time.time()
while runner.proc.state() != 2 and time.time() - t0 < 3:  # 2 == Running
    app.processEvents()
check("child running", runner.proc.state() == 2 and len(CmdRunner._live) >= 1)
CmdRunner.shutdown_all()
check("shutdown kills child", runner.proc.state() == 0)  # NotRunning
check("live registry empty", len(CmdRunner._live) == 0)
app.processEvents()
check("no callback after shutdown", not hit)

print("PASS: %d  FAIL: %d" % (len(PASS), len(FAIL)))
sys.exit(1 if FAIL else 0)
