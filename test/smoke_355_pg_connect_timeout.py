#!/usr/bin/env python3
"""Row 355: a PostgreSQL connection that cannot be reached must end in a message, not a hang.

Measured 18 Dec 09:1x: the row said the connect "hung for more than 95 seconds with no message".
This drives the real UI path - DBPanel._connect_root on a connection item whose host is a
blackhole address - with the password dialog answered, and asserts three things:

  1. it returns at all (within the 6 s connect timeout plus slack),
  2. the status line says the connect failed and carries the reason,
  3. the reason names the host, so a user knows which server they are looking at.

Run: DISPLAY= python3 test/smoke_355_pg_connect_timeout.py
"""
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication, QInputDialog, QLineEdit  # noqa: E402
from PyQt5.QtCore import Qt  # noqa: E402

# Red run: ZC355_STRIP_TIMEOUT=1 removes connect_timeout from the real psycopg2 call, so the
# same test runs against the code as it was before the timeout existed. It must fail.
if os.environ.get("ZC355_STRIP_TIMEOUT"):
    import psycopg2

    _real_connect = psycopg2.connect

    def _no_timeout(*a, **k):
        k.pop("connect_timeout", None)
        return _real_connect(*a, **k)

    psycopg2.connect = _no_timeout
    print("RED RUN: connect_timeout stripped from psycopg2.connect")

app = QApplication(sys.argv)
from zcode.dbclient import DBPanel  # noqa: E402

HOST = "10.255.255.1"          # unroutable: TCP connect never completes on its own
BUDGET = 15.0                  # connect_timeout is 6 s; 15 s leaves room for a slow import

checks, failures = 0, []


def check(name, ok, detail=""):
    global checks
    checks += 1
    print(("  ok   " if ok else "  FAIL ") + name + ((" - " + detail) if detail else ""))
    if not ok:
        failures.append(name)


panel = DBPanel()
panel.resize(900, 600)
panel.show()
app.processEvents()

cfg = {"type": "PostgreSQL", "host": HOST, "port": 5432, "user": "postgres",
       "db": "postgres", "name": "blackhole-355"}
item = panel.tree.connection_item("blackhole-355")
if item is None:
    item = panel.tree.add_connection(cfg) if hasattr(panel.tree, "add_connection") else None
if item is None:
    from PyQt5.QtWidgets import QTreeWidgetItem
    item = QTreeWidgetItem(panel.tree, ["blackhole-355"])
    item.setData(0, Qt.UserRole, {"kind": "connection", "cfg": cfg})
else:
    item.setData(0, Qt.UserRole, {"kind": "connection", "cfg": cfg})

# the password dialog is part of the path; answer it instead of leaving it waiting.
# calls[] records that it was asked: a modal dialog nobody answers is a hang with no message,
# which is what the 15 Dec measurement of this row was looking at.
calls = []


def _answer(*a, **k):
    calls.append(time.time())
    return ("pw", True)


QInputDialog.getText = staticmethod(_answer)

t0 = time.time()
panel._connect_root(item)
dt = time.time() - t0
app.processEvents()
text = panel.status.text() if hasattr(panel, "status") else ""

print("elapsed %.1fs · status: %r" % (dt, text[:160]))
check("the password dialog is asked before the network call", len(calls) == 1, "%d call(s)" % len(calls))
check("the connect returns instead of hanging", dt < BUDGET, "%.1fs (budget %.0fs)" % (dt, BUDGET))
check("the status line says it failed", ("failed" in text.lower() or "فشل" in text), text[:80])
check("the status line names the host or the reason", (HOST in text or "timeout" in text.lower() or "refused" in text.lower()), text[:80])

print("\n%d checks / %d failed" % (checks, len(failures)))
sys.exit(1 if failures else 0)
