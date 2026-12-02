#!/usr/bin/env python3
# Z Code - DevOps IDE. Backend server (Python 3 stdlib only).
# Local-only: binds 127.0.0.1, rejects non-localhost Host headers.

import base64
import hashlib
import http.server
import json
import mimetypes
import os
import pty
import select
import shlex
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import webbrowser

VERSION = "1.0.0"
APP_NAME = "Z Code"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
CONFIG_DIR = os.path.expanduser("~/.config/z-code")
STATE_FILE = os.path.join(CONFIG_DIR, "state.json")
SSH_FILE = os.path.join(CONFIG_DIR, "ssh.json")

os.makedirs(CONFIG_DIR, exist_ok=True)

ALLOWED_EXEC = {
    "docker", "docker-compose", "kubectl", "git", "ping", "ping6", "traceroute",
    "ss", "ip", "host", "dig", "nslookup", "aws", "helm", "terraform",
    "ansible", "nginx", "jq", "crontab", "curl", "ssh", "scp", "sftp",
    "python3", "bash", "systemctl", "lsb_release", "uname", "free", "df",
    "whoami", "hostname", "openssl", "htpasswd",
}
WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def json_bytes(obj):
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")


def read_state():
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def write_state(st):
    try:
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def is_text_bytes(data):
    if b"\x00" in data[:8192]:
        return False
    return True


def git_branch_for(path):
    try:
        d = path if os.path.isdir(path) else os.path.dirname(path)
        out = subprocess.run(
            ["git", "-C", d, "rev-parse", "--abbrev-ref", "HEAD"],
            capture_output=True, text=True, timeout=4)
        if out.returncode == 0:
            return out.stdout.strip()
    except Exception:
        pass
    return ""


def tool_available(name):
    return shutil.which(name) is not None


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "ZCode/" + VERSION
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    # ---------- helpers ----------
    def _host_ok(self):
        host = self.headers.get("Host", "").split(":")[0]
        return host in ("127.0.0.1", "localhost", "::1")

    def _send(self, code, body=b"", ctype="application/json; charset=utf-8", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json_bytes(obj))

    def _err(self, msg, code=400):
        self._json({"error": msg}, code)

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            n = 0
        raw = self.rfile.read(min(n, 64 * 1024 * 1024)) if n else b""
        try:
            return json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:
            return {}

    # ---------- static ----------
    def _serve_static(self, path):
        if path in ("/", "/index.html"):
            fpath = os.path.join(STATIC_DIR, "index.html")
        elif path.startswith("/static/"):
            rel = path[len("/static/"):]
            fpath = os.path.normpath(os.path.join(STATIC_DIR, rel))
            if not fpath.startswith(STATIC_DIR):
                return self._err("forbidden", 403)
        else:
            return self._err("not found", 404)
        if not os.path.isfile(fpath):
            return self._err("not found", 404)
        ctype = mimetypes.guess_type(fpath)[0] or "application/octet-stream"
        if fpath.endswith(".js"):
            ctype = "text/javascript; charset=utf-8"
        elif fpath.endswith(".css"):
            ctype = "text/css; charset=utf-8"
        elif fpath.endswith((".svg",)):
            ctype = "image/svg+xml"
        with open(fpath, "rb") as f:
            data = f.read()
        self._send(200, data, ctype)

    # ---------- API: filesystem ----------
    def _api_list(self, qs):
        path = qs.get("path", [os.path.expanduser("~")])[0]
        path = os.path.abspath(os.path.expanduser(path))
        show_hidden = qs.get("hidden", ["0"])[0] == "1"
        if not os.path.isdir(path):
            return self._err("not a directory: " + path)
        entries = []
        try:
            for name in sorted(os.listdir(path), key=lambda s: (not os.path.isdir(os.path.join(path, s)), s.lower())):
                if not show_hidden and name.startswith("."):
                    continue
                full = os.path.join(path, name)
                try:
                    st = os.lstat(full)
                    entries.append({
                        "name": name, "path": full,
                        "dir": os.path.isdir(full),
                        "size": st.st_size,
                        "mtime": int(st.st_mtime),
                    })
                except OSError:
                    continue
        except PermissionError:
            return self._err("permission denied: " + path)
        self._json({
            "path": path,
            "parent": os.path.dirname(path) if path != "/" else "/",
            "git_branch": git_branch_for(path),
            "entries": entries,
        })

    def _api_read(self, qs):
        path = qs.get("path", [""])[0]
        path = os.path.abspath(os.path.expanduser(path))
        if not os.path.isfile(path):
            return self._err("not a file: " + path)
        try:
            with open(path, "rb") as f:
                data = f.read(4 * 1024 * 1024)
        except PermissionError:
            return self._err("permission denied: " + path)
        truncated = os.path.getsize(path) > len(data)
        if not is_text_bytes(data):
            return self._json({"binary": True, "path": path,
                               "raw_url": "/api/raw?path=" + urllib.parse.quote(path)})
        self._json({
            "path": path,
            "content": data.decode("utf-8", errors="replace"),
            "truncated": truncated,
            "git_branch": git_branch_for(path),
            "mtime": int(os.path.getmtime(path)),
        })

    def _api_raw(self, qs):
        path = qs.get("path", [""])[0]
        path = os.path.abspath(os.path.expanduser(path))
        if not os.path.isfile(path):
            return self._err("not a file: " + path, 404)
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        try:
            with open(path, "rb") as f:
                data = f.read(200 * 1024 * 1024)
        except PermissionError:
            return self._err("permission denied", 403)
        self._send(200, data, ctype, {"Content-Disposition": "inline; filename*=UTF-8''" + urllib.parse.quote(os.path.basename(path))})

    def _api_save(self, b):
        path = os.path.abspath(os.path.expanduser(b.get("path", "")))
        content = b.get("content", "")
        if not path:
            return self._err("missing path")
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
        except PermissionError:
            return self._err("permission denied: " + path)
        except OSError as e:
            return self._err(str(e))
        self._json({"ok": True, "path": path, "mtime": int(os.path.getmtime(path))})

    def _api_mkdir(self, b):
        path = os.path.abspath(os.path.expanduser(b.get("path", "")))
        try:
            os.makedirs(path, exist_ok=False)
        except FileExistsError:
            return self._err("already exists")
        except OSError as e:
            return self._err(str(e))
        self._json({"ok": True, "path": path})

    def _api_touch(self, b):
        path = os.path.abspath(os.path.expanduser(b.get("path", "")))
        if os.path.exists(path):
            return self._err("already exists")
        try:
            with open(path, "w", encoding="utf-8"):
                pass
        except OSError as e:
            return self._err(str(e))
        self._json({"ok": True, "path": path})

    def _api_delete(self, b):
        path = os.path.abspath(os.path.expanduser(b.get("path", "")))
        try:
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
        except OSError as e:
            return self._err(str(e))
        self._json({"ok": True})

    def _api_rename(self, b):
        old = os.path.abspath(os.path.expanduser(b.get("path", "")))
        new_name = b.get("new_name", "").strip()
        if not new_name or "/" in new_name or new_name in (".", ".."):
            return self._err("bad name")
        new = os.path.join(os.path.dirname(old), new_name)
        try:
            os.rename(old, new)
        except OSError as e:
            return self._err(str(e))
        self._json({"ok": True, "path": new})

    # ---------- API: lint ----------
    def _api_lint(self, b):
        lang = b.get("lang", "")
        content = b.get("content", "")
        diags = []
        if lang == "shell":
            with tempfile.NamedTemporaryFile("w", suffix=".sh", delete=False) as f:
                f.write(content)
                tmp = f.name
            try:
                out = subprocess.run(["bash", "-n", tmp], capture_output=True, text=True, timeout=10)
                for line in out.stderr.splitlines():
                    # tmp.sh: line 4: syntax error near unexpected token `x'
                    parts = line.split(": line ", 1)
                    if len(parts) == 2:
                        lno, _, msg = parts[1].partition(": ")
                        try:
                            diags.append({"line": int(lno), "message": msg or parts[1], "severity": "error"})
                        except ValueError:
                            pass
            finally:
                os.unlink(tmp)
        elif lang == "python":
            with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
                f.write(content)
                tmp = f.name
            try:
                out = subprocess.run([sys.executable, "-m", "py_compile", tmp],
                                     capture_output=True, text=True, timeout=10)
                for line in out.stderr.splitlines():
                    line = line.strip()
                    if line.startswith('File "') and ", line " in line:
                        try:
                            lno = int(line.split(", line ", 1)[1].split('"')[0].split(",")[0])
                            diags.append({"line": lno, "message": "syntax error", "severity": "error"})
                        except ValueError:
                            pass
                    elif "Error:" in line and diags:
                        diags[-1]["message"] = line
            finally:
                try:
                    os.unlink(tmp)
                    cache = os.path.join(os.path.dirname(tmp), "__pycache__")
                    if os.path.isdir(cache):
                        shutil.rmtree(cache, ignore_errors=True)
                except OSError:
                    pass
        self._json({"diagnostics": diags})

    # ---------- API: exec (allowlisted tools) ----------
    def _api_exec(self, b):
        cmd = b.get("cmd", "")
        cwd = b.get("cwd") or os.path.expanduser("~")
        timeout = min(int(b.get("timeout", 25)), 120)
        try:
            argv = shlex.split(cmd)
        except ValueError as e:
            return self._err("bad command: " + str(e))
        if not argv:
            return self._err("empty command")
        prog = os.path.basename(argv[0])
        if prog not in ALLOWED_EXEC:
            return self._err("command not allowed in tools panel: " + prog +
                             ". Use the integrated terminal for anything else.")
        if not tool_available(prog):
            return self._json({"ok": False, "missing": True, "stdout": "", "stderr":
                               prog + " is not installed on this machine.", "code": 127})
        try:
            out = subprocess.run(argv, capture_output=True, text=True, timeout=timeout,
                                 cwd=cwd if os.path.isdir(cwd) else None)
            self._json({"ok": out.returncode == 0, "stdout": out.stdout[-200000:],
                        "stderr": out.stderr[-50000:], "code": out.returncode})
        except subprocess.TimeoutExpired:
            self._json({"ok": False, "stdout": "", "stderr": "timed out after %ds" % timeout, "code": 124})
        except OSError as e:
            self._err(str(e))

    # ---------- API: hosts file ----------
    def _api_hosts_read(self):
        try:
            with open("/etc/hosts", "r", encoding="utf-8", errors="replace") as f:
                self._json({"content": f.read(), "writable": os.access("/etc/hosts", os.W_OK)})
        except OSError as e:
            self._err(str(e))

    def _api_hosts_save(self, b):
        try:
            with open("/etc/hosts", "w", encoding="utf-8") as f:
                f.write(b.get("content", ""))
            self._json({"ok": True})
        except PermissionError:
            self._err("needs root. Run: sudo z-code, or edit in terminal with sudo.", 403)
        except OSError as e:
            self._err(str(e))

    # ---------- API: ssh ----------
    def _ssh_conns(self):
        try:
            with open(SSH_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []

    def _save_ssh_conns(self, conns):
        with open(SSH_FILE, "w", encoding="utf-8") as f:
            json.dump(conns, f, ensure_ascii=False, indent=1)

    def _api_ssh_conns_get(self):
        self._json({"connections": self._ssh_conns()})

    def _api_ssh_conns_save(self, b):
        conns = b.get("connections", [])
        clean = []
        for c in conns:
            clean.append({
                "name": str(c.get("name", ""))[:80],
                "user": str(c.get("user", ""))[:80],
                "host": str(c.get("host", ""))[:200],
                "port": int(c.get("port", 22) or 22),
            })
        self._save_ssh_conns(clean)
        self._json({"ok": True})

    def _api_ssh(self, b):
        user = b.get("user", "")
        host = b.get("host", "")
        port = int(b.get("port", 22) or 22)
        action = b.get("action", "ls")
        path = b.get("path", ".")
        if not host:
            return self._err("missing host")
        target = (user + "@" + host) if user else host
        if action == "ls":
            remote = "ls -la --time-style=long-iso " + shlex.quote(path)
        elif action == "read":
            remote = "cat -- " + shlex.quote(path)
        elif action == "write":
            remote = "cat > " + shlex.quote(path)
        else:
            return self._err("bad action")
        argv = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8",
                "-o", "StrictHostKeyChecking=accept-new", "-p", str(port), target, remote]
        stdin_data = b.get("content") if action == "write" else None
        try:
            out = subprocess.run(argv, input=stdin_data, capture_output=True,
                                 text=True, timeout=30)
            self._json({"ok": out.returncode == 0, "stdout": out.stdout[-500000:],
                        "stderr": out.stderr[-20000:], "code": out.returncode})
        except subprocess.TimeoutExpired:
            self._json({"ok": False, "stderr": "ssh timed out", "code": 124})
        except FileNotFoundError:
            self._err("ssh client not installed", 500)

    # ---------- API: state ----------
    def _api_state_get(self):
        self._json({"state": read_state(), "version": VERSION})

    def _api_state_save(self, b):
        write_state(b.get("state", {}))
        self._json({"ok": True})

    def _api_info(self):
        self._json({
            "version": VERSION, "app": APP_NAME, "home": os.path.expanduser("~"),
            "tools": {t: tool_available(t) for t in
                      ["docker", "docker-compose", "kubectl", "git", "aws", "helm",
                       "terraform", "ansible", "ssh", "nginx", "jq", "python3", "node", "rustc"]},
            "python": sys.version.split()[0],
        })

    # ---------- WebSocket terminal ----------
    def _ws_accept(self):
        key = self.headers.get("Sec-WebSocket-Key", "")
        accept = base64.b64encode(hashlib.sha1((key + WS_GUID).encode()).digest()).decode()
        self.send_response(101, "Switching Protocols")
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", accept)
        self.end_headers()

    def _recv_exact(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.connection.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("closed")
            buf += chunk
        return buf

    def _ws_recv(self):
        hdr = self._recv_exact(2)
        b1, b2 = hdr[0], hdr[1]
        opcode = b1 & 0x0F
        masked = b2 & 0x80
        ln = b2 & 0x7F
        if ln == 126:
            ln = struct.unpack(">H", self._recv_exact(2))[0]
        elif ln == 127:
            ln = struct.unpack(">Q", self._recv_exact(8))[0]
        if ln > 4 * 1024 * 1024:
            raise ConnectionError("frame too big")
        mask = self._recv_exact(4) if masked else None
        data = self._recv_exact(ln) if ln else b""
        if mask:
            data = bytes(c ^ mask[i % 4] for i, c in enumerate(data))
        return opcode, data

    def _ws_send(self, data, opcode=1):
        ln = len(data)
        if ln < 126:
            hdr = struct.pack("!BB", 0x80 | opcode, ln)
        elif ln < 65536:
            hdr = struct.pack("!BBH", 0x80 | opcode, 126, ln)
        else:
            hdr = struct.pack("!BBQ", 0x80 | opcode, 127, ln)
        self.connection.sendall(hdr + data)

    def _handle_terminal_ws(self):
        self._ws_accept()
        self.close_connection = True
        home = os.path.expanduser("~")
        pid, fd = pty.fork()
        if pid == 0:
            try:
                os.chdir(home)
                env = dict(os.environ)
                env["TERM"] = "xterm-256color"
                env["COLORTERM"] = "truecolor"
                os.execvpe("bash", ["bash", "-i"], env)
            except Exception:
                os._exit(1)
        send_lock = threading.Lock()
        alive = {"v": True}

        def reader():
            try:
                while alive["v"]:
                    r, _, _ = select.select([fd], [], [], 0.5)
                    if fd in r:
                        try:
                            data = os.read(fd, 65536)
                        except OSError:
                            break
                        if not data:
                            break
                        msg = json_bytes({"type": "out", "data": data.decode("utf-8", errors="replace")})
                        with send_lock:
                            self._ws_send(msg)
            except Exception:
                pass
            finally:
                alive["v"] = False

        t = threading.Thread(target=reader, daemon=True)
        t.start()
        try:
            while alive["v"]:
                opcode, data = self._ws_recv()
                if opcode == 8:
                    break
                if opcode == 9:
                    with send_lock:
                        self._ws_send(data, opcode=10)
                    continue
                if opcode not in (1, 2):
                    continue
                try:
                    msg = json.loads(data.decode("utf-8"))
                except Exception:
                    continue
                if msg.get("type") == "in":
                    try:
                        os.write(fd, msg.get("data", "").encode("utf-8", errors="replace"))
                    except OSError:
                        break
                elif msg.get("type") == "resize":
                    try:
                        rows = int(msg.get("rows", 24))
                        cols = int(msg.get("cols", 80))
                        fcntl_like = struct.pack("HHHH", rows, cols, 0, 0)
                        import fcntl
                        import termios
                        fcntl.ioctl(fd, termios.TIOCSWINSZ, fcntl_like)
                    except Exception:
                        pass
        except Exception:
            pass
        finally:
            alive["v"] = False
            try:
                os.kill(pid, signal.SIGHUP)
            except Exception:
                pass
            try:
                os.close(fd)
            except Exception:
                pass

    # ---------- routing ----------
    def do_GET(self):
        if not self._host_ok():
            return self._err("forbidden", 403)
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        if path == "/ws/term":
            return self._handle_terminal_ws()
        if path == "/api/list":
            return self._api_list(qs)
        if path == "/api/read":
            return self._api_read(qs)
        if path == "/api/raw":
            return self._api_raw(qs)
        if path == "/api/info":
            return self._api_info()
        if path == "/api/state":
            return self._api_state_get()
        if path == "/api/hosts":
            return self._api_hosts_read()
        if path == "/api/ssh_conns":
            return self._api_ssh_conns_get()
        return self._serve_static(path)

    def do_POST(self):
        if not self._host_ok():
            return self._err("forbidden", 403)
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        b = self._body()
        if path == "/api/save":
            return self._api_save(b)
        if path == "/api/mkdir":
            return self._api_mkdir(b)
        if path == "/api/touch":
            return self._api_touch(b)
        if path == "/api/delete":
            return self._api_delete(b)
        if path == "/api/rename":
            return self._api_rename(b)
        if path == "/api/lint":
            return self._api_lint(b)
        if path == "/api/exec":
            return self._api_exec(b)
        if path == "/api/hosts":
            return self._api_hosts_save(b)
        if path == "/api/ssh":
            return self._api_ssh(b)
        if path == "/api/ssh_conns":
            return self._api_ssh_conns_save(b)
        if path == "/api/state":
            return self._api_state_save(b)
        return self._err("not found", 404)


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def pick_port(start=8780, end=8799):
    for p in range(start, end + 1):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind(("127.0.0.1", p))
            s.close()
            return p
        except OSError:
            s.close()
    return None


def main():
    port = pick_port()
    if port is None:
        print("no free port 8780-8799", file=sys.stderr)
        sys.exit(1)
    srv = Server(("127.0.0.1", port), Handler)
    url = "http://127.0.0.1:%d/" % port
    print("%s %s running at %s" % (APP_NAME, VERSION, url))
    has_display = bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    if "--no-browser" not in sys.argv and has_display:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
