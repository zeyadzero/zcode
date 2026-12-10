"""Row 26: a real SSH round trip, not just the argv.

A real SSH server (paramiko) listens on 127.0.0.1, the app's own remotefs.run()
talks to it through the stock OpenSSH client with a key, and a command comes
back with its output. This is the point the argv test could not cover.
"""
import os, sys, socket, threading, subprocess, tempfile, time
home = tempfile.mkdtemp(prefix="zc_4056_"); os.environ["HOME"] = home
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import paramiko
from zcode import remotefs

D = tempfile.mkdtemp(prefix="ssh-")
HOST_KEY = os.path.join(D, "host_key"); CLIENT_KEY = os.path.join(D, "client_key")
for k in (HOST_KEY, CLIENT_KEY):
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-f", k, "-N", ""], check=True)
AUTH = open(CLIENT_KEY + ".pub").read().split()[1]

bad = 0
def ck(ok, what, detail=""):
    global bad
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok: bad += 1

class Srv(paramiko.ServerInterface):
    def check_auth_publickey(self, username, key):
        return paramiko.AUTH_SUCCESSFUL if key.get_base64() == AUTH else paramiko.AUTH_FAILED
    def get_allowed_auths(self, username):
        return "publickey"
    def check_channel_request(self, kind, chanid):
        return paramiko.OPEN_SUCCEEDED if kind == "session" else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED
    def check_channel_exec_request(self, channel, command):
        out = subprocess.run(["/bin/sh", "-c", command.decode()], capture_output=True, text=True)
        channel.send(out.stdout.encode())
        channel.send_stderr(out.stderr.encode())
        channel.send_exit_status(out.returncode)
        channel.close()
        return True

sock = socket.socket(); sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
sock.bind(("127.0.0.1", 0)); sock.listen(8)
PORT = sock.getsockname()[1]
key = paramiko.RSAKey.generate(2048) if False else paramiko.Ed25519Key(filename=HOST_KEY)
STOP = threading.Event()

def serve():
    while not STOP.is_set():
        try:
            c, _ = sock.accept()
        except OSError:
            return
        try:
            t = paramiko.Transport(c); t.add_server_key(key); t.start_server(server=Srv())
        except Exception:
            pass

th = threading.Thread(target=serve, daemon=True); th.start()
time.sleep(0.3)
print("SERVER on 127.0.0.1:%d" % PORT)

t = remotefs.Target("ssh", host="127.0.0.1", user=os.environ.get("USER", "sandbox"),
                    port=str(PORT), key=CLIENT_KEY)
try:
    out = remotefs.run(t, "echo from-the-server").decode()
    ck("from-the-server" in out, "a command runs on the server and its output comes back", repr(out)[:80])
except Exception as e:
    ck(False, "a command runs on the server and its output comes back", "%s: %s" % (type(e).__name__, e))

try:
    out = remotefs.run(t, "printf 'a\\nb\\n' | wc -l").decode()
    ck(out.strip() == "2", "pipes and quoting survive the round trip", repr(out)[:60])
except Exception as e:
    ck(False, "pipes and quoting survive the round trip", str(e))

OTHER = os.path.join(D, "other_key")
subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-f", OTHER, "-N", ""], check=True)
try:
    remotefs.run(remotefs.Target("ssh", host="127.0.0.1", user="sandbox", port=str(PORT),
                                 key=OTHER), "echo x")
    ck(False, "a key the server does not know is refused, not silently accepted")
except Exception as e:
    ck(True, "a key the server does not know is refused, not silently accepted", str(e)[:60])

STOP.set(); sock.close()
print("%d checks, %d failed" % (3, bad))
sys.exit(1 if bad else 0)
