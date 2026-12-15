"""SFTP backend for the zterminal file manager - Developed by Eng. Zeyad Hossam.
Uses the OpenSSH `sftp -b -` batch client, so the user's normal ssh config,
keys and agent apply, and a saved zterminal SSH profile works as-is."""
import os
import re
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

    def __init__(self, host, port, password=None, key=None, exec_fn=None):
        self.host = host
        self.port = str(port or "22")
        self.password = password or None
        self.key = key or None
        self.auth_method = ""      # 0.9.22: what the server accepted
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
            text = self._real_exec2(batch)
            # 0.9.18: -v is NOT on for normal runs (its debug1: lines parse
            # like file rows). When the run failed, do one verbose run and
            # append what it says about the auth methods.
            if any(k in text.lower() for k in _SFTP_ERR):
                try:
                    diag = SFTPBackend.diagnose(self._real_exec2(batch, verbose=True))
                except Exception:
                    diag = ""
                if diag:
                    text += diag
                if not self.password and "permission denied" in text.lower():
                    text += ("\n\nNO PASSWORD WAS GIVEN for this connection, so "
                             "only key files were tried%s. The server did not "
                             "refuse your password: none was sent. Type the "
                             "password in the password box (or save it in the "
                             "SSH profile) and connect again."
                             % ((": " + self.key) if self.key else
                                " (your default keys in ~/.ssh)"))
            return text
        except subprocess.TimeoutExpired:
            raise BackendError(
                "SFTP %s:%s - timed out. The server did not answer like an "
                "SSH server (wrong port? an FTP server needs the FTP "
                "option, not SFTP) or the network is blocked." %
                (self.host, self.port))

    def _real_exec2(self, batch, verbose=False):
        key_args = ["-i", os.path.expanduser(self.key)] if self.key else []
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
            # 0.9.18: a profile with a key file tries the key FIRST and then
            # the password, and -v is on so a failure can say which method
            # the server refused and why instead of a bare "Permission denied".
            auth = ("publickey,password,keyboard-interactive" if self.key
                    else "password,keyboard-interactive")
            argv = ["sftp"] + (["-v"] if verbose else []) + ["-o", "ConnectTimeout=10",
                    "-o", "StrictHostKeyChecking=accept-new",
                    "-o", "PreferredAuthentications=" + auth,
                    "-o", "NumberOfPasswordPrompts=1"]
            if not self.key:
                argv += ["-o", "PubkeyAuthentication=no"]
            argv += key_args + ["-P", self.port, self.host]
            p = subprocess.run(argv, input=batch.encode(), capture_output=True,
                               timeout=40, env=env)
        else:
            p = subprocess.run(["sftp"] + (["-v"] if verbose else []) +
                               ["-o", "ConnectTimeout=10"] + key_args +
                               ["-b", "-", "-P", self.port, self.host],
                               input=batch.encode(), capture_output=True,
                               timeout=40)
        return p.stdout.decode("utf-8", "replace") + p.stderr.decode("utf-8", "replace")

    def probe_auth(self):
        """0.9.22: after a successful connect, one verbose run to learn which
        method the server accepted (publickey / password / ...). Never raises."""
        import re as _re
        try:
            t = self._real_exec2("pwd\n", verbose=True)
        except Exception:
            return ""
        m = _re.search(r'Authenticated to \S+ .*?using "([^"]+)"', t)
        self.auth_method = m.group(1) if m else ""
        return self.auth_method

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
            head = ""
            for ln in text.splitlines():
                if "permission denied" in ln.lower():
                    head = ln.strip()
                    break
            # 0.9.18: keep the diagnosis block that _real_exec appended
            tail = ""
            if "methods the server offers" in text:
                tail = text[text.index("methods the server offers"):].strip()
            return (head or "permission denied") + (("\n" + tail) if tail else "")
        if "subsystem request failed" in low:
            return ("logged in, but the server has no SFTP subsystem enabled "
                    "(sshd Subsystem sftp)")
        for ln in text.splitlines():
            if any(k in ln.lower() for k in _SFTP_ERR):
                return ln.strip()
        return ""

    @staticmethod
    def diagnose(text):
        """0.9.18: turn ssh -v output into "which methods were tried and why
        each failed", so a failed login is actionable instead of a bare
        Permission denied."""
        offered, tried, why = "", [], []
        for ln in (text or "").splitlines():
            l = ln.strip()
            if "Authentications that can continue:" in l:
                offered = l.split(":", 1)[-1].strip()
            elif "Offering public key:" in l or "Offering OpenSSH key:" in l:
                tried.append("publickey (offered %s)" % l.split(":", 1)[1].strip())
            elif "Server accepts key:" in l:
                tried.append("publickey (accepted by the server)")
            elif "Next authentication method:" in l:
                tried.append(l.split(":", 1)[-1].strip() + " (next method tried)")
            elif "Permission denied (publickey" in l and "password" in l:
                why.append("the server refused every method it offered")
            elif "no such identity" in l.lower():
                why.append(l)
            elif "Load key" in l and "error in libcrypto" in l:
                why.append("the key file could not be read: " + l)
        out = []
        if offered:
            out.append("methods the server offers: " + offered)
        if tried:
            out.append("methods tried: " + ", ".join(dict.fromkeys(tried)))
        if why:
            out.append("reason: " + "; ".join(dict.fromkeys(why)))
        detail = [l.strip() for l in (text or "").splitlines()
                  if l.strip().startswith("debug1:") and
                  ("auth" in l.lower() or "key" in l.lower() or "password" in l.lower())]
        if detail:
            out.append("ssh -v detail:\n  " + "\n  ".join(detail[-8:]))
        return ("\n" + "\n".join(out)) if out else ""

    @staticmethod
    def _q(p):
        return "'" + p.replace("'", "'\\''") + "'"

    _MONTHS = {"Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
               "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12}

    # rows 208/209: only a real listing row may become a row. The old test was
    # "the first character is one of -dl", and an ssh debug line starts with
    # 'd' - `debug1: load_hostkeys: fopen /root/.ssh/known_hosts: No such file
    # or directory` splits into nine fields, so its last word "directory"
    # became the name of a folder that does not exist. A permissions column is
    # ten characters: the type, then nine of rwxsStT-, then an optional . + @.
    _PERMS = re.compile(r"^[-dlbcps][rwxsStT-]{9}[.+@]?\s")
    _NOISE = ("debug", "ssh:", "ssh-", "Connection", "sftp>", "Warning:",
              "Transferred:", "OpenSSH_", "Authenticated", "Pseudo-terminal")
    # links owner group [selinux context] size Mon day time-or-year name
    _ROW = re.compile(
        r"^(?P<perms>[-dlbcps][rwxsStT-]{9}[.+@]?)\s+"
        r"(?P<links>\d+)\s+(?P<owner>\S+)\s+(?P<group>\S+)\s+"
        r"(?:(?P<ctx>[\w:.@-]+:[\w:.@-]+:\S*)\s+)?"
        r"(?P<size>\d+)\s+"
        r"(?P<mon>[A-Z][a-z]{2})\s+(?P<day>\d{1,2})\s+"
        r"(?P<ts>[\d:]{4,5}|\d{4})\s+(?P<name>.+)$")

    @classmethod
    def _parse_ls_line(cls, ln):
        """One `ls -la` line -> (name, is_dir, size, mtime_epoch) or None.
        sftp-server prints 'Mmm dd HH:MM' for recent files and 'Mmm dd
        YYYY' for older ones; both map to an epoch like os.stat gives."""
        if not ln or ln.startswith(cls._NOISE) or not cls._PERMS.match(ln):
            return None
        m = cls._ROW.match(ln.rstrip("\n"))
        if not m:
            return None
        name = m.group("name")
        if name in (".", ".."):
            return None
        try:
            size = int(m.group("size"))
        except ValueError:
            size = 0
        mt = 0
        # OpenSSH prints "Dec  3 02:04"; some servers print "03 Dec 02:04"
        mon = cls._MONTHS.get(m.group("mon"))
        day_s, ts = m.group("day"), m.group("ts")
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
        is_dir = m.group("perms")[0] == "d"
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
            if not low.strip():
                # 0.9.209: an empty listing used to look like an empty folder.
                # Nothing came back at all, so say what is actually wrong.
                raise BackendError(
                    "SFTP %s:%s - the server sent nothing back for %s. "
                    "Check that the openssh `sftp` client is installed on "
                    "this machine and that the login works."
                    % (self.host, self.port, path))
            if any(k in low for k in _SFTP_ERR):
                why = self.explain(out)
                msg = why or " ".join(
                    l.strip() for l in out.splitlines()
                    if l.strip() and not l.startswith("sftp>")
                    and not l.startswith("Connected to"))
                raise BackendError("SFTP %s:%s - %s%s" % (
                    self.host, self.port, msg[:1200],
                    " (is this really an SSH/SFTP server? FTP servers "
                    "need the FTP option)" if self.port in ("21", "990")
                    or "message too long" in low or "banner" in low else ""))
            # 0.9.209: output came back but none of it looked like a file
            # row. An empty pane here would read as "the folder is empty".
            _first = " ".join(l.strip() for l in out.splitlines()[:3])[:200]
            raise BackendError(
                "SFTP %s:%s - could not read the folder %s: the output did "
                "not look like a file list (%s). Check that `sftp` works on "
                "this machine." % (self.host, self.port, path, _first))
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
