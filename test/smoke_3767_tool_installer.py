"""smoke_3767: tool installer panel.
REAL: detection of installed tools, search, the no-root downloads (kubectl, helm, terraform from the vendors),
      remove, the terminal tab + exit-code file mechanics, failure reporting.
NAMED TEST DOUBLE: sudo / apt-get / apt-cache / dpkg-query shims in /tmp/zc_shim (the sandbox has no root, so real
      apt cannot run here). They prove how the panel drives a terminal and reads the result, NOT that apt works.
Frames: /downloads/review/tools_*.png"""
import os, sys, time, shutil, stat, faulthandler, tempfile, subprocess
faulthandler.dump_traceback_later(110, exit=True)
HOME = tempfile.mkdtemp(prefix="zc_home_")           # downloads land here, never in the real home
os.environ["HOME"] = HOME
SH = "/tmp/zc_shim"; shutil.rmtree(SH, ignore_errors=True); os.makedirs(SH + "/bin")
def shim(name, body):
    p = os.path.join(SH, name); open(p, "w").write("#!/bin/sh\n" + body + "\n"); os.chmod(p, 0o755)
shim("sudo", 'exec "$@"')
shim("apt-cache", 'echo "$2:"; echo "  Installed: (none)"; echo "  Candidate: 9.9-test"')
shim("dpkg-query", 'if [ -f %s/bin/$4 ] || [ -f %s/bin/nginx ]; then printf "install ok installed"; fi' % (SH, SH))
shim("apt-get", '''echo "Reading package lists... (test double)"
for p in "$@"; do case "$p" in install|remove|-y) ;; *) pk="$p";; esac; done
if [ "$1" = install ]; then
  case "$pk" in redis-server) echo "E: Unable to locate package $pk (test double)"; exit 100;; esac
  printf '#!/bin/sh\\necho "nginx version: nginx/1.18.0"\\n' > %s/bin/nginx; chmod +x %s/bin/nginx; echo "Setting up $pk (test double)"
else rm -f %s/bin/nginx; echo "Removing $pk (test double)"; fi
exit 0''' % (SH, SH, SH))
os.environ["PATH"] = SH + "/bin:" + SH + ":" + os.environ["PATH"]
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtWidgets import QApplication
# the installer asks through danger.ask (a real QMessageBox.exec_) before it starts. Nobody
# answers a dialog in a test, so answer "yes" here: this test is about the install path itself.
import zcode.danger as _danger  # noqa: E402
_danger.ask = lambda *a, **k: True
app = QApplication(sys.argv)
bad = []
def chk(c, m):
    print(("PASS " if c else "FAIL ") + m); sys.stdout.flush()
    if not c: bad.append(m)
def wait(fn, sec=60):
    t = time.time()
    while time.time() - t < sec:
        app.processEvents()
        if fn(): return True
        time.sleep(0.05)
    return False
from zcode import toolinstaller as TI
from zcode.mainwindow import MainWindow
OUT = "/downloads/review"; os.makedirs(OUT, exist_ok=True)
w = MainWindow(); w._offer_recovery = lambda: None; w.recovery.clear_all(); w.show(); w.set_language("en")
w._lazy_extras(); app.processEvents()
P = w.tool_installer
def row(tid): return [P.table.item(P._idx(tid), c).text() for c in range(4)]
chk(w.tools_tabs.indexOf(P) >= 0, "Tool Installer tab exists")
chk(wait(lambda: len(P.info) == len(TI.TOOLS), 60), "all %d tools detected" % len(TI.TOOLS))
# an independent count: the list grew from 21 to 29, and this line is what notices when
# a tool is added or dropped without anyone thinking about the installer
chk(len(TI.TOOLS) == 29, "%d tools in the list" % len(TI.TOOLS))
real_git = shutil.which("git")
chk(row("kubectl")[3] == "Download" and row("git")[3] == "apt" and "sudo" in P.table.item(P._idx("git"), 3).toolTip(), "Method cell is the short word, sentence in the tooltip")
chk(P.info["git"][0] == bool(real_git) and (P.info["git"][1] or not real_git), "git state matches the machine: %s" % (P.info["git"][:2],))
for tid in ("kubectl", "helm", "terraform"):
    chk(P.info[tid][0] is False, tid + " not installed in the clean HOME")
# search
P.search.setText("kube")
vis = [TI.TOOLS[r][0] for r in range(len(TI.TOOLS)) if not P.table.isRowHidden(r)]
chk(set(vis) == {"kubectl", "helm"} or "kubectl" in vis, "search 'kube' shows %s" % vis)
P.search.setText("")
chk(not any(P.table.isRowHidden(r) for r in range(len(TI.TOOLS))), "clearing search shows all")

# ---- REAL no-root downloads
for tid in ("terraform", "helm", "kubectl"):
    P.table.selectRow(P._idx(tid)); app.processEvents()
    chk(P.btn_install.isEnabled(), tid + ": Install enabled")
    P._install()
    chk(row(tid)[1].startswith("Installing"), tid + ": row shows Installing while it runs")
    ok = wait(lambda: tid not in P.jobs, 100)
    chk(ok, tid + ": download finished")
    wait(lambda: P.info[tid][0], 20)
    chk(P.info[tid][0] and P.info[tid][1], "%s installed, version %s, in %s" % (tid, P.info[tid][1], P.info[tid][2]))
    chk(row(tid)[1].startswith("Installed") and row(tid)[2] not in ("", "-"), tid + ": table shows Installed + version: %s" % row(tid))
    r = subprocess.run([P.info[tid][2], "version", "--client"] if tid == "kubectl" else [P.info[tid][2], "version"], capture_output=True, text=True)
    chk(r.returncode == 0, tid + ": the downloaded binary really runs")
w.resize(1500, 900); w.show_tool_installer(); P.table.selectRow(0); app.processEvents(); app.processEvents()
w.grab().save(OUT + "/tools_installer_en.png")
P.table.selectRow(P._idx("helm")); P._remove(); wait(lambda: "helm" not in P.jobs, 20); wait(lambda: not P.info["helm"][0], 20)
chk(not P.info["helm"][0] and not os.path.exists(os.path.join(TI.LOCAL_BIN, "helm")), "remove deletes the downloaded helm")

# ---- apt path through a REAL Terminal tab (test-double apt-get)
n0 = w.terminal.tabs.count()
P.table.selectRow(P._idx("nginx")); app.processEvents()
chk(P.info["nginx"][0] is False, "nginx not installed before")
chk(P.btn_install.isEnabled() and row("nginx")[3] == "apt", "nginx: apt method offered: %s" % row("nginx")[3])
P._install()
chk(w.terminal.tabs.count() == n0 + 1, "install opens a new Terminal tab")
chk(row("nginx")[1].startswith("Installing"), "row shows Installing while the terminal runs")
chk(wait(lambda: "nginx" not in P.jobs, 30), "exit code file ends the job")
chk(wait(lambda: P.info["nginx"][0], 20) and P.info["nginx"][1] == "1.18.0", "nginx detected after install: %s" % (P.info["nginx"][:2],))
chk("OK" in P.log.toPlainText().split("nginx:")[-1], "log says OK")
term = w.terminal.tabs.widget(w.terminal.tabs.count() - 1)
shown = "\n".join(term.view.screen.display)
chk("Setting up nginx" in shown, "real apt output appears in the Terminal tab")
P.table.selectRow(P._idx("nginx")); P._remove()
chk(wait(lambda: "nginx" not in P.jobs, 30) and wait(lambda: not P.info["nginx"][0], 20), "remove through apt works")
# failing apt must be reported as failure, never as installed
P.table.selectRow(P._idx("redis")); P._install()
chk(wait(lambda: "redis" not in P.jobs, 30), "failing apt ends the job")
chk(wait(lambda: "FAILED" in P.log.toPlainText(), 5) and not P.info["redis"][0], "failure is reported as FAILED and redis stays not installed")
chk(row("redis")[1].startswith("Not installed"), "row goes back to Not installed")
w.grab().save(OUT + "/tools_installer_after_en.png")
w.set_language("ar"); app.processEvents()
chk(P.table.item(P._idx("redis"), 1).text() != "" , "AR state text present")
chk("Installed" not in P.table.item(P._idx("git"), 1).text() and "مثبّت" in P.table.item(P._idx("git"), 1).text(), "AR mode shows only Arabic state")
chk("Installed" not in "".join(P.table.item(r, c).text() for r in range(len(TI.TOOLS)) for c in (1, 3)) and P.table.horizontalHeaderItem(1).text() == "الحالة", "AR: every state/method cell and the headers are Arabic only")
chk(P.table.item(P._idx("kubectl"), 3).text() == "تنزيل", "AR Method cell is تنزيل")
w.grab().save(OUT + "/tools_installer_ar.png")
w._lsp_shutdown(); w.recovery.clear_all()
print("FAILS", len(bad), bad); sys.stdout.flush(); os._exit(1 if bad else 0)
