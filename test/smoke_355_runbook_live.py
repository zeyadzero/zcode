"""3.55: runbook records editor typing live (no save needed), across several files, with explanations."""
import os, sys, tempfile, time, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(ROOT, "src"))
fails = []
def chk(c, n):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
from zcode import zrunbook
e = zrunbook.explain_edit("/p/app.py", "import os\n", "import os\nimport json\n\ndef load(p):\n    return json.load(open(p))\n\nclass Cfg:\n    pass\n")
pts = [a for a, _ in e["points"]]
chk("Added function `load`" in pts and "Added class `Cfg`" in pts and "Added import `json`" in pts, "py explanation lists new def/class/import")
chk(zrunbook.explain_edit("/p/n.py", "", "x=1\n")["new_file"], "empty->text is a new file")
yy = zrunbook.explain_edit("/p/c.yaml", "a: 1\n", "a: 1\nport: 80\n")
chk(any("port" in a for a, _ in yy["points"]), "yaml key added")
det = [a for a, _ in zrunbook.command_details("cat x.txt | grep -i foo > out.txt && ls")]
chk(any("Pipes" in a for a in det) and any("out.txt" in a for a in det) and any("&&" in a for a in det), "command details: pipe, redirect, &&")
from PyQt5.QtWidgets import QApplication
from zcode.i18n import install_guards
install_guards()
app = QApplication([])
from zcode.mainwindow import MainWindow
proj = tempfile.mkdtemp()
open(proj + "/a.py", "w").write("print('a')\n")
open(proj + "/b.py", "w").write("print('b')\n")
w = MainWindow(proj)
w.open_path(proj + "/a.py")
w.open_path(proj + "/b.py")
# start recording without a real terminal shell: set the log the way the panel does
rp = w.runbook_panel
zrunbook._private_dir(zrunbook.DATA); zrunbook._private_dir(zrunbook.SESSIONS)
rp._log = os.path.join(zrunbook.SESSIONS, "live1.jsonl")
rp.stop_btn.setEnabled(True)
with open(rp._log, "w") as f:
    f.write(json.dumps({"cmd": "pip install requests", "cwd": proj, "exit": 0, "t": time.time()}) + "\n")
w._runbook_begin()
eds = {os.path.basename(ed.file_path): ed for ed in w._rb_editors() if ed.file_path}
eds["a.py"].setText("print('a')\n\ndef hello():\n    print('hi')\n")      # typed, NOT saved
eds["b.py"].setText("print('b')\nimport sys\n")                          # typed, NOT saved
w.new_tab(content="", title="scratch")                                    # brand new unsaved file
for ed in w._rb_editors():
    if not ed.file_path: ed.setText("x = 1\n")
w._runbook_tick(); w._runbook_tick()   # first tick sees typing, second sees it quiet
time.sleep(0.01)
with open(rp._log, "a") as f:
    f.write(json.dumps({"cmd": "ls -la", "cwd": proj, "exit": 0, "t": time.time() + 1}) + "\n")
eds["a.py"].setText("print('a')\n\ndef hello():\n    print('hi')\n\ndef bye():\n    pass\n")
w._runbook_tick(force=True)            # what Stop does
rows = [json.loads(l) for l in open(rp._log)]
edits = [r for r in rows if r.get("type") == "edit"]
chk(len(edits) >= 4, "unsaved typing in 2 files + new file captured (%d edit events)" % len(edits))
chk(not os.path.exists(proj + "/b.py") or open(proj + "/b.py").read() == "print('b')\n", "files on disk untouched (nothing saved)")
paths = zrunbook.build(rp._log, title="Live", out_dir=tempfile.mkdtemp())
md = open(paths[0]).read(); ht = open(paths[1]).read(); sh = open(paths[2]).read()
steps = [l for l in md.splitlines() if l.startswith("## ")]
chk(len(steps) == 6, "numbered steps: pip, a, b, scratch, a again, ls -> %d" % len(steps))
chk(steps[0].startswith("## 1.") and steps[-1].startswith("## 6."), "steps numbered 1..N")
chk(md.count("**Explanation / الشرح:**") == 6, "every step has an explanation")
chk("Added function `hello`" in md and "Added function `bye`" in md, "a.py explanation names new functions, merged across rounds")
chk("Added import `sys`" in md or "import sys" in md, "b.py change described")
chk("Explanation" in ht and "step 1:" in sh and "step 6:" in sh, "html and sh carry explanations/numbering")
chk(os.stat(zrunbook.SESSIONS).st_mode & 0o777 == 0o700, "sessions dir stays 0700")
sec = zrunbook.explain_edit("/p/.env", "", "API_KEY=abc123supersecretvalue1234\n")
zrunbook.append_edit(rp._log, "/p/.env", "+API_KEY=sk-abcdefghijklmnopqrstuv", 1, 0, explain=sec)
p2 = zrunbook.build(rp._log, title="Live2", out_dir=tempfile.mkdtemp())
chk("sk-abcdefghijklmnopqrstuv" not in open(p2[0]).read(), "secrets in typed code are masked")
w._rb_timer.stop()
print("FAILS:", fails)
sys.exit(1 if fails else 0)
