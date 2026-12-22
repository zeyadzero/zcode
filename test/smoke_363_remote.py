"""3.63.0: Remote workspaces. ssh / docker / podman / kubectl are replaced by
scripts that run the command locally (the build sandbox has no ssh server,
docker or cluster), so what is tested is OUR argv, quoting, browse, open and save."""
import os, stat, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
bindir = tempfile.mkdtemp(); home = tempfile.mkdtemp(); logf = os.path.join(tempfile.mkdtemp(), "calls.log")
def stub(name, body):
    p = os.path.join(bindir, name); open(p, "w").write("#!/bin/sh\necho \"%s $*\" >> " % name + logf + "\n" + body)
    os.chmod(p, 0o755)
stub("ssh", 'while [ "$1" = "-o" ] || [ "$1" = "-p" ] || [ "$1" = "-i" ]; do shift 2; done\nshift\nexec sh -c "$1"\n')
for n in ("docker", "podman"):
    stub(n, 'if [ "$1" = ps ]; then echo web; echo db; exit 0; fi\nshift; shift; shift; shift; shift\nexec sh -c "$1"\n')
stub("kubectl", 'if [ "$1" = get ]; then echo pod/api-1; echo pod/api-2; exit 0; fi\nwhile [ "$1" != "--" ]; do shift; done\nshift; shift; shift\nexec sh -c "$1"\n')
os.environ["PATH"] = bindir + ":" + os.environ["PATH"]
os.environ["HOME"] = home
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
os.makedirs(os.path.join(home, "app", "sub dir"))
open(os.path.join(home, "app", "main.py"), "w").write("print('remote')\n")
open(os.path.join(home, "app", "sub dir", "it's here.txt"), "w").write("quoted\n")
open(os.path.join(home, "app", "blob.bin"), "wb").write(b"\x00\x01\x02binary")
from zcode.mainwindow import MainWindow
from zcode import remotefs
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
w = MainWindow(); w.resize(1300, 850); w.show(); app.processEvents()
fails = []
def chk(n, c):
    print(("ok   " if c else "FAIL ") + n)
    if not c: fails.append(n)
def wait(cond, sec=15):
    end = time.time() + sec
    while time.time() < end:
        app.processEvents(); time.sleep(0.03)
        if cond(): return True
    return False
rp = w.remote_ws
chk("Workspace tab exists next to SSH", w.remote_ws is not None)
def items(): return [rp.list.item(i).text() for i in range(rp.list.count())]

def run_kind(idx, setup, expect_log):
    open(logf, "w").close()
    rp.kind.setCurrentIndex(idx); setup()
    rp.connect_btn.click()
    ok = wait(lambda: rp.target is not None and rp.cwd == home)
    chk("%s: connect lands in the home folder" % rp.kind.currentData(), ok)
    rp.browse(os.path.join(home, "app"))
    wait(lambda: "main.py" in items())
    its = items()
    chk("%s: folders first, files listed" % rp.kind.currentData(), its[0] == "sub dir/" and "main.py" in its)
    rp.browse(os.path.join(home, "app", "sub dir"))
    wait(lambda: "it's here.txt" in items())
    idx_item = items().index("it's here.txt")
    rp._open_item(rp.list.item(idx_item))
    ok = wait(lambda: w.current_editor() is not None and w.current_editor().text() == "quoted\n" and getattr(w.current_editor(), "_remote", None))
    chk("%s: file with space + apostrophe in its path opens" % rp.kind.currentData(), ok)
    ed = w.current_editor()
    # the file must be a visible, selected tab - and the editor that Ctrl+S will save must be
    # the same one that carries _remote, or the save lands somewhere else entirely
    chk("%s: the opened file is the current tab and visible" % rp.kind.currentData(),
        w.tabs.currentWidget() is ed and ed.isVisible() and getattr(ed, "_remote", None))
    ed.setText("changed over remote\n")
    w.save_current()
    app.processEvents()
    disk = open(os.path.join(home, "app", "sub dir", "it's here.txt")).read()
    chk("%s: Ctrl+S writes the file back" % rp.kind.currentData(), disk == "changed over remote\n")
    chk("%s: tab no longer marked modified" % rp.kind.currentData(), not ed.isModified())
    open(os.path.join(home, "app", "sub dir", "it's here.txt"), "w").write("quoted\n")
    log = open(logf).read()
    chk("%s: client called as expected" % rp.kind.currentData(), expect_log in log)

run_kind(0, lambda: (rp.host.setText("box.example"), rp.user.setText("zed"), rp.port.setText("2222"), rp.key.setText("/k/id")),
         "ssh -o ConnectTimeout=8 -o StrictHostKeyChecking=accept-new -o BatchMode=yes -p 2222 -i /k/id zed@box.example")
run_kind(1, lambda: (rp.refresh_targets(), wait(lambda: rp.cont.count() == 2), rp.cont.setCurrentText("web")), "docker exec -i web sh -c")
run_kind(2, lambda: (rp.refresh_targets(), wait(lambda: rp.cont.count() == 2), rp.cont.setCurrentText("db")), "podman exec -i db sh -c")
run_kind(3, lambda: (rp.ns.setText("prod"), rp.refresh_targets(), wait(lambda: rp.pod.count() == 2), rp.pod.setCurrentText("api-2"), rp.kc.setText("app")),
         "kubectl exec -i -n prod api-2 -c app -- sh -c")
chk("kubectl pod list parsed (pod/ prefix stripped)", rp.pod.itemText(0) == "api-1")

# binary file refused, not shown as garbage
try:
    remotefs.read_file(remotefs.Target("docker", container="web"), os.path.join(home, "app", "blob.bin")); ok = False
except remotefs.RemoteError as ex:
    ok = "binary" in str(ex)
chk("binary file is refused with a clear reason", ok)

# failure paths
t = remotefs.Target("ssh", host="x")
os.environ["PATH"] = "/nonexistent"
try:
    remotefs.listdir(t, "/"); ok = False
except remotefs.RemoteError as ex:
    ok = "not installed" in str(ex)
chk("missing client is reported plainly", ok)
os.environ["PATH"] = bindir + ":/usr/bin:/bin"
rp.kind.setCurrentIndex(0); rp.host.setText("down.example")
stub("ssh", 'echo "Connection refused" >&2; exit 255\n')
rp.target = None; rp.connect_btn.click()
wait(lambda: "refused" in rp.status.text().lower())
chk("a refused connection shows the reason and stays disconnected", "refused" in rp.status.text().lower() and rp.target is None)

# terminal command is built safely
tt = remotefs.Target("k8s", pod="api-1", namespace="prod")
chk("shell command for a pod", tt.shell_command() == "kubectl exec -it -n prod api-1 -- sh")
chk("shell command for ssh quotes the target", remotefs.Target("ssh", host="h", user="u", port="22").shell_command() == "ssh -o StrictHostKeyChecking=accept-new -p 22 u@h")
print("FAILS", len(fails)); sys.exit(1 if fails else 0)
