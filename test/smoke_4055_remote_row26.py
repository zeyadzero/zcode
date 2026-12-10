"""Row 26, the four things it claims, each driven: the Sudo switch, the shell in a
terminal, the four kinds, and stock OpenSSH on the command line.

No server is involved: what is checked is the argv the app would run, which is
where the sudo / -u 0 / kubectl shapes actually live.
"""
import os, sys, tempfile
home = tempfile.mkdtemp(prefix="zc_4055_"); os.environ["HOME"] = home
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv[:1])
from zcode import i18n, remotefs, remotepanel
i18n._CURRENT = "ar"

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

T = remotefs.RemoteTarget
ssh = T(kind="ssh", host="example.org", user="root", port="2222", key="~/.ssh/id_ed25519")
ck(ssh.argv("ls /")[:1] == ["ssh"], "ssh goes through the stock OpenSSH client", str(ssh.argv("ls /")[:3]))
ck("BatchMode=yes" in ssh.argv("ls /"), "no password means no prompt can hang it")
ck(["-p", "2222"] == ssh.argv("ls /")[ssh.argv("ls /").index("-p"):ssh.argv("ls /").index("-p") + 2],
   "the port reaches ssh")
ssh.elevated = True
a = ssh.argv("id -u")
ck(a[-2:] == ["root@example.org", "sudo -n sh -c 'id -u'"], "the Sudo switch wraps the command in sudo -n", str(a[-2:]))
ck("sudo" not in ssh.shell_command(), "an interactive shell is not wrapped, so sudo can ask its password", ssh.shell_command())
ck(ssh.shell_command().startswith("ssh "), "the shell in a terminal is an ssh session", ssh.shell_command())

d = T(kind="docker", container="web"); d.elevated = True
ck(d.argv("ls")[:5] == ["docker", "exec", "-i", "-u", "0"], "docker as root uses -u 0", str(d.argv("ls")[:6]))
p = T(kind="podman", container="db")
ck(p.argv("ls")[:3] == ["podman", "exec", "-i"] and "-u" not in p.argv("ls"), "podman without root has no -u")
k = T(kind="k8s", pod="api-0", namespace="prod", k8s_container="app")
ka = k.argv("ls")
ck(ka[:2] == ["kubectl", "exec"] and "-n" in ka and "prod" in ka and "-c" in ka and "app" in ka,
   "a pod carries its namespace and container", str(ka))
ck(k.shell_argv()[-1] == "sh" and "-it" in k.shell_argv(), "the pod shell is interactive")

# the panel: four kinds, the stack follows, and the root button says Sudo only on ssh
pn = remotepanel.SSHPanel() if hasattr(remotepanel, "SSHPanel") else None
if pn is None:
    import inspect
    cls = [o for n, o in vars(remotepanel).items() if isinstance(o, type) and issubclass(o, remotepanel.WorkspacePanel) and o is not remotepanel.WorkspacePanel]
    pn = cls[-1]()
kinds = [pn.kind.itemData(i) for i in range(pn.kind.count())]
print("KINDS", kinds)
ck(kinds == ["ssh", "docker", "podman", "k8s"], "the panel offers all four kinds", str(kinds))
pages = []
for i in range(pn.kind.count()):
    pn.kind.setCurrentIndex(i); app.processEvents()
    pages.append(pn.stack.currentIndex())
print("PAGES", pages)
ck(pages[1] == pages[2] and pages[0] != pages[1] and pages[3] not in (pages[0], pages[1]),
   "each kind shows its own fields", str(pages))
pn.kind.setCurrentIndex(0); app.processEvents()
ck("Sudo" in pn.root_btn.text() or "سودو" in pn.root_btn.text(), "on ssh the switch is Sudo", pn.root_btn.text())
pn.kind.setCurrentIndex(1); app.processEvents()
ck("Root" in pn.root_btn.text() or "الجذر" in pn.root_btn.text(), "on a container the switch is Root", pn.root_btn.text())

print("%d checks, %d failed" % (16, bad))
sys.exit(1 if bad else 0)
