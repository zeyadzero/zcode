"""3.71.0: SSH saved-servers LOAD path against every ssh.json schema ever written.
User repro (real build): after restart, 3 saved connections with different
user/hosts all displayed the label of the LAST saved one. The loader must build
each row from its own record, for: current dicts, legacy strings, dicts with
missing keys, int ports, label-only dicts, wrapped {"servers": [...]}, and a
trailing-slash host. Each variant gets a FRESH panel (restart simulation)."""
import os, sys, tempfile, json
HOME = tempfile.mkdtemp(prefix="z3714home")
os.environ["HOME"] = HOME
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

fails = []
def chk(n, c, extra=""):
    print(("ok   " if c else "FAIL ") + n, extra)
    if not c:
        fails.append(n)

from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.panels import SSHPanel

STATE = SSHPanel.state_file
os.makedirs(os.path.dirname(STATE), exist_ok=True)

def fresh_panel():
    p = SSHPanel()
    labels = [p.saved.item(i).text() for i in range(p.saved.count())]
    p.setParent(None)
    p.deleteLater()
    app.processEvents()
    return labels

# 1) current schema: 3 distinct dicts incl trailing-slash host, non-22 port, key
json.dump([
    {"user": "zeyad", "host": "172.16.237.100/", "port": "22", "key": ""},
    {"user": "zeyad", "host": "172.16.237.100", "port": "22", "key": ""},
    {"user": "vagrant", "host": "192.121.144", "port": "22", "key": ""},
], open(STATE, "w"))
labels = fresh_panel()
chk("current-schema 3 rows", len(labels) == 3, str(labels))
chk("current-schema labels distinct", len(set(labels)) == 3, str(labels))
chk("current-schema exact labels",
    labels == ["zeyad@172.16.237.100/", "zeyad@172.16.237.100", "vagrant@192.121.144"], str(labels))

# 2) legacy string schema "user@host -p 2222"
json.dump(["zeyad@172.16.237.100 -p 2222", "vagrant@192.121.144", "deploy@10.0.0.5 -p 2200"], open(STATE, "w"))
labels = fresh_panel()
chk("legacy-string 3 rows distinct", len(labels) == 3 and len(set(labels)) == 3, str(labels))
chk("legacy-string parsed", labels == ["zeyad@172.16.237.100:2222", "vagrant@192.121.144", "deploy@10.0.0.5:2200"], str(labels))

# 3) dicts with missing keys / int port
json.dump([
    {"host": "alpha.example.com"},
    {"host": "beta.example.com", "user": "ubuntu", "port": 2222},
    {"host": "gamma.example.com", "key": "~/.ssh/id_ed25519"},
], open(STATE, "w"))
labels = fresh_panel()
chk("sparse-dict 3 rows distinct", len(labels) == 3 and len(set(labels)) == 3, str(labels))
chk("sparse-dict parsed", labels == ["alpha.example.com", "ubuntu@beta.example.com:2222", "gamma.example.com  [key]"], str(labels))

# 4) label-only dicts (older hypothetical schema)
json.dump([{"label": "zeyad@172.16.237.100"}, {"name": "vagrant@192.121.144:2222"}], open(STATE, "w"))
labels = fresh_panel()
chk("label-only 2 rows distinct", labels == ["zeyad@172.16.237.100", "vagrant@192.121.144:2222"], str(labels))

# 5) wrapped schema {"servers": [...]}
json.dump({"servers": [{"user": "a", "host": "h1", "port": "22", "key": ""},
                       {"user": "b", "host": "h2", "port": "22", "key": ""}]}, open(STATE, "w"))
labels = fresh_panel()
chk("wrapped schema 2 rows distinct", labels == ["a@h1", "b@h2"], str(labels))

# 6) mixed bag in one file
json.dump(["old@legacy -p 2200", {"host": "new.example.com", "user": "n"}, {"label": "lab@el"}], open(STATE, "w"))
labels = fresh_panel()
chk("mixed 3 rows distinct", labels == ["old@legacy:2200", "n@new.example.com", "lab@el"], str(labels))

# 7) save through the form then reload: label from record, trailing slash stripped on save
json.dump([], open(STATE, "w"))
p = SSHPanel()
p.f_host.setText("172.16.237.100/")
p.f_user.setText("zeyad")
p.save_conn()
app.processEvents()
chk("trailing slash stripped on save", p._conns[0]["host"] == "172.16.237.100", str(p._conns))
p.setParent(None); p.deleteLater(); app.processEvents()
labels = fresh_panel()
chk("saved row reloads with own label", labels == ["zeyad@172.16.237.100"], str(labels))

# 8) the user's exact 3-profile sequence: save A, save B, save C, restart -> 3 distinct
json.dump([], open(STATE, "w"))
p = SSHPanel()
for u, h in (("zeyad", "172.16.237.100/"), ("zeyad", "172.16.237.100"), ("vagrant", "192.121.144")):
    p.f_host.setText(h); p.f_user.setText(u); p.f_port.setValue(22); p.f_key.setText("")
    p.save_conn(); app.processEvents()
p.setParent(None); p.deleteLater(); app.processEvents()
labels = fresh_panel()
# the slash entry is the same server after stripping -> merged into one row (edit-in-place)
chk("user sequence restart: dup merged, labels from records",
    labels == ["zeyad@172.16.237.100", "vagrant@192.121.144"], str(labels))

# 8b) three genuinely different servers -> three distinct rows after restart
json.dump([], open(STATE, "w"))
p = SSHPanel()
for u, h, po in (("zeyad", "172.16.237.100", 22), ("ubuntu", "10.20.30.40", 2222), ("vagrant", "192.121.144", 22)):
    p.f_host.setText(h); p.f_user.setText(u); p.f_port.setValue(po); p.f_key.setText("")
    p.save_conn(); app.processEvents()
p.setParent(None); p.deleteLater(); app.processEvents()
labels = fresh_panel()
chk("3 distinct servers restart: 3 distinct rows",
    labels == ["zeyad@172.16.237.100", "ubuntu@10.20.30.40:2222", "vagrant@192.121.144"], str(labels))

# 9) import from ~/.ssh/config then reload
os.makedirs(os.path.join(HOME, ".ssh"), exist_ok=True)
open(os.path.join(HOME, ".ssh", "config"), "w").write(
    "Host web1\n  HostName 203.0.113.10\n  User deploy\n  Port 2222\n\n"
    "Host db1\n  HostName 203.0.113.20\n  User postgres\n\nHost *\n  User ignored\n")
json.dump([], open(STATE, "w"))
p = SSHPanel()
p.import_ssh_config(); app.processEvents()
p.setParent(None); p.deleteLater(); app.processEvents()
labels = fresh_panel()
chk("import then restart: 2 distinct", labels == ["deploy@203.0.113.10:2222", "postgres@203.0.113.20"], str(labels))

print("FAILS:", len(fails), fails)
sys.exit(1 if fails else 0)
