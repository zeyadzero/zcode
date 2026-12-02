"""3.64.0: Remote file operations (new folder, rename, delete, upload, download). ssh / docker / podman / kubectl are replaced by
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
app_dir = os.path.join(home, "app")
rp.kind.setCurrentIndex(1); rp.cont.setEditText("web")
rp.connect_btn.click()
chk("connect", wait(lambda: rp.target is not None and rp.cwd == home))
rp.browse(app_dir); wait(lambda: "main.py" in items())
rp.new_folder("newdir"); chk("new folder created and listed", wait(lambda: "newdir/" in items()) and os.path.isdir(os.path.join(app_dir, "newdir")))
rp.new_folder("it's a dir"); chk("folder name with apostrophe", wait(lambda: "it's a dir/" in items()) and os.path.isdir(os.path.join(app_dir, "it's a dir")))
rp.list.setCurrentRow(items().index("newdir/"))
rp.rename_selected("renamed dir"); chk("rename folder", wait(lambda: "renamed dir/" in items() and "newdir/" not in items()) and os.path.isdir(os.path.join(app_dir, "renamed dir")))
rp.list.setCurrentRow(items().index("main.py"))
rp.rename_selected("renamed dir"); wait(lambda: "already exists" in rp.status.text() or "بنفس الاسم" in rp.status.text())
chk("rename refuses to overwrite", os.path.exists(os.path.join(app_dir, "main.py")) and "main.py" in items())
loc = tempfile.mkdtemp(); lf = os.path.join(loc, "up load.txt"); open(lf, "wb").write(b"\x00\xffbytes\n")
rp.upload(lf); chk("upload (binary-safe)", wait(lambda: "up load.txt" in items()) and open(os.path.join(app_dir, "up load.txt"), "rb").read() == b"\x00\xffbytes\n")
rp.list.setCurrentRow(items().index("up load.txt"))
dl = tempfile.mkdtemp(); rp.download(dl)
chk("download (binary-safe)", wait(lambda: os.path.exists(os.path.join(dl, "up load.txt"))) and open(os.path.join(dl, "up load.txt"), "rb").read() == b"\x00\xffbytes\n")
rp.list.setCurrentRow(items().index("up load.txt")); rp.delete_selected(confirm=False)
chk("delete file", wait(lambda: "up load.txt" not in items()) and not os.path.exists(os.path.join(app_dir, "up load.txt")))
rp.list.setCurrentRow(items().index("renamed dir/")); rp.delete_selected(confirm=False)
chk("delete folder", wait(lambda: "renamed dir/" not in items()))
chk("other files untouched", os.path.exists(os.path.join(app_dir, "main.py")))
rp.browse(app_dir); wait(lambda: "main.py" in items())
chk("remote list rows carry file-type icons", all(not rp.list.item(i).icon().isNull() for i in range(rp.list.count())))
# --- 3.65.1 expandable tree
rp.browse(app_dir); wait(lambda: "sub dir/" in items()); wait(lambda: False, 1.0)
rp.list.setCurrentRow(items().index("sub dir/")); rp.toggle_current()
chk("tree: folder expands in place", wait(lambda: any(t.strip() == "it's here.txt" for t in items())))
chk("tree: child is indented under its folder", items()[items().index("sub dir/") + 1].startswith("    "))
child = [i for i, t in enumerate(items()) if t.strip() == "it's here.txt"][0]
rp.list.setCurrentRow(child); rp.rename_selected("moved.txt")
chk("tree: rename a nested child", wait(lambda: os.path.exists(os.path.join(app_dir, "sub dir", "moved.txt"))))
rp.browse(app_dir); wait(lambda: "sub dir/" in items()); wait(lambda: False, 1.0); rp.list.setCurrentRow(items().index("sub dir/")); rp.toggle_current()
wait(lambda: any(t.strip() == "moved.txt" for t in items()))
rp.list.setCurrentRow(items().index("sub dir/")); rp.toggle_current()
chk("tree: folder collapses", not any(t.strip() == "moved.txt" for t in items()))
rp.cwd = "/"; rp.path.setText("/"); rp.list.clear()
print("FAILS", fails); print("fails=%d" % len(fails)); sys.exit(1 if fails else 0)
