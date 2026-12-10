"""3.17.0: Problems dock showing a live LSP diagnostic.

The dev env has no pylsp, so the shot wires tools/fake_lsp.py in as the
python server - the ENTIRE real pipeline runs (background client start,
didOpen, publishDiagnostics over JSON-RPC, merge into Problems); only the
server binary is a fixture. Said honestly in the report."""
import os
import sys
import time
import tempfile

sys.path.insert(0, "src")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="zc-shots317-")
from PyQt5.QtWidgets import QApplication

app = QApplication([])
import zcode.lspclient as lc  # noqa: E402
from zcode.mainwindow import MainWindow  # noqa: E402

lc.SERVERS["python"] = ([sys.executable, os.path.abspath("tools/fake_lsp.py")],
                        "test fixture")

tmp = tempfile.mkdtemp(prefix="zc-shot317-")
py = os.path.join(tmp, "app.py")
open(py, "w").write(
    'import os\n\n\ndef deploy(target: str) -> bool:\n'
    '    print(f"deploying {target}")  # lsp checks this file\n'
    '    return os.path.exists(target)\n\n\n'
    'deploy("/opt/zcode")\n')

w = MainWindow(tmp)
w.resize(1500, 900)
w.show()
w.open_path(py)

# wait for the fake server: client starts in a thread, didOpen pushes a
# diagnostic, the Problems dock fills
for _ in range(60):
    app.processEvents()
    time.sleep(0.1)
    if w.problems.topLevelItemCount():
        break
w.open_path(py)  # re-activate the editor tab after lazy extras settle
for _ in range(10):
    app.processEvents()
    time.sleep(0.1)

# reveal the Problems tab in the bottom dock so the LSP row is visible
from PyQt5.QtWidgets import QTabWidget
for tw in w.findChildren(QTabWidget):
    for i in range(tw.count()):
        if tw.tabText(i) in ("Problems", "المشاكل"):
            tw.setCurrentIndex(i)
for _ in range(6):
    app.processEvents()
    time.sleep(0.1)

shot = "/downloads/76-lsp-problems.png"
w.grab().save(shot)
client = w._lsp_clients.get("python")
print(shot, os.path.getsize(shot),
      "client_ready=%s" % (client.ready if client not in (None, False) else client),
      "problem_rows=%d" % w.problems.topLevelItemCount())
w._lsp_shutdown()
w.close()
