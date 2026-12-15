"""FTP / FTPS backend for the zterminal file manager - Developed by Eng. Zeyad Hossam.
Same interface as SFTPBackend, built on the standard library ftplib.

- plain FTP, or explicit FTPS (AUTH TLS) with tls=True
- passive mode by default (the server's advertised PASV address is NOT
  trusted, the control-connection address is used, so a server behind
  NAT/VM that advertises its private IP still works); automatic retry in
  active mode when the passive data connection cannot be opened
- MLSD listing with automatic fallback to LIST -a / LIST (hidden files
  shown, unix and DOS/IIS listing formats parsed)
- every failure raises BackendError with a readable message: the UI shows
  it, it never turns into a silent empty listing
"""
import ftplib
import os
import posixpath
import re
import socket
import ssl
import tempfile
import time

try:
    from sftp_backend import SFTPBackend, BackendError
except Exception:  # pragma: no cover
    SFTPBackend = None

    class BackendError(Exception):
        pass


_DOS_RE = re.compile(
    r"^(\d\d)-(\d\d)-(\d\d\d?\d?)\s+(\d\d?):(\d\d)\s*([AP]M)?\s+"
    r"(<DIR>|\d+)\s+(.+)$")


def _human(e):
    if isinstance(e, ftplib.error_perm):
        return "server refused: %s" % e
    if isinstance(e, ftplib.error_temp):
        return "server busy/temporary error: %s" % e
    if isinstance(e, (socket.timeout, TimeoutError)):
        return ("timed out - wrong host/port, firewall, or the passive data "
                "connection is blocked")
    if isinstance(e, ssl.SSLError):
        return "TLS error: %s" % e
    if isinstance(e, ConnectionRefusedError):
        return "connection refused - nothing listening on that host:port"
    if isinstance(e, socket.gaierror):
        return "cannot resolve the host name"
    if isinstance(e, EOFError):
        return "connection closed by the server"
    return "%s: %s" % (type(e).__name__, e)


class _ReuseTLS(ftplib.FTP_TLS):
    """FTP_TLS whose data connections resume the control connection's TLS
    session. Many servers (Rebex, vsftpd with require_ssl_reuse=YES,
    FileZilla Server) refuse data channels otherwise: "425 TLS session
    resumption required"."""
    def ntransfercmd(self, cmd, rest=None):
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if self._prot_p:
            conn = self.context.wrap_socket(
                conn, server_hostname=self.host, session=self.sock.session)
        return conn, size


class _ImplicitTLS(_ReuseTLS):
    """Implicit FTPS: the whole control connection is TLS from the first
    byte, so the socket is wrapped before the welcome banner is read
    (plain FTP.connect would wait forever for a cleartext banner)."""
    def connect(self, host='', port=0, timeout=-999, source_address=None):
        if host:
            self.host = host
        if port > 0:
            self.port = port
        if timeout != -999:
            self.timeout = timeout
        if self.timeout is not None and not self.timeout:
            raise ValueError('Non-blocking socket (timeout=0) is not supported')
        self.sock = socket.create_connection((self.host, self.port),
                                             self.timeout, source_address)
        self.af = self.sock.family
        self.sock = self.context.wrap_socket(self.sock,
                                             server_hostname=self.host)
        self.file = self.sock.makefile('r', encoding=self.encoding)
        self.welcome = self.getresp()
        return self.welcome


class FTPBackend:
    kind = "ftp"

    def __init__(self, host, port=None, user="", password="", tls=False,
                 passive=True, factory=None, implicit=False):
        if "@" in host and not user:
            user, host = host.rsplit("@", 1)
        self.host = host
        self.implicit = implicit
        self.port = int(port or (990 if implicit else 21))
        self.user = user or "anonymous"
        self.password = password if user else (password or "anonymous@")
        self.tls = tls or implicit
        self.passive = passive
        self.factory = factory
        self.ftp = None
        self.home = "/"
        self.used_mlsd = None

    # ---------- connection ----------
    def _connect(self):
        try:
            if self.factory:
                f = self.factory()
            elif self.tls:
                ctx = ssl.create_default_context()
                # most home/VM servers use self-signed certs; encryption is
                # kept, certificate identity is not enforced (like FileZilla
                # after "trust this certificate")
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                cls = _ImplicitTLS if self.implicit else _ReuseTLS
                f = cls(context=ctx, timeout=20)
            else:
                f = ftplib.FTP(timeout=20)
            f.encoding = "utf-8"
            f.connect(self.host, self.port)
            f.login(self.user, self.password)
            if self.tls:
                f.prot_p()
            f.set_pasv(self.passive)
            try:
                self.home = f.pwd() or "/"
            except Exception:
                self.home = "/"
        except BackendError:
            raise
        except Exception as e:
            raise BackendError("FTP%s%s %s:%s - %s" % (
                "S" if self.tls else "",
                " (implicit)" if self.implicit else "",
                self.host, self.port, _human(e)))
        self.ftp = f
        return f

    def _conn(self):
        if self.ftp is not None:
            try:
                self.ftp.voidcmd("NOOP")
                return self.ftp
            except Exception:
                try:
                    self.ftp.close()
                except Exception:
                    pass
                self.ftp = None
        return self._connect()

    def check(self):
        """Connect + log in + list the home dir. Raises BackendError."""
        self._conn()
        self.ls(".")
        return True

    def _abs(self, p):
        if not p or p == ".":
            return self.home
        if p.startswith("/"):
            return posixpath.normpath(p)
        return posixpath.normpath(posixpath.join(self.home, p))

    def _data(self, fn):
        """Run fn(ftp); if the passive data connection fails, retry once in
        active mode (and the other way round)."""
        f = self._conn()
        try:
            return fn(f)
        except (socket.timeout, OSError, EOFError) as e:
            f.set_pasv(not self.passive)
            try:
                r = fn(f)
                self.passive = not self.passive   # remember what worked
                return r
            except Exception:
                f.set_pasv(self.passive)
                raise BackendError("data connection failed: %s" % _human(e))

    # ---------- listing ----------
    def ls(self, path):
        path = self._abs(path)
        rows = None
        try:
            rows = self._data(lambda f: self._mlsd(f, path))
            self.used_mlsd = True
        except BackendError:
            raise
        except ftplib.error_perm:
            rows = None   # MLSD unsupported/refused: try LIST
        except Exception as e:
            raise BackendError("cannot list %s: %s" % (path, _human(e)))
        if rows is None:
            self.used_mlsd = False
            try:
                rows = self._data(lambda f: self._list(f, path))
            except BackendError:
                raise
            except Exception as e:
                raise BackendError("cannot list %s: %s" % (path, _human(e)))
        return sorted(rows, key=lambda r: (not r[1], r[0].lower()))

    @staticmethod
    def _mlsd(f, path):
        rows = []
        for name, facts in f.mlsd(path, facts=["type", "size", "modify"]):
            t = facts.get("type", "").lower()
            if t in ("cdir", "pdir") or name in (".", ".."):
                continue
            is_dir = t == "dir"
            try:
                size = int(facts.get("size", 0))
            except ValueError:
                size = 0
            mt = 0
            m = facts.get("modify", "")
            try:
                mt = int(time.mktime(time.strptime(m[:14], "%Y%m%d%H%M%S"))) \
                    - time.timezone
            except (ValueError, OverflowError):
                mt = 0
            rows.append((name, is_dir, 0 if is_dir else size, mt))
        return rows

    @classmethod
    def _list(cls, f, path):
        lines = []
        try:
            f.retrlines("LIST -a " + path, lines.append)
        except ftplib.error_perm:
            lines = []
            f.retrlines("LIST " + path, lines.append)
        rows = []
        for ln in lines:
            r = cls._parse_line(ln)
            if r:
                rows.append(r)
        return rows

    @classmethod
    def _parse_line(cls, ln):
        m = _DOS_RE.match(ln.strip())
        if m:
            name = m.group(8)
            is_dir = m.group(7) == "<DIR>"
            size = 0 if is_dir else int(m.group(7))
            return (name, is_dir, size, 0) if name not in (".", "..") else None
        if SFTPBackend is None:
            return None
        r = SFTPBackend._parse_ls_line(ln)
        if r and " -> " in r[0]:
            r = (r[0].split(" -> ")[0],) + tuple(r[1:])
        return r

    # ---------- file operations ----------
    def read_head(self, path, limit=8000):
        path = self._abs(path)
        buf = bytearray()

        def run(f):
            buf.clear()
            f.voidcmd("TYPE I")   # binary: no CRLF mangling
            conn = f.transfercmd("RETR " + path)
            try:
                while len(buf) < limit:
                    d = conn.recv(limit - len(buf))
                    if not d:
                        break
                    buf.extend(d)
            finally:
                conn.close()
            try:
                f.voidresp()
            except Exception:
                pass
        try:
            self._data(run)
        except BackendError:
            raise
        except Exception as e:
            raise BackendError("cannot read %s: %s" % (path, _human(e)))
        return bytes(buf[:limit])

    def _cmd(self, what, fn):
        try:
            return fn(self._conn())
        except BackendError:
            raise
        except Exception as e:
            raise BackendError("%s failed: %s" % (what, _human(e)))

    def mkdir(self, path):
        p = self._abs(path)
        self._cmd("mkdir", lambda f: f.mkd(p))

    def touch(self, path):
        p = self._abs(path)
        import io
        self._data(lambda f: f.storbinary("STOR " + p, io.BytesIO(b"")))

    def rm(self, path, is_dir):
        p = self._abs(path)
        if is_dir:
            self._cmd("rmdir", lambda f: f.rmd(p))
        else:
            self._cmd("delete", lambda f: f.delete(p))

    def rename(self, old, new):
        o, n = self._abs(old), self._abs(new)
        self._cmd("rename", lambda f: f.rename(o, n))

    def put(self, local, remote, callback=None):
        r = self._abs(remote)

        def run(f):
            with open(local, "rb") as fh:
                f.storbinary("STOR " + r, fh, callback=callback)
        try:
            self._data(run)
        except BackendError:
            raise
        except Exception as e:
            raise BackendError("upload failed: %s" % _human(e))

    def get(self, remote, local, callback=None):
        r = self._abs(remote)

        def run(f):
            with open(local, "wb") as fh:
                def _cb(block):
                    fh.write(block)
                    if callback:
                        callback(block)
                f.retrbinary("RETR " + r, _cb)
        try:
            self._data(run)
        except BackendError:
            raise
        except Exception as e:
            raise BackendError("download failed: %s" % _human(e))

    def size(self, path):
        try:
            return self._conn().size(self._abs(path))
        except Exception:
            return None

    def chmod(self, path, mode):
        p = self._abs(path)
        try:
            f = self._conn()
            f.voidcmd("SITE CHMOD %o %s" % (mode, p))
            return ""
        except Exception as e:
            return "Couldn't chmod: %s" % _human(e)

    def stat_mode(self, path):
        p = self._abs(path)
        parent, base = posixpath.split(p.rstrip("/") or "/")
        try:
            def run(f):
                return list(f.mlsd(parent or "/", facts=["unix.mode", "type"]))
            for name, facts in self._data(run):
                if name == base and facts.get("unix.mode"):
                    return int(facts["unix.mode"], 8)
        except Exception:
            pass
        return None
