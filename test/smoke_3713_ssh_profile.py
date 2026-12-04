"""3.71.0: SSH workbench full profile flow against a REAL ssh protocol server
(paramiko sshd on 127.0.0.1:2223): save, connect by key, connect by ssh-agent,
connect by password (real prompt typed into the terminal), edit-in-place,
delete (selection and form-fallback), persistence across a fresh panel."""
import os, sys, tempfile, threading, socket, time, subprocess
HOME = tempfile.mkdtemp(prefix="z3713home")
os.environ["HOME"] = HOME
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

fails = []
def chk(n, c, extra=""):
    print(("ok   " if c else "FAIL ") + n, extra)
    if not c:
        fails.append(n)

# ---------- real ssh server (paramiko) ----------
import paramiko
HOSTKEY = paramiko.RSAKey.generate(2048)
KEYDIR = tempfile.mkdtemp(prefix="z3713key")
KEY = os.path.join(KEYDIR, "id_ed25519")
subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", KEY], check=True)
PUB_B64 = open(KEY + ".pub").read().split()[1]
PORT = 2223

class S(paramiko.ServerInterface):
    def check_auth_password(self, username, password):
        return paramiko.AUTH_SUCCESSFUL if (username, password) == ("sandbox", "z3713pass") else paramiko.AUTH_FAILED
    def check_auth_publickey(self, username, key):
        return paramiko.AUTH_SUCCESSFUL if key.get_base64() == PUB_B64 else paramiko.AUTH_FAILED
    def get_allowed_auths(self, username):
        return "password,publickey"
    def check_channel_request(self, kind, chanid):
        return paramiko.OPEN_SUCCEEDED if kind == "session" else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED
    def check_channel_shell_request(self, channel):
        return True
    def check_channel_pty_request(self, channel, term, width, height, pixw, pixh, modes):
        return True  # a real sshd grants the pty; without this the client reports "PTY allocation request failed"

def serve(sock):
    while True:
        try:
            client, _ = sock.accept()
        except OSError:
            return
        def handle(c=client):
            try:
                t = paramiko.Transport(c)
                t.add_server_key(HOSTKEY)
                t.start_server(server=S())
                chan = t.accept(8)
                if chan is None:
                    return
                chan.send("Z3713_BANNER_OK fake-sshd ready\r\n")
                while True:
                    d = chan.recv(1024)
                    if not d:
                        break
                    chan.send(d)  # echo, like a real shell echoing typed input
                t.close()
            except Exception:
                pass
        threading.Thread(target=handle, daemon=True).start()

sock = socket.socket()
sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind(("127.0.0.1", PORT))
sock.listen(8)
threading.Thread(target=serve, args=(sock,), daemon=True).start()

# known_hosts so ssh never asks the fingerprint question.
# NOTE: OpenSSH resolves its user files via getpwuid, NOT $HOME, so the entry
# must go into the real home's known_hosts; removed again at the end.
import pwd
REALHOME = pwd.getpwuid(os.getuid()).pw_dir
KH = os.path.join(REALHOME, ".ssh", "known_hosts")
KH_LINE = "[127.0.0.1]:%d ssh-rsa %s z3713" % (PORT, HOSTKEY.get_base64())
os.makedirs(os.path.dirname(KH), exist_ok=True)
kh_old = open(KH).read() if os.path.exists(KH) else ""
with open(KH, "a") as f:
    f.write(KH_LINE + "\n")
import atexit
def _restore_kh():
    try:
        with open(KH, "w") as f:
            f.write(kh_old)
    except OSError:
        pass
atexit.register(_restore_kh)

from PyQt5.QtWidgets import QApplication, QPushButton
from PyQt5.QtCore import Qt
app = QApplication([])
from zcode.mainwindow import MainWindow
from zcode.panels import SSHPanel
from zcode.emulator import EmulatorView

w = MainWindow()
p = w.ssh_panel

def btn(prefix):
    # The workbench embeds other panels that carry their own Connect/Delete
    # buttons, so prefer the ones in the same row as the form's Save button.
    found = [b for b in p.findChildren(QPushButton) if b.text().startswith(prefix)]
    if not found:
        raise AssertionError("button " + prefix + " not found")
    saves = [b for b in p.findChildren(QPushButton) if b.text().startswith("Save")]
    if saves:
        row = saves[0].parentWidget()
        inrow = [b for b in row.findChildren(QPushButton) if b.text().startswith(prefix)]
        if inrow:
            return inrow[0]
    return found[0]

def fill(user, host, port, key):
    p.f_user.setText(user)
    p.f_host.setText(host)
    p.f_port.setValue(port)
    p.f_key.setText(key)

def pump(seconds, cond):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.15)
    return cond()

def latest_screen():
    tabs = w.terminal.tabs
    tw = tabs.widget(tabs.count() - 1)
    return tw.view.toPlainText() if tw and hasattr(tw, "view") else ""

# ----- save -----
fill("sandbox", "127.0.0.1", PORT, KEY)
btn("Save").click()
app.processEvents()
chk("save adds one entry", p.saved.count() == 1)
chk("save writes the state file", os.path.exists(p.state_file) and "127.0.0.1" in open(p.state_file).read())
chk("save auto-selects the new row", p.saved.currentRow() == 0)

# ----- edit in place (same user@host:port updates, no duplicate) -----
KEY2 = KEY  # same file; change another field instead: switch key path text
fill("sandbox", "127.0.0.1", PORT, KEY + " ")
p.f_key.setText(KEY)  # keep key; edit means re-save same target
btn("Save").click()
app.processEvents()
chk("re-save of same server does not duplicate", p.saved.count() == 1)

# ----- persistence across restart (fresh panel instance) -----
p2 = SSHPanel()
app.processEvents()
chk("a fresh panel loads the saved server (persistence)", p2.saved.count() == 1)

# ----- connect with key auth (internal terminal, real ssh to real server) -----
tabs_before = w.terminal.tabs.count()
btn("Connect").click()
got = pump(20, lambda: "Z3713_BANNER_OK" in latest_screen())
chk("connect by key opens a terminal and reaches the server", w.terminal.tabs.count() > tabs_before and got,
    latest_screen()[-120:] if not got else "")
chk("connect focuses the terminal widget", w.bottom_tabs.currentWidget() is w.terminal)
chk("connect titles the tab with the profile name",
    w.terminal.tabs.tabText(w.terminal.tabs.count() - 1) == "ssh:sandbox@127.0.0.1",
    w.terminal.tabs.tabText(w.terminal.tabs.count() - 1))

# ----- connect with ssh-agent (no -i on the profile) -----
agent = subprocess.run(["ssh-agent", "-s"], capture_output=True, text=True).stdout
for kv in agent.split(";"):
    if "=" in kv:
        k, v = kv.strip().split("=", 1)
        if k in ("SSH_AUTH_SOCK", "SSH_AGENT_PID"):
            os.environ[k] = v
subprocess.run(["ssh-add", KEY], env=dict(os.environ), capture_output=True, check=True)
fill("sandbox", "127.0.0.1", PORT, "")
btn("Connect").click()
got = pump(20, lambda: "Z3713_BANNER_OK" in latest_screen())
chk("connect by ssh-agent reaches the server with no key on the profile", got,
    latest_screen()[-120:] if not got else "")

# ----- connect with password (real prompt typed into the terminal) -----
os.environ.pop("SSH_AUTH_SOCK", None)
os.environ.pop("SSH_AGENT_PID", None)
btn("Connect").click()
asked = pump(20, lambda: "password:" in latest_screen())
chk("connect with no key asks the password inside the terminal", asked,
    latest_screen()[-120:] if not asked else "")
if asked:
    tw = w.terminal.tabs.widget(w.terminal.tabs.count() - 1)
    tw.view.send.emit(b"z3713pass\r")
    got = pump(20, lambda: "Z3713_BANNER_OK" in latest_screen())
    chk("typing the password into the terminal completes the login", got,
        latest_screen()[-120:] if not got else "")

# ----- delete via the auto-selected row -----
fill("sandbox", "127.0.0.1", PORT, KEY)
btn("Save").click()
app.processEvents()
btn("Delete").click()
app.processEvents()
chk("delete removes the selected entry", p.saved.count() == 0)
chk("delete says what it did", "deleted" in p.out.toPlainText())

# ----- delete with nothing selected falls back to the form target -----
btn("Save").click()
app.processEvents()
p.saved.clearSelection()
p.saved.setCurrentRow(-1)
btn("Delete").click()
app.processEvents()
chk("delete with no selection removes the form's server", p.saved.count() == 0,
    p.out.toPlainText()[:60])
chk("state file empty at the end", open(p.state_file).read().strip() == "[]")

# ----- regression: 3 profiles, restart, distinct labels (his "names unified" bug) -----
p3 = SSHPanel()
app.processEvents()
for u, h, po in [("alice", "web1.example.com", 22), ("bob", "db2.example.com", 2222), ("root", "10.0.0.5", 22)]:
    p3.f_user.setText(u); p3.f_host.setText(h); p3.f_port.setValue(po); p3.f_key.setText("")
    p3.save_conn()
    app.processEvents()
p4 = SSHPanel()  # restart
app.processEvents()
labels = [p4.saved.item(i).text() for i in range(p4.saved.count())]
chk("3 profiles persist with 3 distinct labels", labels == ["alice@web1.example.com", "bob@db2.example.com:2222", "root@10.0.0.5"], repr(labels))
import json as _json
recs = _json.load(open(p3.state_file))
chk("state file holds 3 distinct records", len({(r["user"], r["host"], r["port"]) for r in recs}) == 3)
for i in range(p4.saved.count()):
    p4.saved.setCurrentRow(i)
p4.saved.setCurrentRow(0)
p4.rm_conn(); p4.saved.setCurrentRow(0)
p4.rm_conn(); p4.saved.setCurrentRow(0)
p4.rm_conn()
app.processEvents()

# ----- reopen app, connect internal with a saved PASSWORD profile (no key) -----
w2 = MainWindow()
p5 = w2.ssh_panel
app.processEvents()
p5.f_user.setText("sandbox"); p5.f_host.setText("127.0.0.1"); p5.f_port.setValue(PORT); p5.f_key.setText("")
p5.save_conn()
app.processEvents()
w2.close(); p5.setParent(None); p5.deleteLater(); app.processEvents()
os.environ.pop("SSH_AUTH_SOCK", None); os.environ.pop("SSH_AGENT_PID", None)
w3 = MainWindow()  # full app reopen: profile comes from ssh.json on disk
p6 = w3.ssh_panel
app.processEvents()
chk("reopen loads the password profile from disk",
    p6.saved.count() == 1 and p6.saved.item(0).text() == "sandbox@127.0.0.1:%d" % PORT,
    p6.saved.item(0).text() if p6.saved.count() else "EMPTY")

def latest_screen3():
    tabs = w3.terminal.tabs
    tw = tabs.widget(tabs.count() - 1)
    return tw.view.toPlainText() if tw and hasattr(tw, "view") else ""

p6.saved.setCurrentRow(0)
p6._load_into_form(p6.saved.item(0))
p6.connect_now()  # what double-click does
asked = pump(20, lambda: "password:" in latest_screen3())
chk("after reopen, connect asks the password in the internal terminal", asked,
    latest_screen3()[-120:] if not asked else "")
if asked:
    tw = w3.terminal.tabs.widget(w3.terminal.tabs.count() - 1)
    tw.view.send.emit(b"z3713pass\r")
    got = pump(20, lambda: "Z3713_BANNER_OK" in latest_screen3())
    chk("after reopen, typing the password completes the login", got,
        latest_screen3()[-120:] if not got else "")
w3.close()

# ----- host validation: the 192.121.144 typo class -----
from zcode.panels import explain_host
d, warn = explain_host("192.121.144")
chk("3-octet IPv4 is flagged", bool(warn))
chk("3-octet IPv4 shown as ssh will dial it", d == "192.121.0.144", d)
d, warn = explain_host("192.168.121.144")
chk("clean IPv4 is accepted without warning", not warn and d == "192.168.121.144")
d, warn = explain_host("example.com")
chk("hostnames pass through without warning", not warn and d == "example.com")
d, warn = explain_host("999.1.2.3")
chk("out-of-range octet is flagged", bool(warn))

fill("sandbox", "192.121.144", PORT, "")
p.connect_now()
app.processEvents()
out = p.out.toPlainText()
chk("connect shows how ssh will dial a mistyped host", "192.121.0.144" in out and "⚠" in out, out[:100])

print()
print("FAILS", len(fails))
sys.exit(1 if fails else 0)
