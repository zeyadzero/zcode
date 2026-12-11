import os, sys, tempfile, time, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication, QMessageBox
app = QApplication(sys.argv)
from zcode import securitytools as S
# row 254/257: the app's dialogs replaced the Qt statics, so route the new calls through
# the stubs this file installs. The lambda reads the static at call time, so a later re-stub
# still applies; without this a check that says "it asks first" passes without anything asked.
try:
    from zcode import confirm as _zc_confirm
    _zc_confirm.ask = lambda *a, **k: QMessageBox.question(*a) == QMessageBox.Yes
    _zc_confirm.notice = lambda *a, **k: (QMessageBox.warning(*a) if hasattr(QMessageBox, "warning")
                                          else QMessageBox.information(*a))
except Exception:
    pass

fails = []
def check(n, c):
    print(("ok   " if c else "FAIL ") + n)
    if not c: fails.append(n)
TR = json.dumps({"Results": [
 {"Target": "requirements.txt", "Vulnerabilities": [
   {"VulnerabilityID": "CVE-1", "PkgName": "flask", "InstalledVersion": "1.0", "FixedVersion": "2.0", "Severity": "HIGH", "Title": "bad"},
   {"VulnerabilityID": "CVE-2", "PkgName": "x", "InstalledVersion": "1", "Severity": "CRITICAL", "Title": "worse"}]},
 {"Target": "Dockerfile", "Misconfigurations": [{"ID": "DS002", "Title": "root user", "Severity": "MEDIUM", "Resolution": "add USER", "CauseMetadata": {"StartLine": 3}}]},
 {"Target": ".env", "Secrets": [{"RuleID": "aws-key", "Title": "AWS key", "Severity": "CRITICAL", "StartLine": 2}]}]})
rows = S.parse_trivy(TR)
check("trivy parse count+sort", len(rows) == 4 and rows[0][0] == "CRITICAL" and rows[-1][0] == "MEDIUM")
check("trivy misconfig line", [r for r in rows if r[2] == "DS002"][0][7] == 3)
check("trivy counts", S.severity_counts(rows)["CRITICAL"] == 2)
check("trivy bad json", S.parse_trivy("nope") == [])
check("trivy cmd", S.trivy_cmd("image", "nginx:1", ["HIGH","CRITICAL"])[-3:] == ["--severity", "HIGH,CRITICAL", "nginx:1"] and "--format" in S.trivy_cmd("fs", "."))
check("target validation", S.valid_target("nginx:1") and not S.valid_target("--x") and not S.valid_target(""))
check("sonar validation", S.valid_key("my.proj-1") and not S.valid_key("a b") and S.valid_url("http://localhost:9000") and not S.valid_url("javascript:alert(1)") and not S.valid_url("http://a b"))
check("sonar cmd", S.sonar_cmd("k", "http://h", False) == ["-Dsonar.host.url=http://h", "-Dsonar.projectKey=k", "-Dsonar.sources=."] and S.sonar_cmd("k", "http://h", True) == ["-Dsonar.host.url=http://h"])
check("sonar dashboard url", S.sonar_dashboard_url("http://h:9000/", "k") == "http://h:9000/dashboard?id=k")
check("vault status parse", S.parse_vault_status('{"initialized":true,"sealed":false,"version":"1.15"}')["sealed"] is False)
check("vault list parse", S.parse_vault_list('["a","b/"]') == ["a", "b/"])
check("vault kv v2 parse", S.parse_vault_kv('{"data":{"data":{"u":"x"},"metadata":{"version":3}}}') == ({"u": "x"}, "3"))
check("vault kv v1 parse", S.parse_vault_kv('{"data":{"u":"x"}}') == ({"u": "x"}, ""))
check("mask hides value", "secret" not in S.mask("secret") and len(S.mask("a")) >= 6)
check("vault path validation", S.valid_path("secret/app") and not S.valid_path("-x") and not S.valid_path("a b;c"))
check("token env only", S.vault_env("http://v", "t") == {"VAULT_ADDR": "http://v", "VAULT_TOKEN": "t"})

tmp = tempfile.mkdtemp(); bindir = os.path.join(tmp, "bin"); os.makedirs(bindir)
log = os.path.join(tmp, "calls.log"); envlog = os.path.join(tmp, "env.log"); stdinlog = os.path.join(tmp, "stdin.log")
def stub(name, body):
    p = os.path.join(bindir, name); open(p, "w").write("#!/bin/sh\necho \"$@\" >> %s\n%s\n" % (log, body)); os.chmod(p, 0o755)
open(os.path.join(tmp, "tr.json"), "w").write(TR)
stub("trivy", "cat %s" % os.path.join(tmp, "tr.json"))
stub("vault", 'echo "$VAULT_ADDR|$VAULT_TOKEN" >> %s\ncase "$*" in\n status*) echo \'{"initialized":true,"sealed":false,"version":"1.15.0"}\';;\n "kv list"*) echo \'["app","db/"]\';;\n "kv get"*) echo \'{"data":{"data":{"password":"hunter2"},"metadata":{"version":2}}}\';;\n *) cat >> %s;;\nesac' % (envlog, stdinlog))
stub("sonar-scanner", 'echo "token=$SONAR_TOKEN" >> %s; echo "INFO scan done"' % envlog)
os.environ["PATH"] = bindir + ":" + os.environ["PATH"]
os.environ.pop("SONAR_TOKEN", None); os.environ.pop("VAULT_TOKEN", None)
def wait(cond, ms=8000):
    t = time.time()
    while time.time() - t < ms/1000 and not cond(): app.processEvents(); time.sleep(0.01)
    return cond()
opened = []; urls = []
pan = S.SecurityTools(lambda: tmp, lambda p, line=0: opened.append((p, line)), urls.append); pan.show()
check("tool state shows +", pan.status.text().count("+") == 3)
pan.t_target.setText(tmp); pan.trivy_scan()
check("trivy rows async", wait(lambda: pan.t_tree.topLevelItemCount() == 4))
check("summary counts", "CRITICAL: 2" in pan.t_summary.text())
check("severity colored", pan.t_tree.topLevelItem(0).foreground(0).color().name().lower() == "#e5484d")
pan.t_filter.setCurrentIndex(pan.t_filter.findText("MEDIUM")); app.processEvents()
check("filter works", pan.t_tree.topLevelItemCount() == 1)
open(os.path.join(tmp, "Dockerfile"), "w").write("FROM x\n")
pan.t_tree.itemDoubleClicked.emit(pan.t_tree.topLevelItem(0), 0)
check("double click opens file at line", opened and opened[-1] == (os.path.join(tmp, "Dockerfile"), 3))
# vault
pan.v_addr.setText("http://vault:8200"); pan._vault_token = "tok123"
wait(lambda: not pan.runner.busy())
pan.vault_status(); check("vault status", wait(lambda: "sealed=False" in pan.v_info.text()))
pan.vault_list(); check("vault list", wait(lambda: pan.v_list.topLevelItemCount() == 2))
pan.v_path.setText("secret/app"); wait(lambda: not pan.runner.busy())
pan.vault_get(); check("vault get masked", wait(lambda: pan.v_data.topLevelItemCount() == 1 and pan.v_data.topLevelItem(0).text(1) != "hunter2"))
check("env passed to process", "http://vault:8200|tok123" in open(envlog).read())
check("token never on command line", "tok123" not in open(log).read())
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
pan.vault_reveal(); check("reveal after confirm", pan.v_data.topLevelItem(0).text(1) == "hunter2")
# sonar
pan.s_dir.setText(tmp); pan.s_key.setText("proj"); pan.s_url.setText("http://sonar:9000")
S.QInputDialog.getText = staticmethod(lambda *a, **k: ("sq_token_9", True))
wait(lambda: not pan.runner.busy()); pan.sonar_run()
check("sonar runs with token in env", wait(lambda: "token=sq_token_9" in open(envlog).read()))
check("sonar token not in args", "sq_token_9" not in open(log).read())
check("sonar args", "-Dsonar.projectKey=proj" in open(log).read())
wait(lambda: not pan.runner.busy()); pan.sonar_dash(); check("dashboard url", urls and urls[-1] == "http://sonar:9000/dashboard?id=proj")
# props guard
pan.sonar_props(); check("props template", "sonar.projectKey=proj" in pan.s_props.toPlainText())
pan.sonar_save(); pan.s_props.clear(); pan.sonar_props(); check("props not overwritten", "already exists" in pan.status.text())
S.QInputDialog.getText = staticmethod(lambda *a, **k: ("apikey=s3cr3tvalue", True))
wait(lambda: not pan.runner.busy()); pan.v_path.setText("secret/app"); pan.vault_put()
check("vault put value via stdin only", wait(lambda: os.path.exists(stdinlog) and "s3cr3tvalue" in open(stdinlog).read()) and "s3cr3tvalue" not in open(log).read())
print("FAILS:", fails or "none"); sys.stdout.flush(); os._exit(1 if fails else 0)
