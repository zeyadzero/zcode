import os, sys, tempfile, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
fails = []
def chk(c, n):
    print(("PASS " if c else "FAIL ") + n)
    if not c: fails.append(n)
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QSettings
app = QApplication([])
from zcode.i18n import install_guards
install_guards()
from zcode.pinning import *
chk(external_terminal_cmd(["ssh", "-p", "22", "u@h"], which=lambda n: None) is None, "no terminal -> None")
c = external_terminal_cmd(["ssh", "-p", "22", "u@h"], which=lambda n: "/usr/bin/" + n if n == "gnome-terminal" else None)
chk(c[0] == "/usr/bin/gnome-terminal" and c[1] == "--" and "ssh -p 22 u@h" in c[-1], "gnome-terminal cmd")
c = external_terminal_cmd(["ssh", "evil; rm -rf /"], which=lambda n: "/usr/bin/" + n if n == "xterm" else None)
chk("'evil; rm -rf /'" in c[-1], "arguments are shell-quoted")
got = []
chk(launch_external(["ssh", "h"], which=lambda n: "/usr/bin/xterm" if n == "xterm" else None, starter=lambda p, a: got.append((p, a)) or True) and got[0][0] == "/usr/bin/xterm", "launch_external uses starter")
from zcode.mainwindow import MainWindow
w = MainWindow(); w.resize(1280, 760); w.show(); w._lazy_extras()
def pump(s=.2):
    t = time.time()
    while time.time() - t < s: app.processEvents()
pump(.5)
pm = w.pin_mgr
n0 = w.tools_tabs.count()
key = pm.key_of(w.tools_tabs.widget(7)); title = w.tools_tabs.tabText(7)
pm.pin(key, title); pump()
chk(pm.list.count() == 1 and pm.is_pinned(key), "pinned shows in sidebar list")
w2 = QSettings("Zeyad", "Z Code").value("pins/list", "[]")
chk(key in str(w2), "pin saved in settings")
win = pm.open_window(key); pump(.4)
chk(win is not None and win.isVisible() and w.tools_tabs.count() == n0 - 1, "opens in its own window, removed from tab bar")
chk(win.page.isVisible() or win.centralWidget() is win.page, "tool widget lives in the new window")
chk(pm.open_window(key) is win, "second click raises the same window")
win.close(); pump(.3)
chk(w.tools_tabs.count() == n0 and pm.key_of(w.tools_tabs.widget(7)) == key and not pm.windows, "closing returns the tool to its original tab")
# every tab can be pinned and popped out and returned
for i in range(w.tools_tabs.count()):
    k = pm.key_of(w.tools_tabs.widget(i))
    ww = pm.open_window(k); pump(.05)
    if ww is None: chk(False, "tab %d popped" % i); continue
    ww.close(); pump(.05)
chk(w.tools_tabs.count() == n0, "all %d tools can pop out and return" % n0)
pm.unpin(key); chk(pm.list.count() == 0, "unpin")
# ssh setting
set_ssh_terminal_mode("external"); chk(ssh_terminal_mode() == "external", "ssh mode remembered")
w.ssh_panel.term_mode.setCurrentIndex(1); chk(ssh_terminal_mode() == "external", "dropdown writes external")
w.ssh_panel.term_mode.setCurrentIndex(0); chk(ssh_terminal_mode() == "internal", "dropdown writes internal")
sent = []
import zcode.pinning as pn
pn.launch_external = lambda argv, **k: sent.append(argv) or True
set_ssh_terminal_mode("external"); w._open_ssh_terminal("bob", "h.example", "2222", "/k/id")
chk(sent and sent[0] == ["ssh", "-p", "2222", "-i", "/k/id", "bob@h.example"], "external mode launches system terminal with the ssh command: %s" % sent)
set_ssh_terminal_mode("internal"); sent.clear(); n = w.terminal.tabs.count(); w._open_ssh_terminal("bob", "h.example"); chk(not sent and w.terminal.tabs.count() == n + 1, "internal mode opens a built-in terminal tab")
os._exit(1 if fails else 0)
