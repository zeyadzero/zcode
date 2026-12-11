"""A real SSH server on 127.0.0.1, for row 26.

Used by test/audit_i_ssh.py (the protocol round trip) and by the frame script
that photographs the app's remote panel against it. It is a real paramiko
server: real host key, real key auth, real password auth, real exec with the
client's stdin forwarded to the command, real interactive shell.

The only emulated part is `sudo` on the remote PATH, because a passwordless
root here would be a real privilege change on this machine:
  sudo="ok"        a sudo that runs what it is given, and leaves $HOME/.sudo_used
  sudo="password"  a sudo that refuses the way a password-protected one does
"""
import fcntl
import os
import pty
import socket
import struct
import termios
import subprocess
import tempfile
import threading
import time

import paramiko

PW = "zc-row-26-pw"
USER = "zcuser"

_KEYS = tempfile.mkdtemp(prefix="zc_ssh_keys_")
HOST_KEY = os.path.join(_KEYS, "host_key")
CLIENT_KEY = os.path.join(_KEYS, "client_key")
if not os.path.exists(CLIENT_KEY):
    for k in (HOST_KEY, CLIENT_KEY):
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-f", k, "-N", ""], check=True)
AUTH_KEY = open(CLIENT_KEY + ".pub").read().split()[1]

_BINS = {}
# The -S branch turns the tty's echo off while it reads, the way real sudo does,
# so the picture can answer one question: does echo-off travel through our pty?
SUDO_OK = """#!/usr/bin/env python3
import os, sys, termios
a = sys.argv[1:]
if a and a[0] == "-n":
    open(os.path.join(os.environ["HOME"], ".sudo_used"), "a").close()
    os.execvp(a[1], a[1:])
if a and a[0] == "-S":
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    new = termios.tcgetattr(fd)
    new[3] &= ~termios.ECHO
    try:
        termios.tcsetattr(fd, termios.TCSANOW, new)
        line = sys.stdin.readline().strip()
    finally:
        termios.tcsetattr(fd, termios.TCSANOW, old)
    print("SUDO_READ:" + line)
    sys.exit(0)
os.execvp(a[0], a)
"""
for _name, _body in (("ok", SUDO_OK),
                     ("password", "#!/bin/sh\necho 'sudo: a password is required' >&2\nexit 1\n")):
    _d = os.path.join(_KEYS, "bin_" + _name)
    os.makedirs(_d, exist_ok=True)
    with open(os.path.join(_d, "sudo"), "w") as _f:
        _f.write(_body)
    os.chmod(os.path.join(_d, "sudo"), 0o755)
    _BINS[_name] = _d

_HOSTKEY = paramiko.Ed25519Key(filename=HOST_KEY)
_STOP = threading.Event()


class _Srv(paramiko.ServerInterface):
    def __init__(self, root, bindir):
        self.root, self.bindir = root, bindir

    def check_auth_publickey(self, username, key):
        return paramiko.AUTH_SUCCESSFUL if key.get_base64() == AUTH_KEY else paramiko.AUTH_FAILED

    def check_auth_password(self, username, password):
        ok = username == USER and password == PW
        return paramiko.AUTH_SUCCESSFUL if ok else paramiko.AUTH_FAILED

    def get_allowed_auths(self, username):
        return "publickey,password"

    def check_channel_request(self, kind, chanid):
        if kind == "session":
            return paramiko.OPEN_SUCCEEDED
        return paramiko.OPEN_FAILED_ADMINISTRATIVELY_PROHIBITED

    def check_channel_pty_request(self, channel, term, width, height, px, py, modes):
        self.winsize = (height or 24, width or 80)
        return True

    def check_channel_shell_request(self, channel):
        threading.Thread(target=self._shell, args=(channel,), daemon=True).start()
        return True

    def _env(self):
        e = dict(os.environ)
        e["HOME"] = self.root
        e["PATH"] = self.bindir + ":" + os.environ.get("PATH", "/usr/bin:/bin")
        e["USER"] = USER
        e["LANG"] = "C.UTF-8"
        return e

    def _shell(self, channel):
        """A real pty, the way sshd gives one: without it the shell has no controlling
        terminal, and then `tty` says "not a tty", sudo cannot read a password, and
        Ctrl-C / Ctrl-Z never reach the running command."""
        channel.send(b"ZC_REMOTE_SHELL_READY\r\n")   # the far side is up: what the tab can wait for
        master, slave = pty.openpty()
        rows, cols = getattr(self, "winsize", (24, 80))
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))

        def become_session():
            os.setsid()
            fcntl.ioctl(0, termios.TIOCSCTTY, 0)   # the pty becomes the controlling terminal

        sh = subprocess.Popen(["/bin/sh", "-i"], stdin=slave, stdout=slave, stderr=slave,
                              cwd=self.root, env=self._env(), preexec_fn=become_session)
        os.close(slave)

        def pump():
            while True:
                try:
                    data = os.read(master, 4096)
                except OSError:
                    return
                if not data:
                    return
                try:
                    channel.sendall(data)
                except Exception:
                    return

        threading.Thread(target=pump, daemon=True).start()
        while True:
            data = channel.recv(4096)
            if not data:
                break
            try:
                os.write(master, data)
            except OSError:
                break
        try:
            os.close(master)
        except OSError:
            pass
        try:
            sh.wait(timeout=5)
        except Exception:
            sh.kill()
        channel.close()

    def check_channel_exec_request(self, channel, command):
        threading.Thread(target=self._exec, args=(channel, command), daemon=True).start()
        return True

    def _exec(self, channel, command):
        try:
            p = subprocess.Popen(["/bin/sh", "-c", command.decode()], cwd=self.root, env=self._env(),
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            out, err = [], []
            t1 = threading.Thread(target=lambda: out.append(p.stdout.read()), daemon=True)
            t2 = threading.Thread(target=lambda: err.append(p.stderr.read()), daemon=True)
            t1.start()
            t2.start()
            while True:                    # the client's stdin goes to the command, like sshd does
                data = channel.recv(65536)
                if not data:
                    break
                try:
                    p.stdin.write(data)
                    p.stdin.flush()
                except Exception:
                    break
            try:
                p.stdin.close()
            except Exception:
                pass
            p.wait(timeout=60)
            t1.join(5)
            t2.join(5)
            channel.sendall(out[0] if out else b"")
            if err and err[0]:
                channel.sendall_stderr(err[0])
            channel.send_exit_status(p.returncode)
        except Exception:
            try:
                channel.send_exit_status(1)
            except Exception:
                pass
        try:
            channel.shutdown_write()
        except Exception:
            pass
        time.sleep(0.05)
        channel.close()


def start(root=None, sudo="ok"):
    """Start a server. Returns (port, remote_home, client_key_path)."""
    root = root or tempfile.mkdtemp(prefix="zc_ssh_remote_")
    sock = socket.socket()
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 0))
    sock.listen(16)
    port = sock.getsockname()[1]

    def loop():
        while not _STOP.is_set():
            try:
                c, _ = sock.accept()
            except OSError:
                return
            try:
                t = paramiko.Transport(c)
                t.add_server_key(_HOSTKEY)
                t.start_server(server=_Srv(root, _BINS[sudo]))
            except Exception:
                pass

    threading.Thread(target=loop, daemon=True).start()
    time.sleep(0.2)
    return port, root, CLIENT_KEY


def stop():
    _STOP.set()
