import os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication, QMessageBox
app = QApplication(sys.argv)
from zcode import vagrantpanel as V
# row 254/257: the app's dialogs replaced the Qt statics, so route the new calls through
# the stubs this file installs. The lambda reads the static at call time, so a later re-stub
# still applies; without this a check that says "it asks first" passes without anything asked.
try:
    from zcode import confirm as _zc_confirm
    _zc_confirm.ask = lambda *a, **k: QMessageBox.question(*a) == QMessageBox.Yes
    _zc_confirm.notice = lambda *a, **k: (QMessageBox.warning(*a) if hasattr(QMessageBox, "warning")
                                          else QMessageBox.information(*a))
except Exception:
    pass

fails = []
def check(n, c):
    print(("ok   " if c else "FAIL ") + n)
    if not c: fails.append(n)
ST = "1,web,metadata,provider,virtualbox\n2,web,provider-name,virtualbox\n3,web,state,running\n4,web,state-human-short,running\n5,db,provider-name,virtualbox\n6,db,state,poweroff\n"
check("status parse", V.machine_rows(ST) == [("web","running","virtualbox"),("db","poweroff","virtualbox")])
BX = "1,,box-name,ubuntu/jammy64\n1,,box-provider,virtualbox\n1,,box-version,20240101.0.0\n2,,box-name,generic/alpine\n2,,box-provider,libvirt\n2,,box-version,4.3.12\n"
check("box parse", V.box_rows(BX) == [("ubuntu/jammy64","virtualbox","20240101.0.0"),("generic/alpine","libvirt","4.3.12")])
check("snapshot parse", V.snapshot_names("==> default: x\nclean\nafter-install\n") == ["clean","after-install"])
check("name validation", V.valid_name("ubuntu/jammy64") and not V.valid_name("-f") and not V.valid_name("a;rm") and not V.valid_name("a b"))
check("cmd up/destroy", V.machine_cmd("up","web") == ["up","web"] and V.machine_cmd("destroy","web") == ["destroy","-f","web"])
check("cmd snapshot", V.machine_cmd("snap-save","web",["s1"]) == ["snapshot","save","web","s1"] and V.machine_cmd("snap-save","",["s1"]) == ["snapshot","save","s1"])
check("cmd box", V.box_cmd("remove","x") == ["box","remove","--force","x"] and V.box_cmd("update","x") == ["box","update","--box","x"])
check("5 templates with Vagrant.configure", len(V.TEMPLATES) == 5 and all("Vagrant.configure" in t for t in V.TEMPLATES.values()))
check("providers list", [p for p,_ in V.detect_providers()][:2] == ["virtualbox","libvirt"])

tmp = tempfile.mkdtemp(); bindir = os.path.join(tmp, "bin"); os.makedirs(bindir)
log = os.path.join(tmp, "calls.log")
stub = '''#!/bin/sh
echo "$@" >> %s
case "$1" in
 status) printf '%s' ;;
 box) if [ "$2" = list ]; then printf '%s'; else echo "box $@ ok"; fi ;;
 snapshot) if [ "$2" = list ]; then echo clean; echo after-install; else echo "snap $@ ok"; fi ;;
 validate) echo "Vagrantfile validated successfully."; ;;
 up) echo "Bringing machine up"; sleep 0.2; echo "==> up done" ;;
 *) echo "ran $@" ;;
esac
''' % (log, ST.replace("\n","\\n"), BX.replace("\n","\\n"))
open(os.path.join(bindir,"vagrant"),"w").write(stub); os.chmod(os.path.join(bindir,"vagrant"),0o755)

# missing vagrant is honest
proj = os.path.join(tmp,"p"); os.makedirs(proj)
term = []
pan = V.VagrantPanel(lambda: proj, lambda c, cwd=None: term.append((c,cwd)))
pan.show()
if not V.vagrant_path():
    pan.machine_action("up")
    check("missing vagrant message", "not installed" in pan.status.text())
os.environ["PATH"] = bindir + ":" + os.environ["PATH"]
def wait(cond, ms=8000):
    t=time.time()
    while time.time()-t<ms/1000 and not cond(): app.processEvents(); time.sleep(0.01)
    return cond()
pan.folder.setText(proj); pan.refresh()
check("no Vagrantfile message", "No Vagrantfile" in pan.status.text())
pan.tpl.setCurrentIndex(0); pan.editor.setPlainText(V.TEMPLATES[pan.tpl.currentText()]); pan.save_file()
check("Vagrantfile saved", os.path.isfile(os.path.join(proj,"Vagrantfile")))
pan.refresh()
check("machines listed", wait(lambda: pan.mtree.topLevelItemCount()==2))
check("state shown", pan.mtree.topLevelItem(0).text(1)=="running")
pan.mtree.topLevelItem(0).setSelected(True)
pan.machine_action("up")
check("live output", wait(lambda: "==> up done" in pan.out.toPlainText()))
check("exit line", wait(lambda: "[exit 0]" in pan.out.toPlainText()))
check("busy cleared", wait(lambda: pan.proc is None and pan.cancel_btn.isEnabled()==False))
pan.box_list(); check("boxes listed", wait(lambda: pan.btree.topLevelItemCount()==2))
pan.snap_list(); check("snapshots listed", wait(lambda: pan.snaps.count()==2))
pan.snaps.setCurrentIndex(1); wait(lambda: pan.proc is None)
pan.snap_restore(); check("restore passes target+name", wait(lambda: "snapshot restore web after-install" in open(log).read()))
wait(lambda: pan.proc is None)
pan.validate(); check("validate ok", wait(lambda: "valid" in pan.status.text()))
wait(lambda: pan.proc is None)
pan.ssh(); check("ssh goes to terminal", term and term[-1][0]=="vagrant ssh web" and term[-1][1]==proj)
# destroy asks first; answer No -> nothing runs
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.No)
n0 = open(log).read().count("destroy"); pan.destroy(); app.processEvents()
check("destroy cancelled runs nothing", open(log).read().count("destroy")==n0)
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
pan.destroy(); check("destroy confirmed uses -f", wait(lambda: "destroy -f web" in open(log).read()))
# init refuses to overwrite
wait(lambda: pan.proc is None)
pan.init_project(); check("init does not overwrite", "already exists" in pan.status.text())
print("FAILS:", fails or "none"); sys.stdout.flush(); os._exit(1 if fails else 0)
