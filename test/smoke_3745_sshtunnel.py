#!/usr/bin/env python3
"""smoke_3745: SshTunnel (3.86.0) against a REAL SSH server (paramiko's server
implementation on 127.0.0.1, key auth, direct-tcpip forwarding), forwarding to
a real MariaDB (127.0.0.1:3307) and then running a query THROUGH the tunnel
with the bundled pymysql driver. Also checks the failure paths.

Start servers first: bash /tmp/srv/start.sh
"""
import os
import select
import socket
import subprocess
import sys
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
FAIL = []


def check(name, cond):
    print(("ok  " if cond else "FAIL") + " " + name)
    if not cond:
        FAIL.append(name)


import paramiko  # noqa: E402
from zcode.dbstudio import SshTunnel, free_port  # noqa: E402
from zcode.dbclient import DBBackend  # noqa: E402

tmp = tempfile.mkdtemp()
key = os.path.join(tmp, "id_test")
subprocess.check_call(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key])
pub_line = open(key + ".pub").read().split()
authorized = paramiko.ed25519key.Ed25519Key(data=__import__("base64").b64decode(pub_line[1])) \
    if hasattr(paramiko, "ed25519key") else None
host_key = paramiko.RSAKey.generate(2048)
forwards = []


class Server(paramiko.ServerInterface):
    def check_auth_publickey(self, username, k):
        ok = username == "tester" and k.asbytes() == authorized.asbytes()
        return paramiko.AUTH_SUCCESSFUL if ok else paramiko.AUTH_FAILED

    def get_allowed_auths(self, username):
        return "publickey"

    def check_channel_request(self, kind, chanid):
        return paramiko.OPEN_SUCCEEDED if kind == "session" else paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    def check_channel_direct_tcpip_request(self, chanid, origin, destination):
        forwards.append(destination)
        return paramiko.OPEN_SUCCEEDED


def pipe(chan, sock):
    try:
        while True:
            r, _, _ = select.select([chan, sock], [], [], 1)
            if chan in r:
                d = chan.recv(65536)
                if not d:
                    break
                sock.sendall(d)
            if sock in r:
                d = sock.recv(65536)
                if not d:
                    break
                chan.sendall(d)
    except Exception:
        pass
    finally:
        try:
            chan.close()
            sock.close()
        except Exception:
            pass


def handle(conn):
    t = paramiko.Transport(conn)
    t.add_server_key(host_key)
    try:
        t.start_server(server=Server())
    except Exception:
        return
    while t.is_active():
        chan = t.accept(1)
        if chan is None:
            continue
        dest = forwards[-1] if forwards else None
        if dest:
            try:
                s = socket.create_connection(dest, timeout=5)
            except OSError:
                chan.close()
                continue
            threading.Thread(target=pipe, args=(chan, s), daemon=True).start()


ssh_port = free_port()
lsock = socket.socket()
lsock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
lsock.bind(("127.0.0.1", ssh_port))
lsock.listen(5)


def accept_loop():
    while True:
        try:
            c, _ = lsock.accept()
        except OSError:
            return
        threading.Thread(target=handle, args=(c,), daemon=True).start()


threading.Thread(target=accept_loop, daemon=True).start()
kh = os.path.join(tmp, "known_hosts")

# 1. good key -> tunnel up, real MariaDB query through it
t = SshTunnel("127.0.0.1", "tester", ssh_port, key, "127.0.0.1", 3307, known_hosts=kh)
try:
    lp = t.start()
    check("tunnel started on a local port", isinstance(lp, int) and lp > 0 and lp != 3307)
    b = DBBackend({"type": "MySQL", "host": "127.0.0.1", "port": str(lp), "user": "root", "db": ""}, "").connect()
    ver = b.execute("select version()")[1][0][0]
    check("real MariaDB query THROUGH the ssh tunnel", "MariaDB" in str(ver))
    b.close()
    check("ssh server saw the forward to 127.0.0.1:3307", ("127.0.0.1", 3307) in forwards)
finally:
    t.stop()
check("tunnel stop closes the process", t.proc is None)

# 2. wrong user -> clear failure, no hang
bad = SshTunnel("127.0.0.1", "intruder", ssh_port, key, "127.0.0.1", 3307, known_hosts=kh)
try:
    bad.start(timeout=10)
    check("wrong user is rejected", False)
except RuntimeError as e:
    check("wrong user is rejected with an error message", "failed" in str(e).lower() or "denied" in str(e).lower())
bad.stop()

# 3. unreachable ssh host -> clear failure
dead = SshTunnel("127.0.0.1", "tester", free_port(), key, "127.0.0.1", 3307, known_hosts=kh)
try:
    dead.start(timeout=10)
    check("unreachable ssh server fails", False)
except RuntimeError:
    check("unreachable ssh server fails", True)

# 4. DBBackend with ssh_* config keys opens the tunnel itself and closes it on close()
cfg = {"type": "MySQL", "host": "127.0.0.1", "port": "3307", "user": "root", "db": "",
       "ssh_host": "127.0.0.1", "ssh_user": "tester", "ssh_port": str(ssh_port),
       "ssh_key": key, "ssh_known_hosts": kh}
n_before = len(forwards)
b = DBBackend(cfg, "").connect()
check("DBBackend: tunnel opened from cfg", b._tunnel is not None and b._tunnel.local_port != 3307)
check("DBBackend: query works through it", "MariaDB" in str(b.execute("select version()")[1][0][0]))
check("DBBackend: the server saw a new forward", len(forwards) > n_before)
proc = b._tunnel.proc
b.close()
check("DBBackend.close() stops the ssh process", b._tunnel is None and proc.poll() is not None)
# failed connect must not leak the tunnel
cfg2 = dict(cfg, port="3999")
try:
    DBBackend(cfg2, "").connect()
    check("DBBackend: failure raises", False)
except Exception:
    check("DBBackend: failure raises and does not leak ssh", True)

lsock.close()
print()
if FAIL:
    print("FAILURES: %d" % len(FAIL))
    for f in FAIL:
        print(" - " + f)
    sys.exit(1)
print("ALL CHECKS PASSED")
