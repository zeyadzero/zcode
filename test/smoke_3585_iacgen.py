import os, sys, tempfile, subprocess, shutil
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.iacgen import *
fails = []
def chk(c, n):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
try:
    import yaml
except Exception:
    yaml = None
t = TerraformGen()
o = t.out.toPlainText()
chk('aws_vpc" "main"' in o and 'aws_s3_bucket' not in o and 'cidr_blocks = ["0.0.0.0/0"]' in o and "port 80" not in o and "from_port   = 80" in o, "default tf: vpc, http, no s3")
chk("open to the world" in t.warn.text(), "0.0.0.0/0 warning shown")
t.cidr.setText("203.0.113.5/32"); chk(t.warn.text() == "", "no warning for /32")
t.cidr.setText("bogus"); chk("CIDR" in t.warn.text(), "bad cidr warned")
t.cidr.setText("203.0.113.5/32"); t.s3.setChecked(True); t.vpc.setChecked(False); t.http.setChecked(False); t.key.setText("mykey"); t.project.setText("My App!")
o = t.out.toPlainText()
chk("aws_s3_bucket" in o and "data \"aws_vpc\" \"default\"" in o and "from_port   = 80" not in o and 'key_name      = "mykey"' in o and 'my-app' not in o and "My-App-" in o, "options: s3, default vpc, no http, key pair, name sanitized")
chk(o.count("{") == o.count("}"), "braces balanced")
if shutil.which("terraform"):
    d = tempfile.mkdtemp(); open(d + "/main.tf", "w").write(o)
    r = subprocess.run(["terraform", "fmt", "-check", "-diff", d], capture_output=True, text=True)
    print("terraform fmt rc", r.returncode)
else:
    print("NOTE terraform binary not installed: syntax checked structurally only")
a = AnsibleGen()
o = a.out.toPlainText()
chk(o.startswith("---") and "become: true" in o and "upgrade: dist" in o and "nginx" not in o, "default playbook")
for k in ("tools", "nginx", "docker", "ufw", "user"): a.cb[k].setChecked(True)
o = a.out.toPlainText()
# the playbook creates whatever user the panel field holds (default "deploy"), so read
# that field instead of hardcoding a name that can drift away from the generator
chk(all(x in o for x in ("htop", "nginx", "docker.io", "ufw --force enable",
                         "name: %s" % a.user.text())), "all options present")
if yaml:
    d = yaml.safe_load(o); chk(isinstance(d, list) and len(d[0]["tasks"]) >= 8, "valid YAML with tasks")
else:
    print("NOTE pyyaml missing: YAML not parsed")
chk(a.cmd.text() == "ansible-playbook -i inventory.ini playbook.yml", "run command line")
p = tempfile.mkdtemp() + "/playbook.yml"; a.save(p); chk(open(p).read() == o, "save writes file")
a.copy_btn.click(); chk(QApplication.clipboard().text() == o, "copy")
print("FAILS:", fails or "none"); sys.exit(1 if fails else 0)
