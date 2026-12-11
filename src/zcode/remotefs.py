"""Remote workspaces: browse, read and write files on an SSH host, inside a
Docker/Podman container or inside a Kubernetes pod, using only the client
tools the user already has (ssh, docker, podman, kubectl). Host names only are
stored. Key and ssh-agent auth need nothing extra; a password, when the user
types one, lives only in a throwaway SSH_ASKPASS file for that run (askpass.py)
and is never saved."""
import re
import shlex
import subprocess

KINDS = ("ssh", "docker", "podman", "k8s")


class Target:
    def __init__(self, kind, host="", user="", port="", key="", container="", pod="",
                 namespace="", k8s_container="", password=""):
        if kind not in KINDS:
            raise ValueError("unknown remote kind: %s" % kind)
        self.kind = kind
        self.host, self.user, self.port, self.key = host, user, str(port or ""), key
        self.container, self.pod = container, pod
        self.namespace, self.k8s_container = namespace, k8s_container
        self.password = password  # memory only, never written to disk state
        self.elevated = False     # root (docker/podman -u 0) or sudo -n (ssh); per connection, never saved

    def mode(self):
        """Plain words for the panel: who the commands run as."""
        if self.kind in ("docker", "podman"):
            return "root" if self.elevated else (self.user_name or "container user")
        if self.kind == "ssh":
            return "sudo" if self.elevated else (self.user or "ssh user")
        return "pod user"

    user_name = ""

    def label(self):
        if self.kind == "ssh":
            return "%s%s" % ((self.user + "@") if self.user else "", self.host)
        if self.kind in ("docker", "podman"):
            return "%s:%s" % (self.kind, self.container)
        return "k8s:%s/%s" % (self.namespace or "default", self.pod)

    def valid(self):
        if self.kind == "ssh":
            return bool(self.host)
        if self.kind in ("docker", "podman"):
            return bool(self.container)
        return bool(self.pod)

    def argv(self, cmd, interactive=False):
        """argv that runs `cmd` (a /bin/sh command line) on the target."""
        if self.kind == "ssh":
            a = ["ssh", "-o", "ConnectTimeout=8", "-o", "StrictHostKeyChecking=accept-new"]
            if not self.password:
                a += ["-o", "BatchMode=yes"]  # key/agent only: never hang on a prompt
            if self.port:
                a += ["-p", self.port]
            if self.key:
                a += ["-i", self.key]
            if self.elevated and not interactive:
                cmd = "sudo -n sh -c " + shlex.quote(cmd)
            return a + [self.label(), cmd]
        if self.kind in ("docker", "podman"):
            u = ["-u", "0"] if self.elevated else []
            return [self.kind, "exec", "-i"] + u + [self.container, "sh", "-c", cmd]
        a = ["kubectl", "exec", "-i"]
        if self.namespace:
            a += ["-n", self.namespace]
        a.append(self.pod)
        if self.k8s_container:
            a += ["-c", self.k8s_container]
        return a + ["--", "sh", "-c", cmd]

    def shell_argv(self):
        """argv for an interactive shell on the target (for a terminal tab)."""
        if self.kind == "ssh":
            a = ["ssh", "-o", "StrictHostKeyChecking=accept-new"]
            if self.port:
                a += ["-p", self.port]
            if self.key:
                a += ["-i", self.key]
            return a + [self.label()]
        if self.kind in ("docker", "podman"):
            return [self.kind, "exec", "-it", self.container, "sh"]
        a = ["kubectl", "exec", "-it"]
        if self.namespace:
            a += ["-n", self.namespace]
        a.append(self.pod)
        if self.k8s_container:
            a += ["-c", self.k8s_container]
        return a + ["--", "sh"]

    def shell_command(self):
        return " ".join(shlex.quote(x) for x in self.shell_argv())


class RemoteError(Exception):
    pass


def run(target, cmd, data=None, timeout=30):
    ap = None
    env = None
    if target.kind == "ssh" and target.password:
        from .askpass import Askpass
        ap = Askpass(target.password)
        env = ap.env()
    try:
        try:
            p = subprocess.run(target.argv(cmd), input=data, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, timeout=timeout, env=env,
                               # ssh forwards its own stdin to the remote command and waits for
                               # EOF on it. Inheriting the IDE's stdin (an open pipe or a tty)
                               # left the session hanging until the far side tore it down, which
                               # surfaced as "Connection reset by peer".
                               stdin=None if data is not None else subprocess.DEVNULL)
        except OSError as ex:
            # FileNotFoundError when the client is absent; PermissionError when a PATH
            # directory this user cannot search makes exec give up. Both mean the same
            # thing to the panel, so both get the plain sentence instead of a traceback.
            if isinstance(ex, FileNotFoundError):
                raise RemoteError("%s is not installed on this machine" % target.argv(cmd)[0])
            raise RemoteError("%s is not installed on this machine, or this user cannot run it"
                              % target.argv(cmd)[0])
        except subprocess.TimeoutExpired:
            raise RemoteError("timed out after %ds" % timeout)
    finally:
        if ap:
            ap.cleanup()
    if p.returncode != 0:
        raise RemoteError(p.stderr.decode("utf-8", "replace").strip() or ("exit %d" % p.returncode))
    return p.stdout


def home(target):
    return run(target, "cd ~ 2>/dev/null && pwd || pwd").decode().strip() or "/"


def _parse_long(out):
    """[(name, is_dir, size, modified)] from `ls -l` output, or None when the
    text does not look like long-format output at all (so the caller can fall
    back to a names-only listing instead of showing wrong columns)."""
    rows = []
    for line in out.splitlines():
        if not line.strip() or line.startswith("total "):
            continue
        parts = re.split(r"\s+", line.strip(), 7)
        if len(parts) < 8 or not re.match(r"^[-dlbcps][-rwxsStT]{9}$", parts[0]):
            return None
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", parts[5]):
            return None                      # ls that ignored --time-style
        kind, size, name = parts[0][0], parts[4], parts[7]
        if kind == "l" and " -> " in name:
            name = name.split(" -> ")[0]
        is_dir = kind == "d"
        rows.append((name, is_dir, "" if is_dir else size, "%s %s" % (parts[5], parts[6])))
    return rows or None


def _names_only(target, path):
    q = shlex.quote(path)
    raw = run(target, "ls -1Ap -- %s 2>&1; echo __ZRC=$?" % q).decode("utf-8", "replace")
    body, _, rc = raw.rpartition("__ZRC=")
    if rc.strip() not in ("0", ""):
        raise RemoteError(body.strip() or "ls failed")
    rows = []
    for line in body.splitlines():
        if not line:
            continue
        if line.endswith("/"):
            rows.append((line[:-1], True, "", ""))
        else:
            rows.append((line, False, "", ""))
    rows.sort(key=lambda r: (not r[1], r[0].lower()))
    return rows


def listdir(target, path):
    """[(name, is_dir, size, modified)] sorted dirs first. Size and modified are
    empty strings when the remote ls cannot report them (BusyBox, an old ls).
    Names with newlines are not supported."""
    q = shlex.quote(path)
    cmd = ('ls -1Alh --time-style="+%Y-%m-%d %H:%M" -- ' + q + " 2>&1; echo __ZRC=$?")
    raw = run(target, cmd).decode("utf-8", "replace")
    body, _, rc = raw.rpartition("__ZRC=")
    if rc.strip() in ("0", ""):
        rows = _parse_long(body)
        if rows is not None:
            return rows
    return _names_only(target, path)


def read_file(target, path, limit=5_000_000):
    data = run(target, "cat -- %s" % shlex.quote(path), timeout=60)
    if len(data) > limit:
        raise RemoteError("file is larger than %d MB" % (limit // 1_000_000))
    if b"\0" in data[:8192]:
        raise RemoteError("binary file")
    return data.decode("utf-8", "replace")


def write_file(target, path, text):
    run(target, "cat > %s" % shlex.quote(path), data=text.encode("utf-8"), timeout=60)


def make_dir(target, path):
    run(target, "mkdir -p -- %s" % shlex.quote(path))


def remove_path(target, path):
    run(target, "rm -rf -- %s" % shlex.quote(path))


def list_targets(kind, namespace=""):
    """Names of running containers / pods the local client can see."""
    me = Target(kind if kind != "ssh" else "docker")
    if kind in ("docker", "podman"):
        cmd = [kind, "ps", "--format", "{{.Names}}"]
    elif kind == "k8s":
        cmd = ["kubectl", "get", "pods", "-o", "name"] + (["-n", namespace] if namespace else [])
    else:
        return []
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
    except OSError as ex:
        if isinstance(ex, FileNotFoundError):
            raise RemoteError("%s is not installed on this machine" % cmd[0])
        raise RemoteError("%s is not installed on this machine, or this user cannot run it" % cmd[0])
    except subprocess.TimeoutExpired:
        raise RemoteError("timed out")
    if p.returncode != 0:
        raise RemoteError(p.stderr.decode("utf-8", "replace").strip() or "failed")
    names = [l.strip() for l in p.stdout.decode().splitlines() if l.strip()]
    return [n.split("/", 1)[-1] for n in names]


def rename_path(target, old, new):
    run(target, "mv -- %s %s" % (shlex.quote(old), shlex.quote(new)))


def exists(target, path):
    try:
        run(target, "test -e %s" % shlex.quote(path))
        return True
    except RemoteError:
        return False


def read_bytes(target, path, limit=200_000_000):
    data = run(target, "cat -- %s" % shlex.quote(path), timeout=600)
    if len(data) > limit:
        raise RemoteError("file is larger than %d MB" % (limit // 1_000_000))
    return data


def write_bytes(target, path, data):
    run(target, "cat > %s" % shlex.quote(path), data=data, timeout=600)


def writable(target, path):
    """True when the target's user can create files in `path`."""
    try:
        run(target, "test -d %s && test -w %s" % (shlex.quote(path), shlex.quote(path)))
        return True
    except RemoteError:
        return False


def start_dir(target):
    """(path, writable): $HOME if writable, else /tmp, else / (read-only). A non-root container user
    must not land in / where nothing can be created."""
    h = ""
    try:
        h = home(target)
    except RemoteError:
        raise
    try:
        wd = run(target, "pwd").decode().strip()
    except RemoteError:
        wd = ""
    for cand in (h, "/tmp", wd):
        if cand and writable(target, cand):
            return cand, True
    return "/", False


def container_user(target):
    """Name of the user the container commands run as (docker exec <c> id -un)."""
    try:
        return run(target, "id -un 2>/dev/null || id -u").decode().strip()
    except RemoteError:
        return ""


def sudo_check(target):
    """'' when `sudo -n` works, else a plain sentence saying why not."""
    saved = target.elevated
    target.elevated = True
    try:
        run(target, "true")
        return ""
    except RemoteError as ex:
        low = str(ex).lower()
        if "password is required" in low or "a terminal is required" in low:
            return "sudo needs a password on this server (no passwordless sudo for this user)"
        if "not found" in low or "not in the sudoers" in low or "may not run sudo" in low:
            return "sudo is not available for this user on this server"
        return "sudo did not work: " + str(ex)[:120]
    finally:
        target.elevated = saved
