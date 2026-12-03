"""SFTP backend for the zterminal file manager - Develop By Zeyad Hossam.
Uses the OpenSSH `sftp -b -` batch client, so the user's normal ssh config,
keys and agent apply, and a saved zterminal SSH profile works as-is."""
import os
import subprocess
import tempfile


class BackendError(Exception):
    """A readable failure the UI shows instead of an empty listing."""


_SFTP_ERR = ("connection closed", "connection refused", "connection timed out",
             "permission denied", "could not resolve", "no route to host",
             "host key verification failed", "received message too long",
             "ssh_exchange_identification", "kex_exchange_identification",
             "banner exchange", "couldn't", "can't ls", "no such file",
             "not a valid", "protocol error", "subsystem request failed",
             "connection reset", "network is unreachable", "too many authentication")


class SFTPBackend:
    kind = "sftp"

    def __init__(self, host, port, password=None, exec_fn=None):
        self.host = host
        self.port = str(port or "22")
        self.password = password or None
        self.exec_fn = exec_fn or self._real_exec

    def _askpass(self):
        """A 0700 askpass script echoing $ZT_SFTP_PASSWORD. sftp -b reads
        its batch from stdin, so a password prompt would eat the first
        batch line; with the batch in a temp file, stdin at /dev/null and
        SSH_ASKPASS_REQUIRE=force, the password comes from here."""
        d = os.path.join(os.path.expanduser("~"), ".config", "zterminal")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "sftp-askpass.sh")
        if not os.path.exists(p):
            with open(p, "w") as f:
                f.write('#!/bin/sh\nprintf "%s\\n" "$ZT_SFTP_PASSWORD"\n')
            os.chmod(p, 0o700)
        return p

    def _real_exec(self, batch):
        try:
            return self._real_exec2(batch)
        except subprocess.TimeoutExpired:
            raise BackendError(
                "SFTP %s:%s - timed out. The server did not answer like an "
                "SSH server (wrong port? an FTP server needs the FTP "
                "option, not SFTP) or the network is blocked." %
                (self.host, self.port))

    def _real_exec2(self, batch):
        if self.password:
            # no -b here: batch mode disables password authentication in
            # OpenSSH entirely. Plain stdin commands + SSH_ASKPASS let the
            # password through.
            #
            # 0.9.14 fixes for the "Permission denied / connection closed"
            # and the silent hang: an unknown host key used to be answered
            # by the askpass script (it always prints the password), which
            # ssh rejects and re-asks forever. accept-new answers it once and
            # still refuses a changed key. The auth list is forced to the
            # password methods so the user's keys cannot burn the attempts,
            # and one prompt only.
            env = dict(os.environ,
                       SSH_ASKPASS=self._askpass(),
                       SSH_ASKPASS_REQUIRE="force",
                       ZT_SFTP_PASSWORD=self.password,
                       DISPLAY=os.environ.get("DISPLAY", ":0"))
            p = subprocess.run(
                ["sftp", "-o", "ConnectTimeout=10",
                 "-o", "StrictHostKeyChecking=accept-new",
                 "-o", "PreferredAuthentications=password,keyboard-interactive",
                 "-o", "PubkeyAuthentication=no",
                 "-o", "NumberOfPasswordPrompts=1",
                 "-P", self.port, self.host],
                input=batch.encode(), capture_output=True,
                timeout=40, env=env)
        else:
            p = subprocess.run(["sftp", "-o", "ConnectTimeout=10", "-b", "-", "-P", self.port, self.host],
                               input=batch.encode(), capture_output=True,
                               timeout=40)
        return p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace")

    @staticmethod
    def explain(text):
        """0.9.14: pull the server's own reason out of sftp's output so the
        panel shows "Permission denied (password)" or "subsystem request
        failed" instead of a generic failure."""
        if not text:
            return ""
        low = text.lower()
        if "host key verification failed" in low:
            return ("the server's host key does not match the one saved - "
                    "remove the old entry from ~/.ssh/known_hosts if the "
                    "server really was reinstalled")
        if "permission denied" in low:
            for ln in text.splitlines():
                if "permission denied" in ln.lower():
                    return ln.strip()
            return "permission denied"
        if "subsystem request failed" in low:
            return ("logged in, but the server has no SFTP subsystem enabled "
                    "(sshd Subsystem sftp)")
        for ln in text.splitlines():
            if any(k in ln.lower() for k in _SFTP_ERR):
                return ln.strip()
        return ""

    @staticmethod
    def _q(p):
        return "'" + p.replace("'", "'\\''") + "'"

    _MONTHS = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
               "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}

    @classmethod
    def _parse_ls_line(cls, ln):
        """One `ls -la` line -> (name, is_dir, size, mtime_epoch) or None.
        sftp-server prints 'Mmm dd HH:MM' for recent files and 'Mmm dd
        YYYY' for older ones; both map to an epoch like os.stat gives."""
        parts = ln.split(None, 8)
        if len(parts) < 9 or not parts[0] or parts[0][0] not in "-dl":
            return None
        name = parts[8]
        if name in (".", ".."):
            return None
        try:
            size = int(parts[4])
        except ValueError:
            size = 0
        mt = 0
        # OpenSSH prints "Dec  3 02:04"; some servers print "03 Dec 02:04"
        mon = cls._MONTHS.get(parts[5])
        if mon:
            day_s, ts = parts[6], parts[7]
        else:
            mon = cls._MONTHS.get(parts[6])
            day_s, ts = parts[5], parts[7]
        try:
            day = int(day_s)
        except ValueError:
            mon = None
        if False:
            pass
        if mon:
            import time as _t
            if ":" in ts:   # recent: current year, hh:mm
                hh, mm = ts.split(":", 1)
                yr = _t.localtime().tm_year
                try:
                    mt = int(_t.mktime((yr, mon, day, int(hh), int(mm),
                                        0, 0, 0, -1)))
                except (ValueError, OverflowError):
                    mt = 0
                # sftp prints future mtimes (over ~1h ahead) as last year
                if mt and mt > _t.time() + 3600:
                    try:
                        mt = int(_t.mktime((yr - 1, mon, day, int(hh),
                                            int(mm), 0, 0, 0, -1)))
                    except (ValueError, OverflowError):
                        pass
            else:                  # older: year only, noon is close enough
                try:
                    mt = int(_t.mktime((int(ts), mon, day, 12, 0,
                                        0, 0, 0, -1)))
                except (ValueError, OverflowError):
                    mt = 0
        is_dir = parts[0][0] == "d"
        return (name, is_dir, 0 if is_dir else size, mt)

    def ls(self, path):
        """[(name, is_dir, size, mtime_epoch)] - real size and mtime, so
        the file manager's size/date columns and sorting work remotely
        exactly like locally."""
        out = self.exec_fn("ls -la %s\n" % self._q(path))
        rows = []
        for ln in out.splitlines():
            row = self._parse_ls_line(ln)
            if row:
                rows.append(row)
        if not rows:
            low = out.lower()
            if any(k in low for k in _SFTP_ERR):
                why = self.explain(out)
                msg = why or " ".join(
                    l.strip() for l in out.splitlines()
                    if l.strip() and not l.startswith("sftp>")
                    and not l.startswith("Connected to"))
                raise BackendError("SFTP %s:%s - %s%s" % (
                    self.host, self.port, msg[:400],
                    " (is this really an SSH/SFTP server? FTP servers "
                    "need the FTP option)" if self.port in ("21", "990")
                    or "message too long" in low or "banner" in low else ""))
        return sorted(rows, key=lambda r: (not r[1], r[0].lower()))

    def read_head(self, path, limit=8000):
        tmp = tempfile.mktemp(prefix="zterm-sftp-")
        self.exec_fn("get %s %s\n" % (self._q(path), self._q(tmp)))
        try:
            with open(tmp, "rb") as f:
                data = f.read(limit)
        except OSError:
            data = b""
        try:
            os.remove(tmp)
        except OSError:
            pass
        return data

    def mkdir(self, path):
        self.exec_fn("mkdir %s\n" % self._q(path))

    def touch(self, path):
        tmp = tempfile.mktemp(prefix="zterm-touch-")
        open(tmp, "a").close()
        self.put(tmp, path)
        os.remove(tmp)

    def rm(self, path, is_dir):
        cmd = "rmdir" if is_dir else "rm"
        self.exec_fn("%s %s\n" % (cmd, self._q(path)))

    def size(self, path):
        return None

    def chmod(self, path, mode):
        return self._real_exec("chmod %o %s\n" % (mode, self._q(path)))

    def stat_mode(self, path):
        """current permission bits of a remote path as an int, or None.
        (the sftp client has no ls -d, so list the parent and match)"""
        path = path.rstrip("/") or "/"
        parent, _, base = path.rpartition("/")
        out = self._real_exec("ls -la %s\n" % self._q(parent or "/"))
        for ln in out.splitlines():
            ln = ln.rstrip()
            if len(ln) < 11 or ln[0] not in "-dl":
                continue
            perms = ln[1:10]
            if not all(c in "rwxstST-" for c in perms):
                continue
            fields = ln.split(None, 8)
            name = fields[8] if len(fields) == 9 else ""
            if name != base and not ln.endswith(" " + base):
                continue
            bits = 0
            for i, c in enumerate(perms):
                if c in "rwxst":
                    bits |= 0o400 >> i
            if ln[3] in "sS":
                bits |= 0o4000
            if ln[6] in "sS":
                bits |= 0o2000
            if ln[9] in "tT":
                bits |= 0o1000
            return bits
        return None
    def rename(self, old, new):
        self.exec_fn("rename %s %s\n" % (self._q(old), self._q(new)))

    def put(self, local, remote, callback=None):
        self.exec_fn("put %s %s\n" % (self._q(local), self._q(remote)))
        if callback:
            callback(b"")

    def get(self, remote, local, callback=None):
        self.exec_fn("get %s %s\n" % (self._q(remote), self._q(local)))
        if callback:
            callback(b"")
