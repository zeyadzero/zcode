import os, sys, json, tempfile, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_T = tempfile.mkdtemp(); os.environ["HOME"] = _T; os.environ["XDG_DATA_HOME"] = _T + "/d"; os.environ["XDG_CONFIG_HOME"] = _T + "/c"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QSettings
app = QApplication([])
from zcode.i18n import install_guards; install_guards()
from zcode import zrunbook
from zcode.runbookpanel import RunbookPanel
fails = []
def check(n, c):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
os.makedirs(zrunbook.SESSIONS, exist_ok=True)
log = os.path.join(zrunbook.SESSIONS, "20260101-000000.jsonl")
zrunbook.log_command(log, 0, "/tmp", "ls -la")
opened = []
p = RunbookPanel(lambda: None, opened.append)
mine = tempfile.mkdtemp()
QSettings("Zeyad", "Z Code").setValue("runbook/out_dir", mine)
check("panel reads chosen dir", p._out_dir() == mine)
p.refresh(); p.list.setCurrentRow(0); p.open_selected()
check("built into chosen dir", os.path.exists(os.path.join(mine, "20260101-000000.md")))
check("opened in IDE", opened and opened[0].startswith(mine))
check("not written to default dir", not os.path.exists(os.path.join(zrunbook.OUT, "20260101-000000.md")))
print("FAILS:", fails or "none"); sys.exit(1 if fails else 0)
