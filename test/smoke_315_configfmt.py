"""3.13.0 config formats: detection + structural validation."""
import sys
sys.path.insert(0, "src")
from zcode import configfmt
from zcode.livelint import lint_text

fails = []
def check(name, cond):
    print(("ok  " if cond else "FAIL") + " - " + name)
    if not cond:
        fails.append(name)

# detection
check("detect compose", configfmt.detect("/p/docker-compose.yml", "services:") == "compose")
check("detect compose v2 name", configfmt.detect("/p/compose.yaml", "services:") == "compose")
check("detect k8s", configfmt.detect("/p/deploy.yaml", "apiVersion: apps/v1\nkind: Deployment") == "k8s")
check("detect ansible", configfmt.detect("/p/play.yml", "- hosts: all\n  tasks: []") == "ansible")
check("detect terraform", configfmt.detect("/p/main.tf", "resource \"a\" \"b\" {") == "terraform")
check("detect env", configfmt.detect("/p/.env", "A=1") == "env")
check("detect crontab", configfmt.detect("/p/crontab", "* * * * * x") == "crontab")
check("plain yaml not config", configfmt.detect("/p/data.yaml", "a: 1") is None)

# compose
bad = configfmt.validate("compose", "services:\n  web:\n    ports:\n      - 8080\ncustom: 1\n")
check("compose service needs image/build", any("image" in m for _, _, _, m in bad))
ok = configfmt.validate("compose", "services:\n  web:\n    image: nginx\n    ports:\n      - \"8080:80\"\n")
check("compose clean file passes", ok == [])
ver = configfmt.validate("compose", "version: \"3\"\nservices:\n  a:\n    image: x\n")
check("compose version flagged obsolete", any("obsolete" in m for _, _, _, m in ver))

# k8s
bad = configfmt.validate("k8s", "kind: Deployment\nmetadata: {}\n")
check("k8s missing apiVersion", any("apiVersion" in m for _, _, _, m in bad))
check("k8s missing metadata.name", any("metadata.name" in m for _, _, _, m in bad))
bad = configfmt.validate("k8s", "apiVersion: v1\nkind: Deplyment\nmetadata:\n  name: x\n")
check("k8s unknown kind typo", any("unknown kind" in m for _, _, _, m in bad))
ok = configfmt.validate("k8s", "apiVersion: v1\nkind: Pod\nmetadata:\n  name: x\n")
check("k8s clean pod passes", ok == [])

# terraform
bad = configfmt.validate("terraform", 'resource "aws_instance" "web" {\n  ami = "x"\n')
check("terraform unclosed block", any("unclosed" in m for _, _, _, m in bad))
bad = configfmt.validate("terraform", 'resource "aws_instance" {\n}\n')
check("terraform resource needs two labels", any("two quoted labels" in m for _, _, _, m in bad))
ok = configfmt.validate("terraform", 'resource "aws_instance" "web" {\n  ami = "x"\n}\n')
check("terraform clean passes", ok == [])

# env
bad = configfmt.validate("env", "A=1\nBAD LINE\nA=2\n")
kinds = [m for _, _, _, m in bad]
check("env bad line", any("KEY=VALUE" in m for m in kinds))
check("env duplicate", any("duplicate" in m for m in kinds))
ok = configfmt.validate("env", "# c\nA=1\nexport B=2\n")
check("env clean passes", ok == [])

# crontab
bad = configfmt.validate("crontab", "99 * * * * /x.sh\n")
check("crontab bad field", len(bad) == 1)
bad = configfmt.validate("crontab", "0 3 * * *\n")
check("crontab missing command", any("no command" in m for _, _, _, m in bad))
ok = configfmt.validate("crontab", "SHELL=/bin/bash\n0 3 * * * /home/z/backup.sh\n@reboot /x.sh\n")
check("crontab clean passes", ok == [])

# wired into lint_text by filename
rows = lint_text("yaml", "services:\n  w:\n    build: .\n    ports: [abc]\n", "/p/docker-compose.yml")
check("lint_text routes compose", any("port" in m for _, _, _, m in rows))
rows = lint_text("yaml", "a: 1\n", "/p/plain.yaml")
check("lint_text leaves plain yaml alone", rows == [])

print("PASS" if not fails else "FAIL - %d" % len(fails))
sys.exit(1 if fails else 0)
