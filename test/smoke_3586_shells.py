import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode.terminal import available_shells
fails = []
def chk(c, n):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
d = tempfile.mkdtemp(); z = d + "/zeroshell"; open(z, "w").write("#!/bin/sh\nexec sh \"$@\"\n"); os.chmod(z, 0o755)
f = d + "/shells"; open(f, "w").write("# c\n/bin/sh\n/bin/bash\n%s\n/usr/sbin/nologin\n/nonexistent/zz\n" % z)
r = available_shells(f, extra=())
names = [n for n, _ in r]
chk("zeroshell" in names, "zeroshell from /etc/shells-format file: %s" % names)
chk("nologin" not in names and "zz" not in names, "nologin and missing shells skipped")
chk(names.index("bash") < names.index("zeroshell"), "bash stays before extras")
chk(len(names) == len(set(names)), "no duplicates")
r2 = available_shells("/no/such/file", extra=()); chk(len(r2) >= 1, "missing /etc/shells still returns shells")
print("FAILS:", fails or "none"); sys.exit(1 if fails else 0)
