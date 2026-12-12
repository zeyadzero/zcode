"""Row 133 -- VACUUM leaves the transaction for its own statement and comes back.

The defect the row records: VACUUM failed with "VACUUM cannot run inside a transaction block"
because the PostgreSQL connection sits in transaction mode. run_maintenance now turns autocommit
on for that one statement and restores the connection afterwards. This pins that behaviour, so a
later change cannot quietly put VACUUM back inside the transaction.

Run: xvfb-run -a python3 test/test_rows_133_maintenance_autocommit.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication([])
from zcode import dbstudio  # noqa: E402

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-58s %s  got=%r want=%r %s" % (name, "OK " if ok else "FAIL", got, want, extra))
    if not ok:
        fails.append(name)


class FakeDB(object):
    def __init__(self, autocommit=False):
        self.autocommit = autocommit
        self.rollbacks = 0
        self.commits = 0
    def rollback(self):
        self.rollbacks += 1
    def commit(self):
        self.commits += 1


class FakeBackend(object):
    def __init__(self, kind, autocommit=False):
        self.kind = kind
        self._db = FakeDB(autocommit)
        self.seen = []
        self.seen_autocommit = []
    def execute(self, sql):
        self.seen.append(sql)
        self.seen_autocommit.append(getattr(self._db, "autocommit", None))
        return [], [], "done"


# PostgreSQL: autocommit is on for the statement and back off afterwards
b = FakeBackend("PostgreSQL", autocommit=False)
dbstudio.run_maintenance(b, "zz_pg_probe", "optimize")
check("133 the statement reached the server", len(b.seen), 1)
check("133 it is the VACUUM (ANALYZE) form", b.seen[0].upper().startswith("VACUUM (ANALYZE)"), True, extra=str(b.seen[0]))
check("133 autocommit was ON while it ran", b.seen_autocommit[0], True)
check("133 and OFF again afterwards", b._db.autocommit, False)
check("133 the open transaction was rolled back first", b._db.rollbacks, 1)

# already in autocommit: left alone, no rollback
b2 = FakeBackend("PostgreSQL", autocommit=True)
dbstudio.run_maintenance(b2, "t", "analyze")
check("133 autocommit stays on when it already was", b2._db.autocommit, True)
check("133 nothing rolled back", b2._db.rollbacks, 0)
check("133 ANALYZE still ran", b2.seen[0].upper().startswith("ANALYZE"), True, extra=str(b2.seen[0]))

# another engine: the flag is not touched at all
b3 = FakeBackend("MariaDB", autocommit=False)
dbstudio.run_maintenance(b3, "t", "analyze")
check("133 MariaDB keeps its own autocommit", b3._db.autocommit, False)
check("133 and still ran the statement", len(b3.seen), 1)

# a failing statement still restores the connection
class Boom(FakeBackend):
    def execute(self, sql):
        self.seen.append(sql)
        self.seen_autocommit.append(self._db.autocommit)
        raise RuntimeError("server said no")


b4 = Boom("PostgreSQL", autocommit=False)
try:
    dbstudio.run_maintenance(b4, "t", "optimize")
except Exception as ex:
    print("   the failure came back out: %s" % ex)
check("133 a failure still turns autocommit back off", b4._db.autocommit, False)
check("133 and the failure is not swallowed", b4.seen_autocommit[0], True)

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
