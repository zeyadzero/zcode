#!/usr/bin/env python3
"""3.24.6 SSH panel: form, connect signal, saved-state roundtrip, legacy migration."""
import os, sys, json, tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TMP = tempfile.mkdtemp()
os.environ["HOME"] = _TMP  # hermetic: state file under tmp
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from PyQt5.QtWidgets import QApplication
from zcode.panels import SSHPanel

app = QApplication([])
fails = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


p = SSHPanel()
p.state_file = os.path.join(_TMP, "ssh.json")

# form -> connect (term_requested is wired by mainwindow as an attribute)
got = []
p.term_requested = lambda u, h, po, k: got.append((u, h, po, k))
p.f_host.setText("example.com")
p.f_user.setText("ubuntu")
p.f_port.setValue(2222)
p.f_key.setText("/home/me/.ssh/id_ed25519")
p.connect_now()
check("connect emits user/host/port/key",
      got == [("ubuntu", "example.com", "2222", "/home/me/.ssh/id_ed25519")])

got.clear()
p.f_host.setText("")
p.connect_now()
check("empty host blocked", got == [])

# save + roundtrip
p.f_host.setText("db.internal")
p.f_user.setText("root")
p.f_port.setValue(22)
p.f_key.setText("")
p.save_conn()
data = json.load(open(p.state_file))
check("state file is list of dicts",
      isinstance(data, list) and any(isinstance(x, dict) and x.get("host") == "db.internal"
                                     and x.get("user") == "root" for x in data))
p2 = SSHPanel()
p2.state_file = p.state_file
p2._load()
check("reload lists entry", p2.saved.count() == 1 and "db.internal" in p2.saved.item(0).text())

# click a saved entry loads the form
p2.saved.setCurrentRow(0)
p2._load_into_form(p2.saved.item(0))
check("saved click fills form", p2.f_host.text() == "db.internal" and p2.f_user.text() == "root")

# legacy string migration
json.dump(["legacy@old.box -p 2200"], open(p.state_file, "w"))
p3 = SSHPanel()
p3.state_file = p.state_file
p3._load()
check("legacy string migrated", p3.saved.count() == 1 and "old.box:2200" in p3.saved.item(0).text())
p3._load_into_form(p3.saved.item(0))
check("legacy fills form", p3.f_user.text() == "legacy" and p3.f_host.text() == "old.box"
      and p3.f_port.value() == 2200)

# _ssh_base builds -p and -i
p.f_host.setText("h1")
p.f_user.setText("u1")
p.f_port.setValue(2201)
p.f_key.setText("/k")
base = p._ssh_base()
check("ssh base has -p/-i/target",
      base[:2] == ["ssh", "-p"] and "2201" in base and "-i" in base and base[-1] == "u1@h1")

# delete
p2.saved.setCurrentRow(0)
p2.rm_conn()
check("delete removes entry", p2.saved.count() == 0
      and json.load(open(p.state_file)) == [])

print("TOTAL", "FAIL" if fails else "PASS")
sys.exit(1 if fails else 0)
