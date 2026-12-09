"""3.72.0: password + ssh-agent auth for remote workspaces (remotefs) and scp
transfers, against a real paramiko sshd. Password runs through a throwaway
SSH_ASKPASS dir that is wiped after the run; nothing is stored."""
import os, sys, tempfile, threading, socket, subprocess, time
HOME = tempfile.mkdtemp(prefix="z3721home")
os.environ["HOME"] = HOME
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

fails = []
def chk(n, c, extra=""):
    print(("ok   " if c else "FAIL ") + n, extra)
    if not c:
        fails.append(n)

import paramiko
HOSTKEY = paramiko.RSAKey.generate(2048)
KEYDIR = tempfile.mkdtemp(prefix="z3721key")
KEY = os.path.join(KEYDIR, "id_ed25519")
subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", KEY], check=True)
PUB_B64 = open(KEY + ".pub").read().split()[1]
PORT = 2294

class S(paramiko.ServerInterface):
    def check_auth_password(self, username, password):
        return paramiko.AUTH_SUCCESSFUL if (username, password) == ("sandbox", "z3721pass") else paramiko.AUTH_FAILED
    def check_auth_publickey(self, username, key):
        return paramiko.AUTH_SUCCESSFUL if key.get_base64() == PUB_B64 else paramiko.AUTH_FAILED
    def get_allowed_auths(self, username):
        return "password,publickey"
    def check_channel_request(self, kind, chanid):
        return paramiko.OPEN_SUCCEEDED if kind == "session" else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED
    def check_channel_exec_request(self, channel, command):
        self._cmd = command
        return True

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
                srv = S()
                t.start_server(server=srv)
                chan = t.accept(8)
                if chan is None:
                    return
                while not getattr(srv, "_cmd", None):
                    time.sleep(0.05)
                cmd = srv._cmd.decode()
                if cmd.startswith("echo"):
                    chan.send(cmd[5:].encode() + b"\n")
                else:
                    chan.send(b"z3721-remote-ok\n")
                chan.send_exit_status(0)
                time.sleep(0.3)  # let the client drain before teardown (single-core race)
                chan.close()
                t.close()
            except Exception as e:
                # a silent pass here turned a server-side failure into a bare
                # "Connection reset by peer" on the client side
                print("server error:", type(e).__name__, e)
        threading.Thread(target=handle, daemon=True).start()

# known_hosts: OpenSSH resolves its user files via getpwuid, NOT $HOME,
# so the entry must go into the real home's known_hosts; removed at the end.
import pwd
REALHOME = pwd.getpwuid(os.getuid()).pw_dir
KH = os.path.join(REALHOME, ".ssh", "known_hosts")
os.makedirs(os.path.dirname(KH), exist_ok=True)
# drop stale entries for this port from earlier crashed runs (host key differs each run)
try:
    _keep = [l for l in open(KH).read().splitlines() if not l.startswith("[127.0.0.1]:%d " % PORT)]
    open(KH, "w").write("\n".join(_keep) + ("\n" if _keep else ""))
except OSError:
    pass
KHLINE = "[127.0.0.1]:%d %s %s" % (PORT, HOSTKEY.get_name(), HOSTKEY.get_base64())
with open(KH, "a") as f:
    f.write(KHLINE + "\n")

srv_sock = socket.socket()
srv_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
srv_sock.bind(("127.0.0.1", PORT))
srv_sock.listen(8)
threading.Thread(target=serve, args=(srv_sock,), daemon=True).start()

# no agent for the password checks
os.environ.pop("SSH_AUTH_SOCK", None)
os.environ.pop("SSH_AGENT_PID", None)

from zcode import remotefs
from zcode.askpass import Askpass

# askpass mechanics
ap = Askpass("s3cret")
st = os.stat(ap.dir)
chk("askpass dir is 0700", (st.st_mode & 0o777) == 0o700, oct(st.st_mode & 0o777))
st = os.stat(ap._pw)
chk("password file is 0600", (st.st_mode & 0o777) == 0o600)
out = subprocess.run([ap.script], capture_output=True, text=True).stdout
chk("askpass script prints the password", out == "s3cret")
env = ap.env({})
chk("askpass env forces SSH_ASKPASS_REQUIRE", env.get("SSH_ASKPASS_REQUIRE") == "force" and env.get("SSH_ASKPASS") == ap.script and "DISPLAY" in env)
d = ap.dir
ap.cleanup()
chk("cleanup wipes the askpass dir", not os.path.exists(d))

# password auth through remotefs against the real sshd (no key, no agent)
t = remotefs.Target("ssh", host="127.0.0.1", user="sandbox", port=str(PORT), password="z3721pass")
chk("password target drops BatchMode", "BatchMode=yes" not in t.argv("true"), str(t.argv("true")))
out = remotefs.run(t, "echo hi-from-remote").decode()
chk("remotefs run with password reaches the server", "hi-from-remote" in out, out[:80])

# wrong password fails loudly, and the askpass dir is still wiped
before = set(os.listdir(tempfile.gettempdir()))
t2 = remotefs.Target("ssh", host="127.0.0.1", user="sandbox", port=str(PORT), password="wrong")
try:
    remotefs.run(t2, "true", timeout=20)
    chk("wrong password raises", False)
except remotefs.RemoteError:
    chk("wrong password raises", True)
after = set(os.listdir(tempfile.gettempdir()))
chk("failed run leaves no askpass dir behind", not any("zcode-askpass" in x for x in after - before), str([x for x in after if "zcode-askpass" in x]))

# key auth still BatchMode
t3 = remotefs.Target("ssh", host="127.0.0.1", user="sandbox", port=str(PORT), key=KEY)
chk("key target keeps BatchMode", "BatchMode=yes" in t3.argv("true"))
out = remotefs.run(t3, "echo key-ok").decode()
chk("remotefs run with key reaches the server", "key-ok" in out, out[:80])

# ssh-agent auth (no key on the target)
agent = subprocess.run(["ssh-agent", "-s"], capture_output=True, text=True).stdout
for kv in agent.split(";"):
    if "=" in kv:
        k, v = kv.strip().split("=", 1)
        if k in ("SSH_AUTH_SOCK", "SSH_AGENT_PID"):
            os.environ[k] = v
subprocess.run(["ssh-add", KEY], env=dict(os.environ), capture_output=True, check=True)
t4 = remotefs.Target("ssh", host="127.0.0.1", user="sandbox", port=str(PORT))
out = remotefs.run(t4, "echo agent-ok").decode()
chk("remotefs run via ssh-agent reaches the server", "agent-ok" in out, out[:80])
subprocess.run(["ssh-agent", "-k"], env=dict(os.environ), capture_output=True)
os.environ.pop("SSH_AUTH_SOCK", None)

# scp argv: password drops BatchMode, env_extra path exists
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode.panels import SSHPanel
p = SSHPanel()
p.f_user.setText("sandbox"); p.f_host.setText("127.0.0.1"); p.f_port.setValue(PORT)
a = p._scp_argv("l", "r")
chk("scp argv BatchMode without password", "BatchMode=yes" in a)
p._scp_password = "x"
a = p._scp_argv("l", "r")
chk("scp argv drops BatchMode with password", "BatchMode=yes" not in a, str(a))
chk("scp password button exists", p.scp_pw_btn.text().startswith("Password"))
p.setParent(None); p.deleteLater(); app.processEvents()

try:
    lines = open(KH).read().splitlines()
    open(KH, "w").write("\n".join(l for l in lines if l != KHLINE) + "\n")
except OSError:
    pass
print("FAILS:", len(fails), fails)
sys.exit(1 if fails else 0)
