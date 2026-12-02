import os, sys, tempfile, time, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(ROOT, "src"))
from zcode.taskpanel import detect_tasks, makefile_targets, summarize
fails = []
def chk(c, n):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
d = tempfile.mkdtemp()
open(d + "/package.json", "w").write(json.dumps({"scripts": {"build": "echo b", "test": "echo t"}}))
open(d + "/Makefile", "w").write(".PHONY: all\nall:\n\techo a\ntest:\n\techo mt\nX := 1\n")
os.makedirs(d + "/.zcode"); open(d + "/.zcode/tasks.json", "w").write(json.dumps({"tasks": [{"name": "hello", "command": "echo hi"}]}))
os.makedirs(d + "/tests")
ts = detect_tasks(d)
names = {(t["source"], t["name"]) for t in ts}
chk(("npm", "build") in names and ("npm", "test") in names, "npm scripts detected")
chk(("make", "all") in names and ("make", "test") in names and ("make", "X") not in names, "make targets detected, vars ignored")
chk(("tasks.json", "hello") in names, "user tasks.json")
chk(("python", "tests") in names, "python tests detected")
chk(makefile_targets(".PHONY: x\n") == [], "dot targets skipped")
chk(summarize("..\n3 passed in 0.1s\n", 0) == "3 passed in 0.1s", "summarize pytest")
chk(summarize("boom\n", 2) == "exit 2", "summarize fallback")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QCoreApplication
from zcode.i18n import install_guards
install_guards()
app = QApplication([])
from zcode.mainwindow import MainWindow
w = MainWindow(d)
tp = w.task_panel
tp.refresh()
chk(tp.list.count() >= 6, "panel lists tasks")
hello = [t for t in tp._tasks if t["name"] == "hello"][0]
tp.run_task(hello)
end = time.time() + 8
while tp.proc is not None and time.time() < end:
    app.processEvents()
chk("hi" in tp.output.toPlainText(), "real process output captured")
chk(tp.status.text().startswith(("OK","تمام")), "exit 0 reported OK")
bad = {"name": "bad", "cmd": "echo oops; exit 3", "kind": "task", "source": "x"}
tp.run_task(bad)
end = time.time() + 8
while tp.proc is not None and time.time() < end:
    app.processEvents()
chk(tp.status.text().startswith(("FAILED","فشل")) and "exit 3" in tp.status.text(), "nonzero exit reported FAILED")
print("FAILS: " + (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
