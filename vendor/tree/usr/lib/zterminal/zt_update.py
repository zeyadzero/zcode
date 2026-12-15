"""Auto-update for the deb package.

The updater never touches the install by hand: it downloads the new deb,
checks its sha256, checks that the deb really carries the zterminal payload
and the version the manifest promised, and only then hands it to the system
package manager. If any check fails nothing is installed.
"""
import hashlib
import json
import os
import subprocess
import tempfile
import urllib.request


class UpdateError(Exception):
    pass


def _parts(v):
    out = []
    for chunk in str(v).replace("-", ".").split("."):
        out.append(int(chunk) if chunk.isdigit() else chunk)
    return out


def is_newer(candidate, current):
    """True only when candidate is strictly newer than current."""
    a, b = _parts(candidate), _parts(current)
    for x, y in zip(a, b):
        if x == y:
            continue
        if isinstance(x, int) and isinstance(y, int):
            return x > y
        return str(x) > str(y)
    return len(a) > len(b)


def fetch_manifest(url, timeout=20):
    if not url:
        raise UpdateError("no update source is configured "
                          "(set update_manifest_url in config.json)")
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            raw = r.read()
    except Exception as e:                       # noqa: BLE001
        raise UpdateError("cannot read the update source: %s" % e)
    try:
        data = json.loads(raw.decode("utf-8", "replace"))
    except ValueError as e:
        raise UpdateError("update source is not valid JSON: %s" % e)
    for key in ("version", "url", "sha256"):
        if not data.get(key):
            raise UpdateError("update source is missing %r" % key)
    return data


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def cache_dir():
    """Durable place for the verified deb, so a command we hand him still
    works after a reboot. /tmp is only the fallback."""
    d = os.path.join(os.path.expanduser("~"), ".cache", "zterminal", "updates")
    try:
        os.makedirs(d, exist_ok=True)
        return d
    except OSError:
        return tempfile.mkdtemp(prefix="zterminal-update-")


def download(manifest, dest_dir=None):
    dest_dir = dest_dir or cache_dir()
    name = "zterminal_%s_all.deb" % str(manifest["version"]).replace("/", "_")
    path = os.path.join(dest_dir, name)
    try:
        with urllib.request.urlopen(manifest["url"], timeout=120) as r, \
                open(path, "wb") as f:
            for chunk in iter(lambda: r.read(1024 * 256), b""):
                f.write(chunk)
    except Exception as e:                       # noqa: BLE001
        raise UpdateError("download failed: %s" % e)
    got = _sha256(path)
    want = str(manifest["sha256"]).strip().lower()
    if got != want:
        try:
            os.remove(path)
        except OSError:
            pass
        raise UpdateError("sha256 mismatch: got %s, expected %s" % (got, want))
    return path


def inspect_deb(path):
    """(version, has_payload) read straight out of the deb."""
    try:
        out = subprocess.run(["dpkg-deb", "-f", path, "Version"],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             timeout=30).stdout.decode().strip()
        listing = subprocess.run(["dpkg-deb", "-c", path],
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 timeout=60).stdout.decode("utf-8", "replace")
    except Exception as e:                       # noqa: BLE001
        raise UpdateError("cannot read the downloaded deb: %s" % e)
    has_payload = "/usr/lib/zterminal/zterminal" in listing
    return out, has_payload


def verify(manifest, path):
    version, has_payload = inspect_deb(path)
    if not has_payload:
        raise UpdateError("downloaded deb has no zterminal launcher")
    if version != str(manifest["version"]):
        raise UpdateError("downloaded deb says version %s, manifest promised %s"
                          % (version, manifest["version"]))
    return version


def manual_command(path):
    """The one command he runs himself when there is no admin helper."""
    return "sudo apt-get install -y %s" % path


def fallback_command(path):
    """Second route when apt refuses the file or wants dependencies."""
    return "sudo dpkg -i %s && sudo apt-get install -f -y" % path


def install(path):
    """Hand the verified deb to the package manager.

    Returns (ok, message, needs_command, command). needs_command means the
    file is downloaded and verified but the install waits on him: the
    updater never pretends it worked and never touches the running binary
    itself.
    """
    for argv in (["pkexec", "apt-get", "install", "-y", path],
                 ["sudo", "-n", "apt-get", "install", "-y", path]):
        if not _have(argv[0]):
            continue
        try:
            p = subprocess.run(argv, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, timeout=600)
        except Exception as e:                   # noqa: BLE001
            return False, "%s: %s" % (argv[0], e), False, ""
        out = p.stdout.decode("utf-8", "replace").strip()
        if p.returncode == 0:
            return True, (out.splitlines()[-1] if out else "installed"), \
                False, ""
        return False, (out.splitlines()[-1] if out
                       else "%s exited %d" % (argv[0], p.returncode)), \
            False, ""
    return False, "no administrator helper on this system", True, \
        manual_command(path)


def _have(name):
    for d in os.environ.get("PATH", "").split(os.pathsep):
        p = os.path.join(d, name)
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return True
    return False
