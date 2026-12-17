#!/usr/bin/env python3
"""Smoke for 3.47 DotNet tab: toolchain, Azure deploy composer and honesty."""
import os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, SRC)

from PyQt5.QtWidgets import QApplication, QMessageBox

from zcode.i18n import T, install_guards

install_guards()
from zcode.dotnetpanel import DotNetTabs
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



def main():
    app = QApplication([])
    ran = []
    w = DotNetTabs(run_in_terminal=lambda cmd, cwd=None: ran.append(cmd))

    t = w.toolchain
    if not t._cmd_buttons[0].isEnabled():
        assert "dotnet SDK" in t.note.text() and ("software center" in t.note.text() or "مركز البرامج" in t.note.text()), "absent SDK needs an honest install hint"
        assert not any(b.isEnabled() for b in t._cmd_buttons), "buttons disabled without SDK"
    t.out.clear()
    t.name.setText("")
    t._new()
    assert "enter a project name" in t.out.toPlainText(), "new without a name refused"
    t.name.setText("Demo")
    t.out.clear()
    t._run()
    assert "pick a project folder first" in t.out.toPlainText(), "run needs a folder"
    t.folder.setText("/tmp/demo")
    t._run()
    # the run command now carries the resolved binary (a ~/.dotnet install off the PATH is
    # found and run), so the assertion is on the command, not on the bare word
    assert ran[-1].endswith("dotnet run"), ran[-1]

    d = w.deploy
    args = " ".join(d.deploy_args())
    for token in ("az webapp up", "--name myapp", "--resource-group rg-myapp",
                  "--location", "--sku", "--runtime", "--os-type linux"):
        assert token in args, args
    d.appname.setText("m")
    d.rg.setText("rg-m")
    d.sku.setCurrentIndex(1)
    assert "B1" in " ".join(d.deploy_args())

    calls = {}
    real_q = QMessageBox.question

    def fake_q(parent, title, text, *a):
        calls["confirm"] = (title, text)
        return QMessageBox.Yes

    QMessageBox.question = fake_q
    before = len(ran)
    d._deploy()
    assert "confirm" in calls, "deploy must confirm first"
    title, text = calls["confirm"]
    assert "westeurope" in text and "rg-m" in text, text
    assert "estimated cost" in text and ("13" in text or "$0" in text or "73" in text), text
    assert "az webapp up" in text, text
    assert len(ran) == before + 1 and ran[-1].startswith("az webapp up"), "deploy runs in terminal only"

    # declining runs nothing
    def fake_no(parent, title, text, *a):
        return QMessageBox.No

    QMessageBox.question = fake_no
    before = len(ran)
    d._deploy()
    assert len(ran) == before, "declined deploy runs nothing"
    QMessageBox.question = real_q

    d._login()
    assert any(x.startswith("az login") for x in ran), "az login goes to the terminal"
    if not d.deploy.isEnabled():
        assert "aka.ms" in d.note.text(), "absent az needs an install hint"
    # the tab label goes through T() since b6643e46 (settings single-language fix), so it is
    # one language at a time now; asserting the bilingual literal froze the old behaviour
    _label = w.tabs.tabText(0)
    assert _label == T("Toolchain | سلسلة الأدوات")
    # T() hands the key back when a translation is missing, so asserting equality alone would
    # pass on the raw bilingual key. The label must be one language, not the key itself.
    # a raw key is bilingual and therefore carries the separator; a translated label never does
    assert _label.strip() and "|" not in _label, (
        "the tab label fell back to the raw bilingual key - the translation is missing: %r" % _label)
    print("smoke_347_dotnet OK")


if __name__ == "__main__":
    main()
