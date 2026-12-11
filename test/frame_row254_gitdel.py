"""Row 254 frame: the git panel's delete-branch question, inside the panel itself."""
import os, sys, tempfile, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_gitdel_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout
app = QApplication([])
from zcode import i18n, confirm, panels

repo = tempfile.mkdtemp(prefix="zc_repo_")
def git(*a):
    subprocess.run(["git", "-C", repo] + list(a), check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
git("init", "-q")
git("config", "user.email", "z@example.com")
git("config", "user.name", "Z")
open(os.path.join(repo, "a.txt"), "w").write("x\n")
git("add", "a.txt"); git("commit", "-qm", "first")
git("branch", "feature/login")

win = QWidget()
win.setWindowTitle("Z Code")
lay = QVBoxLayout(win)
panel = panels.GitPanel(lambda: repo)
lay.addWidget(panel)
i18n.apply_language(win, "ar", app)
win.resize(900, 420)
win.show()
panel.refresh()
for _ in range(30):
    app.processEvents(); time.sleep(0.02)
idx = panel.branch_combo.findText("feature/login")
print("branch combo:", [panel.branch_combo.itemText(i) for i in range(panel.branch_combo.count())])
if idx >= 0:
    panel.branch_combo.setCurrentIndex(idx)

def shoot(parent, title, body, primary=None, secondary=None):
    from zcode.confirm import AskDialog, PRIMARY, SECONDARY
    dlg = AskDialog(win, title, body, primary or PRIMARY, secondary or SECONDARY)
    dlg.show()
    for _ in range(30):
        app.processEvents(); time.sleep(0.02)
    subprocess.run(["scrot", "-o", "/downloads/reports/r148-git-delbranch-confirm-ar.png"])
    print("frame /downloads/reports/r148-git-delbranch-confirm-ar.png")
    print("title:", dlg.windowTitle(), "| body:", dlg.body.text())
    print("buttons:", [dlg.secondary_btn.text(), dlg.primary_btn.text()],
          "| primary x=%d secondary x=%d" % (dlg.primary_btn.x(), dlg.secondary_btn.x()))
    print("panel behind:", panel.branch_combo.currentText())
    os._exit(0)

confirm.ask = shoot
panel.git_del_branch()
print("no dialog appeared")
