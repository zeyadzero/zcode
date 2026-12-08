# -*- coding: utf-8 -*-
"""Row 76 / R41: the server-only parts are named and marked, not missing.

The page in the Cloud tool must list all five server-only parts, and each state
must match what this machine really has: the test asks shutil.which and a socket
itself, and compares that to what the page says. A page that claims a CLI is
installed when it is not - or says "not in this build" for something that is
built - fails here.
"""
import os
import shutil
import socket
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402
from zcode import cloudpanel as C  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


app = QApplication.instance() or QApplication([])
states = C.server_states()
check("the page lists five server-only parts", len(states) == 5, len(states))

names = " ".join(n for n, _, _ in states)
for part in ("Cloud", "Sync", "Collab", "Publish", "SQL Server Agent"):
    check("the list names %s" % part, part in names, names[:80])

for n, st, nd in states:
    check("state is filled for %s" % n.split("|")[0].strip(), st.strip() and "|" in st, st)
    check("needs is filled for %s" % n.split("|")[0].strip(), nd.strip() and "|" in nd, nd)

# what the page measured has to agree with which() and a probe, asked here independently
facts = C.server_facts()
for cli in ("aws", "az", "gcloud"):
    real = shutil.which(cli) is not None
    check("the page agrees with which(%s)=%s" % (cli, real), facts["clis"][cli] == real,
          facts["clis"][cli])
try:
    s = socket.create_connection(("127.0.0.1", 1433), timeout=0.25)
    s.close()
    open_ = True
except OSError:
    open_ = False
check("the page agrees with a probe of 1433 (%s)" % open_, facts["sql_1433"] == open_,
      facts["sql_1433"])

# and the words have to follow the facts, not the other way round
cloud_state = states[0][1].split("|")[0]
if not any(facts["clis"].values()):
    check("no CLI installed is said in words", "none of aws" in cloud_state, cloud_state)
elif all(facts["clis"].values()):
    check("all CLIs installed is said in words", "all three CLIs" in cloud_state, cloud_state)
else:
    for cli, ok in facts["clis"].items():
        check("cloud line names %s as %s" % (cli, "installed" if ok else "missing"),
              cli in cloud_state, cloud_state)
sql_state = states[4][1].split("|")[0]
check("SQL Server line follows the probe",
      ("answers" in sql_state) == facts["sql_1433"], sql_state)

# sync / collab / publish have no code, so they must say so rather than look runnable
for idx in (1, 2, 3):
    check("part %d says it is not in this build" % idx,
          "not in this build" in states[idx][1], states[idx][1][:80])

# the widget itself builds and carries a pair on every label
page = C.ServerFeaturesPage()
labels = [w for row in page.rows for w in row]
check("the page built five rows of three labels", len(labels) == 15, len(labels))
check("every label carries an EN | AR pair",
      all("|" in getattr(w, "_i18n_orig", "") for w in labels),
      [getattr(w, "_i18n_orig", "")[:20] for w in labels if "|" not in getattr(w, "_i18n_orig", "")])
tabs = C.CloudTabsPanel()
check("the Cloud tool carries the new sub-tab first",
      tabs.tabs.count() == 4 and tabs.tabs.widget(0) is tabs.server, tabs.tabs.count())

print("FAILURES: %r" % (fails,) if fails else "ALL CHECKS PASSED")
sys.exit(1 if fails else 0)
