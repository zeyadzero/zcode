"""Row 112: Vagrant driven against a real VM, with no root and no KVM (19 Dec).

The row was blocked on "no provider". The provider is qemu, run from a user-space extraction
(see machinery/vagrant-qemu-local.md): vagrant-qemu + qemu-system-x86_64 from Debian debs,
TCG instead of KVM, an Alpine box. This measures what the tab drives:

  version   vagrant answers with its version
  validate  a broken Vagrantfile comes back with the file and the line
  provider  a valid one validates now that a provider exists
  boxes     the alpine box is installed
  machine   the machine in ~/vg-qemu-demo is running under qemu, and ssh reaches the guest

    PATH=$HOME/bin:$HOME/qemu/usr/bin:$PATH \
    LD_LIBRARY_PATH=$HOME/qemu/usr/lib/x86_64-linux-gnu python3 test/audit_112_vagrant.py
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
    print("SKIP: no vagrant on PATH (~/vagrant/squashfs-root/AppRun; wrapper at ~/bin/vagrant)")
    sys.exit(0)


def run(args, cwd):
    p = subprocess.run([V] + args, cwd=cwd, capture_output=True, text=True, timeout=180)
    return p.returncode, (p.stdout + p.stderr)


rc, out = run(["--version"], "/tmp")
ck("Vagrant 2.4" in out, "vagrant answers with its version", out.strip().splitlines()[0][:40])

work = tempfile.mkdtemp(prefix="zc112_")
with open(os.path.join(work, "Vagrantfile"), "w") as fh:
    fh.write('Vagrant.configure("2") do |config|\n  config.vm.box = "x"\n'
             '  config.vm.provider :virtualbox do |vb|\nend\n')
rc, out = run(["validate"], work)
ck("syntax error" in out.lower(), "a broken Vagrantfile comes back as a syntax error")
ck("Vagrantfile:4" in out, "and the message names the file and the line",
   out.strip().splitlines()[-1][:70])

with open(os.path.join(work, "Vagrantfile"), "w") as fh:
    fh.write('Vagrant.configure("2") do |config|\n  config.vm.box = "generic/alpine38"\n'
             '  config.vm.provider :qemu do |q|\n    q.machine = "q35,accel=tcg"\n  end\nend\n')
rc, out = run(["validate"], work)
ck("validated successfully" in out, "a valid Vagrantfile validates", out.strip().splitlines()[-1][:60])

rc, out = run(["box", "list"], work)
ck("generic/alpine38" in out, "the alpine box is installed", out.strip().splitlines()[-1][:50])

ck(bool(shutil.which("qemu-system-x86_64")), "a qemu binary is on PATH, no root needed",
   shutil.which("qemu-system-x86_64") or "-")

# the machine itself
proj = os.path.expanduser("~/vg-qemu-demo")
if os.path.isdir(proj):
    rc, out = run(["status"], proj)
    ck("running (qemu)" in out, "the machine is running under qemu",
       out.strip().splitlines()[-1][:50])
    p = subprocess.run([V, "ssh", "-c", "cat /etc/alpine-release"], cwd=proj,
                       capture_output=True, text=True, timeout=180)
    ck(p.returncode == 0 and p.stdout.strip(),
       "and ssh into it answers with the guest's own release", p.stdout.strip()[:20])
else:
    print("NOTE: %s is gone - recreate it from machinery/vagrant-qemu-local.md" % proj)

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
