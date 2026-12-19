"""Rows 33 and 87: the Vagrant panel against a real VM (19 Dec).

Both rows were closed once on a stand-in vagrant and then reopened: no real machine had ever
been behind them. There is one now (machinery/vagrant-qemu-local.md): an Alpine box under
qemu/TCG in ~/vg-qemu-demo. This drives the panel's own helpers against it:

  status    machine_cmd builds `status --machine-readable` and machine_rows reads the real
            answer back as (name, state, provider)
  ssh       the panel's SSH button asks the terminal for exactly `vagrant ssh <machine>`, and
            that command really reaches the guest
  console   the qemu provider has no display window; the panel says why instead of "no support"

    PATH=$HOME/bin:$HOME/qemu/usr/bin:$PATH \
    LD_LIBRARY_PATH=$HOME/qemu/usr/lib/x86_64-linux-gnu python3 test/audit_033_087_vagrant_panel.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from PyQt5.QtWidgets import QApplication                       # noqa: E402

app = QApplication([])
from zcode import vagrantpanel as VP                           # noqa: E402

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


PROJ = os.path.expanduser("~/vg-qemu-demo")
V = VP.vagrant_path()
if not V or not os.path.isdir(PROJ):
    print("SKIP: no vagrant on PATH or no %s (see machinery/vagrant-qemu-local.md)" % PROJ)
    sys.exit(0)

ck(VP.machine_cmd("status") == ["status", "--machine-readable"],
   "the panel asks for machine-readable status", str(VP.machine_cmd("status")))
ck(VP.machine_cmd("up", "web") == ["up", "web"], "and names the machine for an action",
   str(VP.machine_cmd("up", "web")))

p = subprocess.run([V, "status", "--machine-readable"], cwd=PROJ,
                   capture_output=True, text=True, timeout=180)
rows = VP.machine_rows(p.stdout)
ck(bool(rows), "the panel's parser reads the real answer", str(rows))
first = rows[0] if rows else ("", "", "")
ck(first[1] == "running", "and the machine is running", str(first))
ck(first[2] == "qemu", "under the qemu provider", str(first))

# the SSH button: what it asks the terminal for, then the same command for real
asked = []
panel = VP.VagrantPanel(get_cwd=lambda: PROJ, run_in_terminal=lambda cmd, cwd: asked.append((cmd, cwd)))
panel.ssh()
ck(asked and asked[0][0].startswith("vagrant ssh"),
   "the SSH button asks the terminal for `vagrant ssh`", str(asked[:1]))
ck(asked and asked[0][1] == PROJ, "in the project's own folder", str(asked[:1]))

p = subprocess.run([V, "ssh", "-c", "hostname; cat /etc/alpine-release"], cwd=PROJ,
                   capture_output=True, text=True, timeout=180)
ck(p.returncode == 0 and p.stdout.strip(), "and that command really reaches the guest",
   p.stdout.strip().replace("\n", " ")[:40])

argv, detached, note = VP.machine_console(PROJ, first[0], first[2], first[1])
ck(argv is None and "headless" in note, "the console button explains the qemu display",
   note[:70])

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
