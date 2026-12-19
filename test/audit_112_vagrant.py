"""Row 112: the Vagrant tab's CLI, measured on the rig (19 Dec).

The row is blocked on a provider, not on vagrant: the AppImage runs (2.4.1) and the commands
the panel drives answer. This measures exactly which parts work and which one cannot:

  version   vagrant answers with its version
  validate  a broken Vagrantfile comes back with the file and the line
  provider  a valid one comes back with "No usable default provider"
  status    the environment cannot start for the same reason
  boxes     box list runs (empty on a fresh rig)
  gap       none of the provider CLIs is on this machine

    PATH=$HOME/bin:$PATH python3 test/audit_112_vagrant.py
"""
import os
import shutil
import subprocess
import sys
import tempfile

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


V = shutil.which("vagrant")
if not V:
    print("SKIP: no vagrant on PATH (see machinery notes: ~/vagrant/squashfs-root/AppRun)")
    sys.exit(0)


def run(args, cwd):
    p = subprocess.run([V] + args, cwd=cwd, capture_output=True, text=True, timeout=120)
    return p.returncode, (p.stdout + p.stderr)


rc, out = run(["--version"], "/tmp")
ck("Vagrant 2.4" in out, "vagrant answers with its version", out.strip().splitlines()[0][:40])

work = tempfile.mkdtemp(prefix="zc112_")
with open(os.path.join(work, "Vagrantfile"), "w") as fh:
    fh.write('Vagrant.configure("2") do |config|\n  config.vm.box = "x"\n'
             '  config.vm.provider :virtualbox do |vb|\nend\n')
rc, out = run(["validate"], work)
ck("syntax error" in out.lower(), "a broken Vagrantfile comes back as a syntax error")
ck("Vagrantfile:4" in out, "and the message names the file and the line", out.strip().splitlines()[-1][:70])

with open(os.path.join(work, "Vagrantfile"), "w") as fh:
    fh.write('Vagrant.configure("2") do |config|\n  config.vm.box = "bento/ubuntu-22.04"\nend\n')
rc, out = run(["validate"], work)
ck("No usable default provider" in out, "a valid one validates and stops at the provider",
   out.strip().splitlines()[-1][:60])

rc, out = run(["status"], work)
ck("provider" in out.lower(), "status refuses for the same reason", out.strip().splitlines()[-1][:60])

rc, out = run(["box", "list"], work)
ck("There are no installed boxes" in out or rc == 0, "box list runs", out.strip().splitlines()[-1][:50])

missing = [b for b in ("VBoxManage", "virsh", "vmrun", "docker", "podman", "qemu-system-x86_64")
           if not shutil.which(b)]
ck(len(missing) == 6, "none of the provider CLIs is on this machine", ", ".join(missing))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
