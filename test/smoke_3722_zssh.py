"""3.72.0: interactive SSH terminals use zssh (zeroshell on the remote) when the
setting is on and zssh is installed, plain ssh otherwise. BatchMode paths
(remotefs/scp) never switch. No SSH_ASKPASS_REQUIRE leaks process-wide."""
import os, sys, tempfile
HOME = tempfile.mkdtemp(prefix="z3722home")
os.environ["HOME"] = HOME
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

fails = []
def chk(n, c, extra=""):
    print(("ok   " if c else "FAIL ") + n, extra)
    if not c:
        fails.append(n)

from PyQt5.QtWidgets import QApplication
app = QApplication([])
from PyQt5.QtCore import QSettings
from zcode import pinning
from zcode import remotefs

WITH = lambda t: "/usr/bin/" + t            # every tool installed
WITHOUT = lambda t: None                     # nothing installed
QS = QSettings("Zeyad", "Z Code")
# suite_tool() now checks real files (vendored copy, /usr/bin). This test is about the decision logic,
# so the lookup is stubbed to "whatever `which` says"; the real lookup is covered by the packaged launch gate.
pinning.suite_tool = lambda name, which=None: (which or (lambda t: None))(name) or ""

# default: on when zssh installed, off when not
QS.remove("ssh/zssh")
chk("default on when zssh installed", pinning.use_zssh(WITH) is True)
chk("default off when zssh missing", pinning.use_zssh(WITHOUT) is False)
pinning.set_use_zssh(False)
chk("user off wins over installed", pinning.use_zssh(WITH) is False)
pinning.set_use_zssh(True)
chk("user on with zssh installed", pinning.use_zssh(WITH) is True)
chk("user on but zssh missing -> still ssh", pinning.use_zssh(WITHOUT) is False)

# interactive argv
QS.remove("ssh/zssh")
a = pinning.interactive_ssh_argv("zeyad", "host.example", "22", "", WITH)
chk("interactive argv picks zssh, ssh-compatible flags", a == ["/usr/bin/zssh", "-p", "22", "zeyad@host.example"], str(a))
a = pinning.interactive_ssh_argv("zeyad", "host.example", "2222", "/k/id", WITH)
chk("interactive argv carries port and key", a == ["/usr/bin/zssh", "-p", "2222", "-i", "/k/id", "zeyad@host.example"], str(a))
a = pinning.interactive_ssh_argv("zeyad", "host.example", "22", "", WITHOUT)
chk("no zssh -> plain ssh argv", a == ["ssh", "-p", "22", "zeyad@host.example"], str(a))
pinning.set_use_zssh(False)
a = pinning.interactive_ssh_argv("zeyad", "host.example", "22", "", WITH)
chk("setting off -> plain ssh even with zssh", a[0] == "ssh", str(a))
QS.remove("ssh/zssh")

# BatchMode paths never switch
t = remotefs.Target("ssh", host="h", user="u", key="k")
chk("remotefs argv is always plain ssh", t.argv("true")[0] == "ssh", str(t.argv("true")))

# the SSH workbench checkbox reflects install state
from zcode.panels import SSHPanel
import shutil as _sh
p = SSHPanel()
chk("zssh checkbox present", hasattr(p, "zssh_box"))
if _sh.which("zssh"):
    chk("checkbox enabled when zssh installed", p.zssh_box.isEnabled())
else:
    chk("checkbox disabled when zssh missing (sandbox)", not p.zssh_box.isEnabled() and not p.zssh_box.isChecked())
p.setParent(None); p.deleteLater(); app.processEvents()

# no process-wide askpass pollution from any of this
chk("SSH_ASKPASS_REQUIRE not set process-wide", "SSH_ASKPASS_REQUIRE" not in os.environ)
chk("SSH_ASKPASS not set process-wide", "SSH_ASKPASS" not in os.environ)

print("FAILS:", len(fails), fails)
sys.exit(1 if fails else 0)
