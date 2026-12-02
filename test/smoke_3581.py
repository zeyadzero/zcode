import os, sys, time, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
fails = []
def check(n, c):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
from PyQt5.QtWidgets import QApplication, QPushButton, QTreeWidget, QLabel
app = QApplication([])
from zcode import quicktools as Q, cryptopanel as C, composehelp as H, panels as P
# --- secrets scan: bounded + threaded
root = tempfile.mkdtemp()
for i in range(300):
    d = os.path.join(root, "d%d" % i); os.makedirs(d)
    open(os.path.join(d, "f.txt"), "w").write("hello\n" * 50)
open(os.path.join(root, "leak.env"), "w").write("password = hunter2222\nAKIAABCDEFGHIJKLMNOP\n")
os.makedirs(os.path.join(root, "node_modules/x")); open(os.path.join(root, "node_modules/x/a.js"), "w").write("password=zzzzzzzz")
open(os.path.join(root, "bin.dat"), "wb").write(b"\0\1\2password=abcdefgh")
hits = []
res = Q.scan_secrets(root, Q.QuickTools.SECRET_RES, on_hit=lambda n, l: hits.append((n, l)))
check("secret scan finds leaks only in real text files", len(hits) == 2 and all("leak.env" in l for _, l in hits))
res = Q.scan_secrets(root, Q.QuickTools.SECRET_RES, max_files=50)
check("file cap honoured", res["capped"] and res["files"] <= 50)
st = {"n": 0}
res = Q.scan_secrets(root, Q.QuickTools.SECRET_RES, should_stop=lambda: True)
check("stop honoured", res["stopped"])
qt = Q.QuickTools(get_cwd=lambda: root)
go = [b for b in qt.findChildren(QPushButton) if b.text().startswith("Scan")][0]
t0 = time.time(); go.clicked.emit(); blocked = time.time() - t0
check("Scan click returns immediately (UI not blocked)", blocked < 0.5)
for _ in range(100):
    app.processEvents(); time.sleep(0.05)
    if go.isEnabled(): break
trees = [t for t in qt.findChildren(QTreeWidget) if t.headerItem().text(0).startswith("Type")]
check("scan finished and listed hits", go.isEnabled() and trees[0].topLevelItemCount() == 2)
# --- crypto
j = C.JwtStudio()
j.alg.setCurrentText("HS256")
check("HS: generate enabled", j.gen.isEnabled())
j.generate()
check("HS: secret generated", len(j.key.toPlainText().strip()) >= 32)
j.sign()
tok = j.token.toPlainText().strip()
check("HS: token signed", tok.count(".") == 2)
j.alg.setCurrentText("RS256"); j.generate()
for _ in range(100):
    app.processEvents(); time.sleep(0.05)
    if "BEGIN" in j.key.toPlainText(): break
check("RS: key pair generated + shown", "BEGIN PRIVATE KEY" in j.key.toPlainText() and "PUBLIC KEY" in j.out.toPlainText())
j.sign()
check("RS: token signed", j.token.toPlainText().count(".") == 2)
# --- compose
cd = tempfile.mkdtemp()
open(cd + "/compose.yaml", "w").write("services:\n  a:\n    image: x\n    environment:\n      P: ${GRAFANA_ADMIN_PASSWORD:?copy .env.example to .env}\n      U: ${GRAFANA_ADMIN_USER}\n")
open(cd + "/.env.example", "w").write("GRAFANA_ADMIN_PASSWORD=\nGRAFANA_ADMIN_USER=\n")
a = H.analyse(cd)
check("compose: missing required + no .env detected", a["required_missing"] == ["GRAFANA_ADMIN_PASSWORD"] and not a["has_env"])
ok, _m = H.create_env_from_example(cd)
check("compose: .env created, never overwritten", ok and not H.create_env_from_example(cd)[0])
open(cd + "/.env", "w").write("GRAFANA_ADMIN_PASSWORD=x\nGRAFANA_ADMIN_USER=y\n")
check("compose: filled .env clears it", not H.analyse(cd)["required_missing"] and not H.analyse(cd)["blank_missing"])
check("compose: humanize raw error", H.humanize('error while interpolating services.g.environment.X: required variable GRAFANA_ADMIN_PASSWORD is missing a value: copy .env.example to .env') == ["GRAFANA_ADMIN_PASSWORD"])
check("compose: empty ps state", H.is_empty_ps("NAME      IMAGE     COMMAND   SERVICE   CREATED   STATUS    PORTS\n") and not H.is_empty_ps("NAME IMAGE\nweb nginx"))
check("ssh permission denied explained", "key" in P.explain_ssh_error("scp: Permission denied (publickey).").lower())
print("FAILS:", fails or "none"); sys.exit(1 if fails else 0)
