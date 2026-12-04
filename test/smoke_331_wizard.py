"""3.31.0 New Project wizard: all 12 templates scaffold real files, dialog validates,
and the mainwindow wiring creates + opens the project. Offscreen-safe."""
import os
import re
import stat
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication, QMessageBox

app = QApplication(sys.argv)
from zcode.i18n import install_guards
install_guards()
from zcode import projectwizard
from zcode.projectwizard import ProjectWizardDialog, scaffold, template_ids

fails = []

def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)

AR = re.compile(r"[\u0600-ۿ]")

# 1. every template scaffolds: main file exists, files non-empty, name substituted
ids = template_ids()
check("28 templates (12 original + 16 stage E)", len(ids) == 28)
for tid in ids:
    root = tempfile.mkdtemp()
    proj = os.path.join(root, "demo-app")
    os.makedirs(proj)
    main_file, written = scaffold(tid, "demo-app", proj, git_init=False)
    ok = os.path.isfile(main_file) and len(written) >= 2
    empty = []
    for rel in written:
        p = os.path.join(proj, rel)
        if not (os.path.isfile(p) and (os.path.getsize(p) > 0 or rel.endswith('__init__.py'))):
            empty.append(rel)
    leftover = []
    for rel in written:
        with open(os.path.join(proj, rel), encoding="utf-8") as f:
            if "{name}" in f.read() or "{modname}" in f.read():
                leftover.append(rel)
    check("scaffold %s" % tid, ok and not empty and not leftover)

# 2. bash main.sh is executable; git init creates .git
root = tempfile.mkdtemp(); proj = os.path.join(root, "shproj"); os.makedirs(proj)
mf, _ = scaffold("bash", "shproj", proj, git_init=True)
check("bash main.sh executable", os.stat(mf).st_mode & stat.S_IXUSR)
check("git init ran", os.path.isdir(os.path.join(proj, ".git")))

# 3. python-cli main.py actually runs
root = tempfile.mkdtemp(); proj = os.path.join(root, "cliproj"); os.makedirs(proj)
mf, _ = scaffold("python-cli", "cliproj", proj)
import subprocess
r = subprocess.run([sys.executable, mf], capture_output=True, text=True, timeout=20)
check("python-cli runs", r.returncode == 0 and "cliproj" in r.stdout)

# 4. dialog validation + result; labels single-language in EN mode
d = ProjectWizardDialog(base_dir=tempfile.mkdtemp())
d.name.setText("")
d._accept()
check("empty name rejected", d.result is None and d.err.text() != "")
d.name.setText("bad name!")
d._accept()
check("bad chars rejected", d.result is None)
d.name.setText("good-proj")
d._accept()
check("accept fills result", d.result is not None and d.result[1] == "good-proj"
      and d.result[0] == template_ids()[0] and d.result[3] is True)
check("dialog accepted", d.result is not None)
labels = [d.windowTitle(), d.desc.text(), d.git.text()]
from PyQt5.QtWidgets import QLabel, QPushButton
labels += [b.text() for b in d.findChildren(QPushButton)]
labels += [d.types.item(i).text() for i in range(d.types.count())]
mixed = [t for t in labels if AR.search(t or "")]
check("dialog EN-mode single language", not mixed)

# 5. mainwindow wiring: fake the dialog, project gets created and opened
from zcode.mainwindow import MainWindow
w = MainWindow(tempfile.mkdtemp())
base = tempfile.mkdtemp()
class FakeDlg:
    result = ("static-site", "wired-proj", os.path.join(base, "wired-proj"), False)
    def exec_(self):
        return 1
orig = projectwizard.ProjectWizardDialog
projectwizard.ProjectWizardDialog = lambda parent, base_dir="": FakeDlg()
try:
    w.new_project_dialog()
finally:
    projectwizard.ProjectWizardDialog = orig
root = os.path.join(base, "wired-proj")
check("wired: files written", os.path.isfile(os.path.join(root, "index.html")))
check("wired: folder opened", w.explorer.root_path == root)
eds = [e for e in w._all_editors() if e.file_path and e.file_path.endswith("index.html")]
check("wired: main file open in editor", len(eds) == 1)

print("FAILS: " + (", ".join(fails) if fails else "none"))
print("TOTAL " + ("FAIL" if fails else "PASS"))
sys.exit(1 if fails else 0)
