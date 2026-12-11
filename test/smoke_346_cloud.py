#!/usr/bin/env python3
"""Smoke: Cloud tab - AWS + Azure + Google Cloud (3.46)."""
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
from zcode.cloudpanel import CloudTabsPanel, AzurePage, GCloudPage, _have  # noqa: E402

PASS = []
FAIL = []


def check(name, cond):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name)


sent = []
cp = CloudTabsPanel(run_in_terminal=lambda c: sent.append(c))

# 1. wiring: three sub-tabs, aws panel kept
# the panel now opens with a Server features tab before the three providers, so a
# hard count of 3 went stale; check the providers by name instead
_labels = [cp.tabs.tabText(i) for i in range(cp.tabs.count())]
check("three cloud tabs", all(n in _labels for n in ("AWS", "Azure", "Google Cloud")))
check("aws inner kept", cp.aws is not None)
check("azure + gcloud pages", isinstance(cp.azure, AzurePage)
      and isinstance(cp.gcloud, GCloudPage))

# 2. absent tools on this box: buttons disabled + honest hint
if not _have("az"):
    check("az hint", "not installed" in cp.azure.note.text())
    check("az buttons disabled", not cp.azure._cmd_buttons[0].isEnabled())
else:
    check("az hint (present, skipped)", True)
    check("az buttons disabled (present, skipped)", True)
if not _have("gcloud"):
    check("gcloud hint", "not installed" in cp.gcloud.note.text())
else:
    check("gcloud hint (present, skipped)", True)

# 3. acts-on field flag appended for reads
cp.azure.field.setCurrentText("sub-123")
args = cp.azure._with_field(["group", "list"])
check("az subscription flag", args == ["group", "list", "--subscription", "sub-123"])
cp.gcloud.field.setCurrentText("proj-9")
check("gcloud project flag",
      cp.gcloud._with_field(["compute", "instances", "list"]) ==
      ["compute", "instances", "list", "--project", "proj-9"])
cp.gcloud.field.setCurrentText("")
check("empty field adds nothing", cp.gcloud._with_field(["projects", "list"]) == ["projects", "list"])

# 4. set subscription: empty refused, confirm-No blocks, confirm-Yes runs exact
cp.azure.field.setCurrentText("")
cp.azure._set(["account", "set", "--subscription", "{val}"])
check("set needs value", "enter a value" in cp.azure.out.toPlainText())
cp.azure.field.setCurrentText("sub-123")
ran = []
cp.azure.run = lambda a, on_done=None, **k: ran.append(a)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
cp.azure._set(["account", "set", "--subscription", "{val}"])
check("confirm No blocks set", not ran)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
cp.azure._set(["account", "set", "--subscription", "{val}"])
check("confirm Yes runs exact", ran == [["az", "account", "set", "--subscription", "sub-123"]])

# 5. login routes to the terminal with the honesty line
cp.gcloud._login()
check("gcloud login routed", sent == ["gcloud auth login"])
check("login honesty", "never stores" in cp.gcloud.out.toPlainText())
cp.azure._login()
check("az login routed", sent[-1] == "az login")

# 6. without a terminal the login just shows the command
solo = AzurePage(run_in_terminal=None)
solo._login()
check("no-terminal login shows command", solo.out.toPlainText() == "$ az login")

# 7. mainwindow wiring: outer tab renamed Cloud, aws_panel alias kept
from zcode.mainwindow import MainWindow
w = MainWindow(tempfile.mkdtemp())
titles = [w.tools_tabs.tabText(i) for i in range(w.tools_tabs.count())]
check("cloud outer tab", any(t.startswith("Cloud") for t in titles))
check("no aws outer tab", not any(t == "AWS" or t.startswith("AWS ") for t in titles))
check("aws_panel alias", w.aws_panel is w.cloud_panel.aws)

# 8. hub icon resolves for the renamed tab (generic cloud glyph, brand-safe)
from zcode.hub import _tool_icon, AR_EN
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

check("AR_EN maps cloud", AR_EN.get("سحابة") == "Cloud")
check("cloud icon", _tool_icon("Cloud", "#E8B33C") is not None)
check("aws icon still resolves", _tool_icon("AWS", "#E8B33C") is not None)

print("PASS: %d  FAIL: %d" % (len(PASS), len(FAIL)))
sys.exit(1 if FAIL else 0)
