"""3.29.0: Runbook as code - edit capture on save, .zrunbook bundle, edit-step coalescing,
preview/external wiring."""
import sys, os, json, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

fails = []
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)

from zcode import zrunbook

tmp = tempfile.mkdtemp()
log = os.path.join(tmp, "s1.jsonl")
now = time.time()
with open(log, "w") as f:
    f.write(json.dumps({"cmd": "docker ps", "cwd": tmp, "exit": 0, "t": now}) + "\n")
zrunbook.append_edit(log, os.path.join(tmp, "app.py"), "@@ -1 +1 @@\n-old\n+new", 1, 1)
zrunbook.append_edit(log, os.path.join(tmp, "app.py"), "@@ -3,0 +4 @@\n+extra", 1, 0)
zrunbook.append_edit(log, os.path.join(tmp, "other.py"), "", 0, 0)
with open(log, "a") as f:
    f.write(json.dumps({"cmd": "df -h", "cwd": tmp, "exit": 0, "t": now + 5}) + "\n")

out = tempfile.mkdtemp()
paths = zrunbook.build(log, title="T", out_dir=out)
md = open(paths[0]).read()
htmldoc = open(paths[1]).read()
check("edit step rendered bilingual", "Edit file `" in md and "تعديل" in md)
check("consecutive same-file edits coalesced into one step", md.count("## ") == 4 and "+2 / -1" in md)
check("diff block in md", "```diff" in md and "+new" in md and "+extra" in md)
check("edit step in html", "Edit file</bdi> <code>" in htmldoc and "تعديل" in htmldoc)
check("zrunbook bundle written", os.path.exists(paths[3]))

title2, events = zrunbook.load_bundle(paths[3])
check("bundle roundtrip", title2 == "T" and len(events) == 5)
out2 = tempfile.mkdtemp()
paths2 = zrunbook.build_bundle(paths[3], out_dir=out2)
check("bundle rebuilds the runbook", os.path.exists(paths2[0]) and "Edit file `" in open(paths2[0]).read())

# --- GUI: save capture + opening a .zrunbook in the IDE ---
from PyQt5.QtWidgets import QApplication
app = QApplication.instance() or QApplication(sys.argv)
from zcode.i18n import install_guards
install_guards()
from zcode.mainwindow import MainWindow
w = MainWindow(tempfile.mkdtemp()); app.processEvents()

rlog = os.path.join(tmp, "rec.jsonl")
open(rlog, "w").close()
w.runbook_panel._log = rlog
w.runbook_panel.stop_btn.setEnabled(True)

fp = os.path.join(tmp, "code.py")
open(fp, "w").write("a = 1\n")
w.open_path(fp)
ed = w.current_editor()
check("editor opened", ed is not None and ed.file_path == fp)
ed.setText("a = 1\nb = 2\n")
w.save_current()
rows = [json.loads(l) for l in open(rlog) if l.strip()]
edits = [r for r in rows if r.get("type") == "edit"]
check("save captured as edit step while recording",
      len(edits) == 1 and edits[0]["added"] == 1 and edits[0]["removed"] == 0)
check("edit row carries the diff", "+b = 2" in edits[0].get("diff", ""))

w.runbook_panel.stop_btn.setEnabled(False)
ed.setText("a = 1\nb = 3\n")
w.save_current()
rows2 = [json.loads(l) for l in open(rlog) if l.strip()]
check("no capture after recording stopped",
      len([r for r in rows2 if r.get("type") == "edit"]) == 1)

shown = []
w._show_preview_file = lambda p: shown.append(p)
w.open_path(paths[3])
opened = [e.file_path for e in w._all_editors() if e.file_path]
check("zrunbook opens the built md in the editor", any(p.endswith(".md") for p in opened))
check("zrunbook preview requested", any(p.endswith(".html") for p in shown))

print("TOTAL PASS" if not fails else "FAILS: %d" % len(fails))
sys.exit(1 if fails else 0)
