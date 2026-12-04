"""smoke_3773: New Project dialog lists the 28 templates, template manager adds a user folder and deletes/restores,
and a project made from a user template and from a stage-E template is really written. Frames to /downloads/review/."""
import os, sys, tempfile, faulthandler
faulthandler.dump_traceback_later(80, exit=True)
HOME = tempfile.mkdtemp(prefix="zc_home_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
from zcode.i18n import install_guards; install_guards()
from zcode import projectwizard as PW
bad = []
def chk(c, m):
    print(("PASS " if c else "FAIL ") + m); sys.stdout.flush()
    if not c: bad.append(m)
from zcode.mainwindow import MainWindow
w = MainWindow(); w._offer_recovery = lambda: None; w.recovery.clear_all(); w.show(); w.set_language("en"); app.processEvents()
base = tempfile.mkdtemp(prefix="zc_proj_")
dlg = PW.ProjectWizardDialog(w, base_dir=base); dlg.show(); app.processEvents()
chk(dlg.types.count() == 28, "New Project lists 28 templates (%d)" % dlg.types.count())
labels = [dlg.types.item(i).text() for i in range(dlg.types.count())]
for need in ("Django app", "NestJS app", "React app", "Vue app", "Java (Maven)", "PHP / Laravel", "Odoo module", "Docker + Compose",
             "Kubernetes manifests", "Helm chart", "Terraform", "Ansible playbook", "Ansible role", "GitHub Actions", "GitLab CI", "C++ with CMake"):
    chk(any(l.startswith(need) for l in labels), "template present: " + need)
dlg.loc.setText("/home/zeyad/Projects")   # display path for guide frames (nothing is written there)
dlg.grab().save("/downloads/review/templates_wizard_en.png")
# user template from a real folder
src = os.path.join(tempfile.mkdtemp(), "my-kit"); os.makedirs(src + "/sub")
open(src + "/README.md", "w").write("# {name}\nmine\n"); open(src + "/sub/{name}.txt", "w").write("module {modname}\n")
open(src + "/blob.bin", "wb").write(b"\x00\x01\x02")
m = PW.TemplateManagerDialog(w); m.show(); app.processEvents()
n0 = m.list.count()
m.add_path(src)
chk(m.list.count() == n0 + 1 and any("my-kit" in m.list.item(i).text() and "[yours]" in m.list.item(i).text() for i in range(m.list.count())), "manager: added folder shows as yours")
m.msg.clear(); m.add_path(src)
chk("already exists" in m.msg.text(), "manager: adding the same folder twice is refused with a reason: " + m.msg.text())
for i in range(m.list.count()):
    if m.list.item(i).data(0x100) == "user:my-kit": m.list.setCurrentRow(i); m.list.scrollToItem(m.list.item(i))
m.msg.clear(); app.processEvents()
m.grab().save("/downloads/review/templates_manager_custom_added_en.png")
root = os.path.join(base, "proj-a"); main, written = PW.scaffold("user:my-kit", "proj-a", root)
chk(open(root + "/README.md").read() == "# proj-a\nmine\n" and open(root + "/sub/proj-a.txt").read() == "module proj_a\n" and open(root + "/blob.bin", "rb").read() == b"\x00\x01\x02",
    "user template: name substituted in text + file names, binary copied untouched")
# delete a built-in and a user one
for i in range(m.list.count()):
    if m.list.item(i).data(0x100) == "helm": m.list.setCurrentRow(i); break
m.delete_selected()
chk(not any(t["id"] == "helm" for t in PW.all_templates()) and any(t["id"] == "helm" for t in PW.all_templates(True)), "delete built-in hides it (helm)")
for i in range(m.list.count()):
    if m.list.item(i).data(0x100) == "user:my-kit": m.list.setCurrentRow(i); break
m.delete_selected()
chk(not os.path.exists(os.path.join(PW.store_dir(), "my-kit")), "delete user template removes it from disk")
m.list.scrollToBottom(); app.processEvents(); m.grab().save("/downloads/review/templates_manager_after_delete_en.png")
m.restore()
chk(any(t["id"] == "helm" for t in PW.all_templates()), "restore brings built-ins back")
m.list.scrollToTop(); app.processEvents(); m.grab().save("/downloads/review/templates_manager_after_restore_en.png")
# real create through the dialog path
dlg2 = PW.ProjectWizardDialog(w, base_dir=base); dlg2.show()
for i in range(dlg2.types.count()):
    if dlg2.types.item(i).data(0x100) == "cpp-cmake": dlg2.types.setCurrentRow(i)
dlg2.name.setText("calc app"); dlg2._accept()
chk(dlg2.result and dlg2.result[1] == "calc-app", "dialog accepts and normalises the name: %r" % (dlg2.result,))
tid, name, root2, g = dlg2.result; main, written = PW.scaffold(tid, name, root2, True)
chk(os.path.isfile(root2 + "/CMakeLists.txt") and os.path.isdir(root2 + "/.git"), "project really created on disk with git init")
dlg3 = PW.ProjectWizardDialog(w, base_dir=base); dlg3.name.setText("calc-app"); dlg3._accept()
chk(dlg3.result is None and dlg3.err.text(), "existing folder refused: " + dlg3.err.text())
w.set_language("ar")
dar = PW.ProjectWizardDialog(w, base_dir=base); dar.show(); mar = PW.TemplateManagerDialog(w); mar.show(); app.processEvents()
chk("add a folder" not in mar.note.text().lower() and "أضف مجلدًا" in mar.note.text(), "AR manager note is Arabic only")
mar.setFixedWidth(480); app.processEvents()
nw = mar.note.contentsRect().width()
chk(mar.note.heightForWidth(nw) <= 100 and mar.note.text().count("\n") == 2 and mar.b_add.width() * 4 <= 480, "AR note wraps in <=100px at the narrowest width (%d), buttons fit" % mar.note.heightForWidth(nw))
mar.add_path(src); mar.list.scrollToBottom(); app.processEvents()
dar.grab().save("/downloads/review/templates_wizard_ar.png"); mar.grab().save("/downloads/review/templates_manager_ar.png")
w.recovery.clear_all()
print("FAILS", len(bad), bad); sys.stdout.flush(); os._exit(1 if bad else 0)
