#!/usr/bin/env python3
"""Row 98: a tool the installer just put in ~/.local/bin is seen without restarting Z Code.

The row was found by driving: the Tool Installer finished (Tools tab said Helm 3.22.2
installed) and the Charts tab still said "Helm is not installed". The cause was a GUI that
keeps the PATH it started with plus a page that resolved `shutil.which("helm")` once.

This builds the page while helm does not exist, then drops helm into ~/.local/bin (what the
installer does), then opens the tab again, and reads the answer from the widgets and from the
command the page would actually run.

    xvfb-run -a python3 test/audit_98_tool_after_install.py
    ZC_MUTATE_98=1 xvfb-run -a python3 test/audit_98_tool_after_install.py    # must go red

The mutation puts back PATH-only resolution, which is the code before the fix.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HOME = tempfile.mkdtemp(prefix="zc_98_")
os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(ROOT, "src"))

from PyQt5.QtWidgets import QApplication                     # noqa: E402

app = QApplication([])

from zcode import helmpanel                                   # noqa: E402

MUT = os.environ.get("ZC_MUTATE_98", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


if MUT:
    # before the fix: only PATH was asked, and only once
    helmpanel._which_or_local = lambda name, which=None: (which or (lambda n: None))(name)

LOCAL_BIN = os.path.join(HOME, ".local", "bin")
HELM = os.path.join(LOCAL_BIN, "helm")


def install_helm():
    os.makedirs(LOCAL_BIN, exist_ok=True)
    with open(HELM, "w") as fh:
        fh.write("#!/bin/sh\necho v3.22.2\n")
    os.chmod(HELM, 0o755)


def drop_helm():
    if os.path.exists(HELM):
        os.unlink(HELM)


# 1. the page is built while the tool does not exist: it says so
drop_helm()
page = helmpanel.HelmPage(project_root=lambda: "/tmp", which=lambda name: None)
app.processEvents()
status_before = page.status.text()
ck(("not installed" in status_before) or ("غير مثبّت" in status_before),
   "1 before the install the page says the tool is missing", status_before[:60])
ck(page.bin is None, "1b and it has no binary", "bin=%r" % (page.bin,))
ck(not any(b.isEnabled() for b in page._cluster_btns),
   "1c the cluster buttons are disabled", "enabled=%d" % sum(1 for b in page._cluster_btns if b.isEnabled()))

# 2. the installer writes into ~/.local/bin, which is not on this PATH
install_helm()
ck(helmpanel._which_or_local("helm", lambda name: None) == HELM,
   "2 the resolver finds the installer's own folder", "got=%r" % (helmpanel._which_or_local("helm", lambda name: None),))

# 3. opening the tab again picks it up, with no restart and no rebuild
page.showEvent(None)
app.processEvents()
status_after = page.status.text()
ck(page.bin == HELM, "3 the page re-resolves helm when the tab is opened", "bin=%r" % (page.bin,))
ck(HELM in status_after or "found" in status_after or "موجود" in status_after,
   "3b the status line now reports it", status_after[:60])
ck(any(b.isEnabled() for b in page._cluster_btns), "3c the cluster buttons are enabled again")

# 4. and the command it would run uses the resolved path, not the bare name
seen = {}


def fake_run(job, path, args, quiet=False):
    seen["path"] = path
    seen["args"] = list(args)
    return True


page.runner.run = fake_run
ok = page.run_cli("version", "helm", ["version", "--short"])
ck(ok is True and seen.get("path") == HELM,
   "4 run_cli runs the resolved path", "ran=%r" % (seen.get("path"),))

# 5. and when the tool is not there at all, it refuses instead of running a bare name
drop_helm()
seen.clear()
ok = page.run_cli("version", "helm", ["version", "--short"])
ck(ok is False and not seen, "5 with no binary it refuses to run", "ran=%r" % (seen.get("path"),))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
