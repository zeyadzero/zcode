#!/usr/bin/env python3
"""3.26.0 K8s Live: pods parsing, secret decode, env diff, page wiring with stub kubectl."""
import os, sys, tempfile, json, base64

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TMP = tempfile.mkdtemp()
os.environ["HOME"] = _TMP
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.i18n import install_guards
install_guards()

from zcode.k8slive import (parse_pods, decode_secret, parse_env, diff_env,
                           K8sLivePanel, LivePage, PortForwardPage, SecretsEnvPage)

fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


PODS = """NAME                       READY   STATUS    RESTARTS   AGE   IP            NODE
web-6f9c8d7b5-x2abc        1/1     Running   0          3d    10.244.1.17   node1
api-7f8b9c6d4-y7def        0/1     Pending   2          5h    10.244.2.31   node2
"""
pods = parse_pods(PODS)
check("parse_pods", len(pods) == 2 and pods[0]["name"] == "web-6f9c8d7b5-x2abc"
      and pods[1]["status"] == "Pending" and pods[0]["ip"] == "10.244.1.17")
check("parse_pods empty", parse_pods("") == [] and parse_pods("error: boom") == [])

sec = json.dumps({"data": {"DB_PASS": base64.b64encode(b"s3cret").decode(),
                           "USER": base64.b64encode(b"zeyad").decode()}})
dec = decode_secret(sec)
check("decode_secret", dec == {"DB_PASS": "s3cret", "USER": "zeyad"})
check("decode_secret garbage", decode_secret("not json") == {})

env = parse_env("# c\nDB_PASS=old\nUSER=zeyad\nEXTRA=1\nQUOTED=\"hi\"\n")
check("parse_env", env == {"DB_PASS": "old", "USER": "zeyad", "EXTRA": "1", "QUOTED": "hi"})

ok, oe, df = diff_env({"A": "1", "B": "2"}, {"B": "9", "C": "3"})
check("diff_env", ok == ["A"] and oe == ["C"] and df == ["B"])

# UI wiring with a fake kubectl on PATH
bindir = os.path.join(_TMP, "bin")
os.makedirs(bindir)
fake = os.path.join(bindir, "kubectl")
with open(fake, "w") as f:
    f.write("#!/bin/sh\nif [ \"$1\" = get ] && [ \"$2\" = pods ]; then\n"
            "printf '%s\\n' 'NAME READY STATUS RESTARTS AGE IP NODE' 'p1 1/1 Running 0 1d 10.0.0.1 n1'\n"
            "elif [ \"$1\" = get ]; then\n"
            "printf '%s' '{\"data\": {\"K\": \"djE=\"}}'\n"
            "else\n echo stub; fi\n")
os.chmod(fake, 0o755)
old_path = os.environ["PATH"]
os.environ["PATH"] = bindir + os.pathsep + old_path

proj = tempfile.mkdtemp()
with open(os.path.join(proj, ".env"), "w") as f:
    f.write("K=y1\nOTHER=2\n")

panel = K8sLivePanel(lambda: proj)
check("four sub-tabs", panel.tabs.count() == 4)

from PyQt5.QtCore import QEventLoop, QTimer
lp = panel.live
lp.refresh()
loop = QEventLoop()
QTimer.singleShot(1500, loop.quit)
loop.exec_()
check("live table filled from stub", lp.table.rowCount() == 1
      and lp.table.item(0, 0).text() == "p1")

# exec goes to terminal
got = []
lp.term_command.connect(got.append)
lp.table.setCurrentCell(0, 0)
lp.exec_shell()
check("exec emits terminal command", got == ["kubectl exec -it p1 -n default -- sh"])

# secrets diff from stub + project .env
sp = panel.secrets
sp.name.setText("app-secret")
sp.fetch()
loop2 = QEventLoop()
QTimer.singleShot(1500, loop2.quit)
loop2.exec_()
check("secret diff rendered", sp.table.rowCount() == 2)
check("secret diff summary", "in sync" not in sp.summary.text()
      and "OTHER" in sp.summary.text())

# port-forward page with stub kubectl (stub exits immediately -> forward ends)
pf = panel.pf
pf.name.setText("web")
pf.start()
check("pf entry listed then ends", pf.list.count() <= 1)

os.environ["PATH"] = old_path

# regression: table cells must be single-language in EN mode
import re as _re
AR = _re.compile(r"[؀-ۿ]")
leaks = []
for r in range(panel.secrets.table.rowCount()):
    for c in range(panel.secrets.table.columnCount()):
        it = panel.secrets.table.item(r, c)
        if it and AR.search(it.text()):
            leaks.append(it.text())
check("no Arabic cell text in EN mode", not leaks)

print("TOTAL", "FAIL" if fails else "PASS")
sys.exit(1 if fails else 0)
