"""3.2.0 smoke: error system, monitor, env manager, IaC, builders, secscan, multiserver, shelltrace."""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])

from zcode import errors, envmanager, securityscan, shelltrace, multiserver, monitor, iacpanel, dockerbuilders, errorpanel, livelint

passed = failed = 0
def check(name, cond):
    global passed, failed
    if cond: passed += 1; print("ok -", name)
    else: failed += 1; print("FAIL -", name)

# --- error parsing per language ---
e = errors.parse_errors('  File "/t/a.py", line 4, in <module>\nTypeError: unsupported type')
check("py traceback parsed", e and e[0]["line"] == 4 and "TypeError" in e[0]["msg"])
e = errors.parse_errors("/t/a.cpp:7:3: error: expected ';' before 'x'")
check("gcc parsed", e and e[0]["line"] == 7 and e[0]["lang"] == "cpp")
e = errors.parse_errors("main.go:9:2: undefined: foo")
check("go parsed", e and e[0]["lang"] == "go")
e = errors.parse_errors("/t/s.sh: line 3: foo: command not found")
check("bash parsed", e and e[0]["line"] == 3)
e = errors.parse_errors("/t/a.js:2\nconst x = ;\n^\nSyntaxError: Unexpected token ';'")
check("node syntax parsed", e and e[0]["line"] == 2)

# --- explain + fixes ---
rid, ar, en, fix, m = errors.explain("invalid syntax", "python")
check("py colon explained bilingual", rid == "py_colon" and ":" in ar and "colon" in en)
nt, d = errors.apply_fix("if x == 1\n    pass\n", 0, fix, m)
check("colon fix applied", nt.splitlines()[0] == "if x == 1:")
rid, _, _, fix, m = errors.explain("EOL while scanning string literal", "python")
nt, d = errors.apply_fix('x = "abc\n', 0, fix, m)
check("quote fix applied", nt and '"abc"' in nt)
rid, _, _, fix, m = errors.explain("Expecting property name enclosed in double quotes", "json")
nt, d = errors.apply_fix('{"a": 1,}\n', 0, fix, m)
check("json trailing comma fixed", nt and ",}" not in nt)
rid, _, _, fix, m = errors.explain("name 'pritn' is not defined", "python")
nt, d = errors.apply_fix("def printer():\n    pass\npritn(1)\n", 2, fix, m)
check("name suggestion applied", nt and "printer(1)" in nt)
rid, _, _, fix, m = errors.explain("expected ‘,’ or ‘;’ before ‘return’", "cpp")
check("smart-quote semi rule", rid == "cpp_semi")

# --- livelint coverage (tools present in sandbox) ---
check("cpp lint", livelint.lint_text("cpp", "int main(){\n int x = 1\n}\n"))
check("js lint", livelint.lint_text("js", "const a = ;\n"))
check("go lint", livelint.lint_text("go", "package main\nfunc main() {\n x := \n}\n"))
check("py lint", livelint.lint_text("python", "def f()\n"))

# --- env manager ---
rows = envmanager.parse_env("A=1\nDB_PASS=secret123\nAPI_TOKEN=tok\n# comment\n")
check("env parse", len(rows) == 3 and rows[1] == ("DB_PASS", "secret123"))
env = envmanager.EnvManager()
check("env sensitive detection", env._is_sensitive("DB_PASS") and not env._is_sensitive("A"))
tmp = tempfile.mkdtemp()
p = os.path.join(tmp, ".env")
with open(p, "w") as f:
    f.write("A=1\nDB_PASS=secret123\n")
env.path.setText(p)
env.load()
check("env loads into table", env.table.rowCount() == 2)
# save() asks before overwriting an existing .env, and that box is modal: with nobody to
# answer it the test hung here (rc=124). Answer "continue" for this call only.
from zcode import danger as _danger
_real_ask = _danger.ask
_danger.ask = lambda *a, **k: True
env.save()
_danger.ask = _real_ask
check("env saved 600", oct(os.stat(p).st_mode)[-3:] == "600")

# --- security scan ---
os.makedirs(os.path.join(tmp, "proj"), exist_ok=True)
with open(os.path.join(tmp, "proj", "Dockerfile"), "w") as f:
    f.write("FROM ubuntu:latest\nUSER root\n")
with open(os.path.join(tmp, "proj", "main.tf"), "w") as f:
    f.write('cidr_blocks = ["0.0.0.0/0"]\n')
fs = securityscan.scan_dir(os.path.join(tmp, "proj"))
sevs = [f[0] for f in fs]
check("secscan flags root+latest+open cidr", sevs.count("HIGH") >= 3)

# --- inventory builder ---
iac = iacpanel.IaCPanel()
from PyQt5.QtWidgets import QTableWidgetItem
iac.inv_table.insertRow(0)
for c, v in enumerate(("web1", "1.2.3.4", "ubuntu", "web,prod")):
    iac.inv_table.setItem(0, c, QTableWidgetItem(v))
txt = iac._inv_text()
check("inventory groups", "[web]" in txt and "[prod]" in txt and "ansible_user=ubuntu" in txt)

# --- docker builders ---
db = dockerbuilders.DockerBuilders()
db.pkgs.setText("curl")
db._gen_dockerfile()
out = db.df_out.toPlainText()
check("dockerfile generated", "FROM" in out and "EXPOSE 8000" in out and "curl" in out)
db.svc_name.setText("web"); db.svc_ports.setText("80:80"); db._add_svc()
check("compose generated", "services:" in db.compose_out.toPlainText() and "web:" in db.compose_out.toPlainText())

# --- shell trace ---
sh = os.path.join(tmp, "t.sh")
with open(sh, "w") as f:
    f.write("x=1\necho $x\n")
lines, rc = shelltrace.trace_script(sh)
check("bash -x trace", rc == 0 and any("x=1" in l for l in lines))

# --- multiserver save/load roundtrip ---
multiserver.SERVERS_FILE = os.path.join(tmp, "servers.json")
multiserver.save_servers([{"name": "a", "host": "h", "user": "u", "port": 22}])
check("servers roundtrip", multiserver.load_servers()[0]["host"] == "h")

# --- monitor tick ---
mon = monitor.MonitorPanel()
mon.tick(); mon.tick()
check("monitor reads /proc", len(mon.mem.values) > 0 and 0 <= mon.mem.values[-1] <= 100)

# --- error panel widget ---
ep = errorpanel.ErrorPanel()
ep.set_errors(errors.parse_errors('  File "/t/a.py", line 4, in <module>\nNameError: name \'x\' is not defined'))
check("error panel shows+explains", ep.tree.topLevelItemCount() == 1 and "معرّف" in ep.explain.toPlainText() or "Undefined" in ep.explain.toPlainText())

print("\n%d passed, %d failed" % (passed, failed))
sys.exit(1 if failed else 0)
