import sys, os, time, subprocess, tempfile
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication, QTabWidget
from PyQt5.QtGui import QGuiApplication
app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow

def pump(sec):
    for _ in range(int(sec / 0.15)):
        time.sleep(0.15); app.processEvents()

def shot(name):
    app.processEvents()
    QGuiApplication.primaryScreen().grabWindow(w.winId()).save(f"test/shots/{name}.png")
    print("shot:", name)

# git repo with history + changes
repo = "/tmp/zcode-demo-repo"
subprocess.run(["rm", "-rf", repo]); os.makedirs(repo)
def git(*a):
    subprocess.run(["git", "-c", "user.email=t@t.t", "-c", "user.name=t"] + list(a),
                   cwd=repo, capture_output=True)
git("init")
CODE = '''import os
import subprocess

def deploy(target):
    print("deploying", target)
    result = subprocess.run(["docker", "restart", target])
    return result.returncode == 0

def rollback(target):
    print("rolling back", target)
    return subprocess.run(["docker", "stop", target])
'''
open(f"{repo}/deploy.py", "w").write(CODE)
git("add", "."); git("commit", "-m", "init"); git("checkout", "-b", "feature/api")
open(f"{repo}/deploy.py", "w").write(CODE.replace(
    '    print("deploying", target)',
    '    print("deploying", target)\n    assert target, "target required"') + "\ndef healthcheck():\n    return True\n")

w = MainWindow(); w.resize(1350, 850); w.show()
pump(1.2)  # deferred extras

# 1. dashboard
shot("50-dashboard")

# 2. git gutter + branch UI
w.open_folder(repo)
w.open_path(repo + "/deploy.py")
pump(0.8)
ed = None
for e in w._all_editors():
    if e.file_path and e.file_path.endswith("deploy.py"):
        ed = e
assert ed is not None
pump(1.2)
w.tools_dock.setVisible(True)
w.tools_tabs.setCurrentWidget(w.git_panel)
w.git_panel.refresh()
pump(1.5)
shot("51-git-gutter")

# 3. diff view
w.open_diff(ed.file_path)
pump(0.6)
shot("52-git-diff")

# 4. code shot
for e in w._all_editors():
    if e.file_path and e.file_path.endswith("deploy.py"):
        w._group_of(e).setCurrentWidget(e)
        e.setFocus()
pump(0.3)
from PyQt5.QtWidgets import QFileDialog
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("/tmp/zcode-shot.png", "PNG"))
# the range picker is modal: under offscreen nobody can answer it and the test
# hung at exec_() instead of failing. Take the whole file.
import zcode.codeshot as _codeshot
_codeshot.pick_range = lambda parent, editor, total: (1, total)
w.code_shot()
pump(0.3)
import shutil; shutil.copy("/tmp/zcode-shot.png", "test/shots/53-code-shot-result.png")
print("shot: 53-code-shot-result (generated png)")

# 5. plugins tab
titles = [w.tools_tabs.tabText(i) for i in range(w.tools_tabs.count())]
for i, t in enumerate(titles):
    if "عداد" in t or "Word Count" in t:
        w.tools_tabs.setCurrentIndex(i)
        break
pump(0.3)
shot("54-plugins")

# 6. regex builder
w.tools_tabs.setCurrentWidget(w.quick_tools)
inner = w.quick_tools.findChild(QTabWidget)
inner.setCurrentIndex(3)
pump(0.3)
shot("55-regex-builder")
print("done")
