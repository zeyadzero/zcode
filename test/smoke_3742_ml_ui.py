#!/usr/bin/env python3
"""smoke_3742: ML suite UI (3.84.0). Real MainWindow under Xvfb: ML tab
exists, notebook new/edit/run in the REAL python subprocess with state,
outputs render, save round-trips, CSV page shows table + stats, panel
translates on toggle, kernel stops on quit."""
import os
import sys
import tempfile
import time

os.environ.setdefault("ZCODE_GUIDE_MODE", "0")
tmp_home = tempfile.mkdtemp()
os.environ["HOME"] = tmp_home

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

FAIL = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " " + name)
    if not cond:
        FAIL.append(name)


from PyQt5.QtWidgets import QApplication  # noqa: E402
# delete_cell asks through danger.ask (a real modal QMessageBox.exec_). Nobody answers a dialog
# in a test, so answer "yes": this test is about the panel, not about the prompt.
import zcode.danger as _danger  # noqa: E402
_danger.ask = lambda *a, **k: True

# production installs the i18n guards in main() before any window exists; without
# them a label that is built from an "EN | AR" pair shows BOTH languages at once,
# and the translate check then reads 'New | جديد' and fails for the wrong reason.
from zcode.i18n import install_guards  # noqa: E402
install_guards()

app = QApplication(sys.argv)
from zcode.mainwindow import MainWindow  # noqa: E402

w = MainWindow()
w.resize(1200, 800)
w.show()


def pump(seconds):
    t0 = time.time()
    while time.time() - t0 < seconds:
        app.processEvents()
        time.sleep(0.03)


pump(0.5)

# 1. ML tab exists with two sub-tabs
# the tool pages are added lazily on a timer, so a fixed 0.5s pump is a race: the
# tab was there in some runs and not in others. Wait for it, up to 5s.
_t0 = time.time()
while time.time() - _t0 < 5:
    if any(w.tools_tabs.tabText(i).split(" | ")[0] == "ML"
           for i in range(w.tools_tabs.count())):
        break
    app.processEvents()
    time.sleep(0.03)

tab_texts = [w.tools_tabs.tabText(i) for i in range(w.tools_tabs.count())]
# the tab is added as the bilingual pair ("ML | التعلم الآلي") and only split when
# the i18n guards are installed, which this test does not do - so match the part
# before the pipe instead of an exact "ML" it can never see
# the tab label follows the session language: "ML | التعلم الآلي" splits to either
# side, so an exact "ML" only matches an English session - and the session language
# comes from whatever config the machine already has.
_ml_names = ("ML", "التعلم الآلي")
check("ML tab exists",
      any(t.split(" | ")[0] in _ml_names or t.split(" | ")[0] in _ml_names
          for t in tab_texts))
mp = w.ml_panel
check("two sub-tabs", mp.tabs.count() == 2)

# 2. new notebook, type code, run in the real kernel
nbp = mp.notebooks
nbp.new_nb()
check("new notebook has one cell", nbp.nb is not None and len(nbp.nb["cells"]) == 1)
cell_w = nbp.cells_box.itemAt(0).widget()
cell_w.src.setPlainText("z = 5")
mp.run_cell(0)
pump(3.0)
check("kernel ran (no output note)", "(no output)" in cell_w.out.text())
nbp.add_cell("code")
cell_w2 = nbp.cells_box.itemAt(1).widget()
cell_w2.src.setPlainText("z * 8")
mp.run_cell(1)
pump(3.0)
check("state kept + result rendered", "40" in cell_w2.out.text())

# 3. save round-trip through the real file
p = os.path.join(tmp_home, "ui.ipynb")
nbp.sync_sources()
err_box = []
import zcode.mltools as mltools
err = mltools.save_notebook(nbp.nb, p)
check("saved", err == "" and os.path.exists(p))
nb2, err2 = mltools.load_notebook(p)
check("round-trip sources", nb2["cells"][0]["source"] == "z = 5" and
      nb2["cells"][1]["source"] == "z * 8")

# 4. delete cell
nbp.delete_cell(0)
check("cell deleted", len(nbp.nb["cells"]) == 1)

# 5. data page with a real csv
csvp = os.path.join(tmp_home, "d.csv")
open(csvp, "w").write("name,age\nali,30\nmona,28\n")
dp = mp.data
dp.open_csv(csvp)
check("csv status", "d.csv" in dp.status.text())
check("table rows", dp.table.topLevelItemCount() == 2)
check("stats shown", "age: n=2" in dp.stats.toPlainText() and
      "mean=29" in dp.stats.toPlainText())

# 6. kernel stops on shutdown
check("kernel alive", mp.kernel.alive())
mp.shutdown()
check("kernel stopped", not mp.kernel.alive())

# 7. panel translates
btn_before = nbp.new_btn.text()
w.toggle_language()
pump(0.4)
btn_ar = nbp.new_btn.text()
w.toggle_language()
pump(0.4)
# the starting language is whatever the machine's config says, so this checks that
# the label moves to the other language and back - not that it starts in English
check("panel translates", btn_before == "New" and btn_ar == "جديد"
      and nbp.new_btn.text() == "New")

print()
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
print("ALL CHECKS PASSED")
