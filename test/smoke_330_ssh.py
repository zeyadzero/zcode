#!/usr/bin/env python3
"""3.30.0 SSH workbench: sub-tabs, scp argv, tunnel argv + lifecycle, ssh-config import, test button."""
import os, sys, json, tempfile, time, shutil

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
_TMP = tempfile.mkdtemp()
os.environ["HOME"] = _TMP  # hermetic: state + ~/.ssh under tmp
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
check("4 sub-tabs (Connect, Files, Transfers, Tunnels)", p.tabs.count() == 4)
check("sub-tab titles bilingual",
      all("|" in p.tabs.tabText(i) for i in range(p.tabs.count())))

p.f_host.setText("example.com")
p.f_user.setText("ubuntu")
p.f_port.setValue(2222)
p.f_key.setText("~/.ssh/id_ed25519")

argv = p._scp_argv("/local/f.txt", "ubuntu@example.com:~/")
check("scp argv: batch + port + key + endpoints",
      argv[:2] == ["scp", "-o"] and "BatchMode=yes" in argv and "-P" in argv
      and "2222" in argv and argv[-2] == "/local/f.txt" and argv[-1] == "ubuntu@example.com:~/"
      and os.path.expanduser("~/.ssh/id_ed25519") in argv)

targv = p._tunnel_argv("-L", 8080, "127.0.0.1", 80)
check("tunnel argv: -N -L spec",
      targv[0] == "ssh" and "-N" in targv and "ExitOnForwardFailure=yes" in targv
      and "-L" in targv and targv[-1] == "8080:127.0.0.1:80" and "ubuntu@example.com" in targv)
targv_r = p._tunnel_argv("-R", 9090, "127.0.0.1", 3000)
check("remote forward argv", "-R" in targv_r and targv_r[-1] == "9090:127.0.0.1:3000")

# test-connection button builds a BatchMode echo probe
captured = []
p.run = lambda args, on_done=None, **kw: captured.append(args)
p.test_conn()
check("test_conn probes with BatchMode echo",
      len(captured) == 1 and "BatchMode=yes" in captured[0] and "echo z-ssh-ok" in captured[0])

# ssh config import
os.makedirs(os.path.join(_TMP, ".ssh"), exist_ok=True)
with open(os.path.join(_TMP, ".ssh", "config"), "w") as f:
    f.write("""Host prod
    HostName prod.example.com
    User deploy
    Port 2200
    IdentityFile ~/.ssh/prod_key

Host *
    User ignored
""")
p.import_ssh_config()
check("config import adds one server", len(p._conns) == 1
      and p._conns[0]["host"] == "prod.example.com" and p._conns[0]["user"] == "deploy"
      and p._conns[0]["port"] == "2200" and p._conns[0]["key"] == "~/.ssh/prod_key")
check("wildcard host skipped and label shows key",
      p.saved.count() == 1 and "[key]" in p.saved.item(0).text())
p.import_ssh_config()
check("re-import adds no dupes", len(p._conns) == 1)

# tunnel lifecycle against an unreachable endpoint: add -> row shows -> ssh exits -> row removed
if shutil.which("ssh"):
    p.f_host.setText("127.0.0.1")
    p.f_port.setValue(1)  # connection refused, fast
    p.add_tunnel()
    check("tunnel row added", len(p._forwards) == 1 and p.tn_empty.isHidden())
    t0 = time.time()
    while time.time() - t0 < 12 and p._forwards:
        app.processEvents()
        time.sleep(0.05)
    check("dead tunnel removed from list", not p._forwards and not p.tn_empty.isHidden())
else:
    print("SKIP tunnel lifecycle (no ssh binary)")

print("TOTAL PASS" if not fails else "FAILS: %d" % len(fails))
sys.exit(1 if fails else 0)
