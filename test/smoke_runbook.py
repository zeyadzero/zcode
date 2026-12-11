import sys, os, time, glob, json
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QGuiApplication
app = QApplication(sys.argv)
from PyQt5.QtWidgets import QMessageBox
QMessageBox.information = staticmethod(lambda *a, **k: None)
QMessageBox.warning = staticmethod(lambda *a, **k: None)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
from zcode.mainwindow import MainWindow
w = MainWindow(); w.show()
app.processEvents()
fails = []
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (" " + extra if extra else ""))
    if not cond: fails.append(name)

# 1. runbook tab exists
names = [w.tools_tabs.tabText(i) for i in range(w.tools_tabs.count())]
check("runbook tab exists", any("Runbook" in n for n in names), str(names))
rb = w.runbook_panel
rb.title.setText("جلسة تجربة Arabic session")
# the recording is refused until a terminal tab shows an idle prompt ("nothing would be
# recorded: every terminal tab is busy"), and on a cold start the shell needs a few seconds
# to draw its first prompt - wait for it instead of pressing Start into an empty screen
_t0 = time.time()
while time.time() - _t0 < 25:
    app.processEvents()
    _tw = w.terminal.current()
    if _tw is not None and _tw.prompt_tail().strip().endswith(("$", "#", ">")):
        break
    time.sleep(0.05)
print("prompt before start:", repr((_tw.prompt_tail() if _tw is not None else "")[-40:]))

# 2. start recording -> terminal respawned with hook
rb.start()
time.sleep(1.0); app.processEvents()
t = w.terminal.current()
# the panel writes the red dot and the pair "recording terminal + editor | يسجّل الطرفية
# والمحرر…"; T() keeps one language, so match the real words in either and require one language
_st = rb.state.text()
check("recording state shown", "\u25cf" in _st and " | " not in _st
      and ("recording" in _st or "\u064a\u0633\u062c\u0651\u0644" in _st), _st)
check("log path armed", bool(rb._log))

# 3. run commands with secrets + arabic through the terminal
cmds = [
    'echo "deploy starting"',
    'aws configure set aws_access_key_id AKIAIOSFODNN7EXAMPLE',
    'mysql -u root -pSecretPass123 -e "select 1"',
    'curl https://user:p%40ssw0rd99@example.com/api',
    'echo "تجربة عربية في الترمينال"',
    'false',   # failing command -> exit code recorded
]
for c in cmds:
    t.run_command(c)
    time.sleep(0.45); app.processEvents()
time.sleep(1.2); app.processEvents()
check("(REC) prompt visible", "(REC)" in t.view.toPlainText())

# 4. stop + build
rb.stop()
time.sleep(1.5); app.processEvents()
check("stopped state", rb.start_btn.isEnabled())
log = rb._log
rows = [json.loads(l) for l in open(log) if l.strip()]
check("log file created", rb._log and os.path.exists(rb._log))
check("commands logged", len(rows) >= len(cmds), f"rows={len(rows)}")
recorded = "\n".join(r.get("cmd", "") for r in rows)
for c in ('aws configure', 'mysql -u root', 'curl https://', 'تجربة عربية', 'deploy starting'):
    check(f"logged: {c}", c in recorded)
check("exit code captured", any(r.get("code") != 0 for r in rows), str([r.get("code") for r in rows]))

# 5. built outputs
sessions = sorted(glob.glob(os.path.expanduser("~/.zeyad-runbook/sessions/*")))
from zcode import zrunbook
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

outs = glob.glob(os.path.join(zrunbook.DATA, "*")) + glob.glob(os.path.join(os.path.dirname(zrunbook.SESSIONS), "**", "*.md"), recursive=True)
# find the build outputs from zrunbook.build paths: rebuild from our log
paths = zrunbook.build(log)
check("build produced files", all(os.path.exists(p) for p in paths), str(paths))
md = ""
for p in paths:
    if p.endswith(".md"):
        md = open(p, encoding="utf-8").read()
html = ""
for p in paths:
    if p.endswith(".html"):
        html = open(p, encoding="utf-8").read()
check("md non-empty", len(md) > 100)
check("html non-empty", len(html) > 100)

# 6. masking: secrets must NOT appear anywhere in md/html/jsonl
allout = md + html + open(log, encoding="utf-8").read()
for secret, label in (("AKIAIOSFODNN7EXAMPLE", "aws key"),
                      ("SecretPass123", "mysql password"),
                      ("p%40ssw0rd99", "url password"),
                      ("p@ssw0rd99", "url password decoded")):
    check(f"masked: {label}", secret not in allout)
check("arabic preserved in md", "تجربة عربية" in md)

# 7. screenshot of the runbook tab
w.tools_tabs.setCurrentWidget(rb)
app.processEvents(); time.sleep(0.3)
QGuiApplication.primaryScreen().grabWindow(w.winId()).save("test/shots/40-runbook-tab.png")
print("shot: 40-runbook-tab")
print("FAILS:", fails if fails else "none")
app.exit(0 if not fails else 1)
