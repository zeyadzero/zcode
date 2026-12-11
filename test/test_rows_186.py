"""Row 186 -- a failed Mongo run must not leave the previous rows on screen.

The page already reported the failure in its status label, but the grid still held the last
successful answer, so stale rows read as a fresh result. This drives the page twice: a run
that returns rows, then a run that raises, and reads the grid after each.

Run: xvfb-run -a python3 test/test_rows_186.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import datapanel as D  # noqa: E402
from zcode import dbstudio as S  # noqa: E402
from zcode import i18n  # noqa: E402

fails = []


def check(name, got, want):
    ok = got == want
    print("%-56s %s  got=%s want=%s" % (name, "OK " if ok else "FAIL", got, want))
    if not ok:
        fails.append(name)


class FakeBackend:
    kind = "MongoDB"
    cfg = {"db": "shop"}
    _db = object()

    def __init__(self):
        self.fail = False


be = FakeBackend()
real = S.mongo_aggregate


def fake_agg(backend, coll, pipeline):
    if backend.fail:
        raise RuntimeError("server selection timeout")
    return ["_id", "name"], [("1", "zeyad"), ("2", "mona")]


S.mongo_aggregate = fake_agg

i18n._CURRENT = "ar"
p = D.MongoPage(lambda: {"shop": be})
p.resize(900, 600)
p.show()
app.processEvents()
p.coll.addItem("users")
p.pipe.setPlainText("[]")

# first run: two rows land in the grid
p.run_pipeline()
app.processEvents()
check("186 the first run shows its rows", p.result.rowCount(), 2)
check("186 the status counts them", "2" in p.status.text(), True)

# second run: the server fails, and the old rows must go
be.fail = True
p.run_pipeline()
app.processEvents()
check("186 a failed run leaves no rows on screen", p.result.rowCount(), 0)
check("186 and no columns either", p.result.columnCount(), 0)
err = p.err.text() if hasattr(p, "err") else ""
print("   error line: %s" % err[:110])
check("186 the failure is stated", err.strip() != "", True)
check("186 the status is not left saying 2 rows", "2" in p.status.text(), False)

# and a good run after the failure fills it again
be.fail = False
p.run_pipeline()
app.processEvents()
check("186 a later good run fills the grid again", p.result.rowCount(), 2)
# the label keeps its last words but must be hidden: what the user sees is what counts
check("186 the error line is hidden after a good run", p.err.isVisible(), False)

S.mongo_aggregate = real
print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
