"""Row 112: the Vagrant panel against a real vagrant, with no hypervisor.

vagrant 2.4.1 is installed in this rig as an extracted AppImage (no root, no
FUSE). Everything here is what vagrant really answers on a machine with no
provider: the provider refusal, a Vagrantfile syntax error, an empty box list,
and the panel saying so. Anything that needs a machine is not touched."""
import io, os, sys, tempfile, time
REAL_HOME = os.path.expanduser("~")          # before HOME is pointed at a scratch dir
HOME = tempfile.mkdtemp(prefix="zc_3993_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
VAG = os.path.join(REAL_HOME, "bin")        # the vagrant wrapper installed for this rig
os.environ["PATH"] = VAG + ":" + os.environ.get("PATH", "")
from PyQt5.QtWidgets import QApplication
app = QApplication(sys.argv)
from zcode.i18n import install_guards, apply_language; install_guards()
from zcode.vagrantpanel import (VagrantPanel, vagrant_path, detect_providers,
                               has_placeholder, machine_readable_message, screen_text,
                               machine_rows)

fails, N = [], [0]
def chk(name, cond, got=""):
    N[0] += 1
    print(("ok   " if cond else "FAIL ") + name + ((" | " + str(got)) if got != "" else ""))
    if not cond: fails.append(name)

def pump(panel, secs=25):
    """Let the real process finish: QProcess needs the event loop, not sleep."""
    end = time.time() + secs
    while panel.proc is not None and time.time() < end:
        app.processEvents(); time.sleep(0.05)
    app.processEvents(); time.sleep(0.2)

# --- the two pure helpers that keep vagrant's raw text off the screen
row = ('1796865467,,error-exit,Vagrant::Errors::NoDefaultProvider,'
       'No usable default provider.' + chr(92) + 'n' + chr(92) + 'nInstall VirtualBox%!(VAGRANT_COMMA) please.')
want = ('No usable default provider.' + chr(10) + chr(10) + 'Install VirtualBox%!(VAGRANT_COMMA) please.')
chk("the machine-readable row yields the message, not the row",
    machine_readable_message(row) == want, repr(machine_readable_message(row)))
chk("plain text is not mistaken for a machine-readable row",
    machine_readable_message("Vagrantfile is fine") == "", repr(machine_readable_message("Vagrantfile is fine")))
chk("both template families are recognised",
    has_placeholder("%(VAGRANT_COMMAND)s") and has_placeholder("x%!(VAGRANT_COMMA)y")
    and not has_placeholder("No usable default provider"))
chk("a normal message passes through untouched",
    screen_text("Vagrantfile validated successfully") == "Vagrantfile validated successfully")
chk("a templated message becomes one sentence, no template left",
    "%(" not in screen_text("%(VAGRANT_COMMAND)s") and "provider" in screen_text("%(VAGRANT_COMMAND)s"))

# --- a notice line is not a machine: it used to land in the table as "vagrant"
notice = ("1796865474,vagrant,ui,info,==> vagrant: A new version is available!\n"
          "1796865474,web,state,running\n"
          "1796865474,web,provider-name,virtualbox\n"
          "1796865474,,error-exit,Vagrant::Errors::NoDefaultProvider,No usable default provider.")
rows = machine_rows(notice)
chk("a vagrant notice is not listed as a machine", [r[0] for r in rows] == ["web"], rows)
chk("and the real machine keeps its state and provider", rows and rows[0] == ("web", "running", "virtualbox"), rows)

chk("vagrant is on PATH in this rig", vagrant_path() is not None, vagrant_path())
chk("no hypervisor provider is installed here",
    all(not ok for _p, ok in detect_providers()), detect_providers())

good = tempfile.mkdtemp(prefix="vg_good_")
open(os.path.join(good, "Vagrantfile"), "w").write(
    'Vagrant.configure("2") do |config|\n  config.vm.box = "generic/ubuntu2204"\n  config.vm.hostname = "zcode"\nend\n')
bad = tempfile.mkdtemp(prefix="vg_bad_")
open(os.path.join(bad, "Vagrantfile"), "w").write(
    'Vagrant.configure("2") do |config|\n  config.vm.box = \nend\n')

p = VagrantPanel(get_cwd=lambda: good); p.resize(1000, 620); p.show(); p.raise_(); p.activateWindow()
QApplication.setActiveWindow(p); app.processEvents(); apply_language(p, "en"); app.processEvents(); time.sleep(0.3)
p.folder.setText(good); p.refresh(); pump(p)
prov = p.provider_lbl.text()
chk("the panel lists every provider as missing", "virtualbox: -" in prov and "libvirt: -" in prov, prov)
out = p.out.toPlainText()
chk("the panel really ran vagrant and kept its words", "Vagrant" in out or "provider" in out, out[:120])
rawp = os.path.join(good, ".zcode", "vagrant-raw.log")
chk("the screen carries no unfilled template at all", "%(" not in out and "%!" not in out, out[:200])
chk("and no machine-readable row reaches the screen", ",," not in out, out[:200])
chk("and says in one sentence that no provider is installed",
    ("provider" in out and ("مركّب" in out or "Install one" in out)), out[:200])
chk("the raw vagrant text went to the log, not the screen", os.path.exists(rawp), rawp)
rawtxt = io.open(rawp, encoding="utf-8").read() if os.path.exists(rawp) else ""
chk("and the log holds the unfilled template vagrant really printed", "%!(VAGRANT_COMMA)" in rawtxt, rawtxt[:120])
chk("and the refusal vagrant really gave is in that log too", "No usable default provider" in rawtxt, rawtxt[:200])
chk("the one sentence is shown once, not repeated per chunk", out.count("vagrant up") <= 2, out.count("vagrant up"))
chk("the panel says status failed rather than showing machines",
    ("failed" in p.status.text()) or ("لا يوجد" in p.status.text()), p.status.text())
p.grab().save("/downloads/reports/r112-vagrant-status.png")
p.grab().save("/downloads/reports/r112-vagrant-noprovider.png")

# --- a broken Vagrantfile is caught by validate, and vagrant names the file and line
p.folder.setText(bad); p.refresh(); pump(p)
p.out.clear()
p.validate(); pump(p)
out2 = p.out.toPlainText()
chk("validate reports the syntax error", "syntax error" in out2, out2[:200])
chk("and names the file", "Vagrantfile" in out2, "Vagrantfile" in out2)
chk("the strip says validation failed",
    ("Validation failed" in p.status.text()) or ("خطأ" in p.status.text()), p.status.text())
p.grab().save("/downloads/reports/r112-vagrant-validate.png")

# --- boxes: an empty list, not an error
p.folder.setText(good); p.out.clear(); p.status.setText(""); p.box_list(); pump(p)
out3 = p.out.toPlainText()
chk("box list runs without an error", "failed" not in p.status.text().lower() and "Error" not in out3, out3[:160] or p.status.text())
chk("and the box table stays empty", p.btree.topLevelItemCount() == 0, p.btree.topLevelItemCount())

# --- no vagrant at all: the panel says so instead of failing silently
old = os.environ["PATH"]
os.environ["PATH"] = "/nonexistent"
try:
    chk("with no vagrant the path lookup is empty", vagrant_path() is None)
    p.out.clear()
    ran = p._run("status", ["status"])
    chk("and the panel refuses to run", ran is False, ran)
    chk("and says vagrant is not installed",
        ("not installed" in p.status.text()) or ("غير مثبّت" in p.status.text()), p.status.text())
finally:
    os.environ["PATH"] = old

print("\n%d checks, %d failed" % (N[0], len(fails)))
print("FAILED: " + ", ".join(fails) if fails else "ALL GREEN")
sys.exit(1 if fails else 0)
