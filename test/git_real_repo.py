import os, sys, time, tempfile
os.environ["QT_QPA_PLATFORM"] = "offscreen"; os.environ["HOME"] = tempfile.mkdtemp()
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication, QPushButton, QDialog, QMessageBox, QFileDialog, QInputDialog
QDialog.exec_ = lambda self: 0
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
QMessageBox.information = staticmethod(lambda *a, **k: 0)
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))
QInputDialog.getText = staticmethod(lambda *a, **k: ("", False))
app = QApplication(sys.argv)
from zcode.gittabs import GitTabsPanel
p = GitTabsPanel(lambda: "/tmp/gitprobe")
p.resize(1200, 700); p.show()
def pump(t):
    e = time.time() + t
    while time.time() < e: app.processEvents(); time.sleep(.01)
pump(2.5)
res = []
def click(label):
    b = [x for x in p.findChildren(QPushButton) if x.text().replace("&", "").strip().startswith(label)]
    if not b:
        res.append((label, "missing", "")); return
    before = p.out.toPlainText()
    b[0].click(); pump(4.0)
    after = p.out.toPlainText()
    res.append((label, "ran" if after != before else "no-output",
                (after[-150:] if after != before else p.out.toPlainText()[-100:]).replace("\n", " / ")))
for lab in ("Refresh", "Diff", "Fetch", "Pull", "Add all", "Commit"):
    if lab == "Commit":
        try: p.msg.setText("probe commit")
        except Exception: pass
    click(lab)
print("STATUS", p.out.toPlainText()[-160:].replace(chr(10)," / "))
print("BRANCH", p.branch.text()[:60])
print("STATUSLIST", p.status_list.count())
for r in res:
    print("BTN", r[0], "|", r[1], "|", r[2][:150])
p.grab().save("/downloads/review/fix_shots/git_real_repo.png")
import json as _j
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

_j.dump({"res": res, "branch": p.branch.text(), "statuslist": p.status_list.count(),
        "out": p.out.toPlainText()[-400:]}, open("/downloads/review/git_probe.json", "w"), indent=1, ensure_ascii=False)
os._exit(0)
