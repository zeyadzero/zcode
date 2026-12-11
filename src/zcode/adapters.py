"""Debug adapters that are not shipped in the package (3.92.0).

The C/C++, C# and Kotlin debug adapters are large (CodeLLDB alone is 55 MB), so
the package carries none of them. The first time a language is debugged the
adapter is fetched from its official upstream release and unpacked under the
user's data directory. Nothing is invented: the user sees the source and the
size before anything is downloaded, an unset source is reported as such, and a
failed download is reported as a failure.
"""
import json
import os
import platform
import shutil
import tarfile
import urllib.request
import zipfile

from PyQt5.QtWidgets import QMessageBox

from .i18n import T
from . import confirm

SETTING = "debug/adapters_url"
USER_AGENT = "Z-Code-updater"

# Official upstream release feeds. `match` picks the asset for this machine.
SOURCES = {
    "codelldb": {
        "api": "https://api.github.com/repos/vadimcn/codelldb/releases/latest",
        "label": "CodeLLDB",
        "match": {"x86_64": "linux-x64", "amd64": "linux-x64",
                  "aarch64": "linux-arm64", "arm64": "linux-arm64"},
        "flatten": "extension",          # the vsix keeps everything under extension/
        "exe": "adapter/codelldb",
    },
    "netcoredbg": {
        "api": "https://api.github.com/repos/Samsung/netcoredbg/releases/latest",
        "label": "netcoredbg",
        "match": {"x86_64": "linux-amd64", "amd64": "linux-amd64",
                  "aarch64": "linux-arm64", "arm64": "linux-arm64"},
        "flatten": None,
        "exe": "netcoredbg",
    },
    "kotlin-debug-adapter": {
        "api": "https://api.github.com/repos/fwcd/kotlin-debug-adapter/releases/latest",
        "label": "kotlin-debug-adapter",
        "match": {},                     # one asset for every platform
        "flatten": None,
        "exe": "bin/kotlin-debug-adapter",
    },
}


def user_root():
    base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "zcode", "adapters")


def root_for(name, packaged):
    """The packaged copy wins while it is there, then the fetched copy."""
    if packaged and os.path.isdir(packaged):
        return packaged
    return os.path.join(user_root(), name)


def installed(name, packaged=None):
    d = root_for(name, packaged)
    return d if os.path.isdir(d) else None


def override_url(name):
    from PyQt5.QtCore import QSettings
    st = QSettings("Zeyad", "Z Code")
    base = (st.value(SETTING, "") or "").strip()
    return base.rstrip("/") + "/" + name + ".tar.gz" if base else ""


def _pick_asset(release, name):
    src = SOURCES.get(name, {})
    match = src.get("match") or {}
    want = match.get(platform.machine().lower())
    assets = release.get("assets", []) or []
    if want:
        for a in assets:
            if want in (a.get("name") or ""):
                return a
    if not match:                        # single-asset projects
        for a in assets:
            if (a.get("name") or "").endswith((".zip", ".tar.gz")):
                return a
    return None


def resolve(name):
    """(url, size_bytes, tag) for the official asset, or the override, or None."""
    over = override_url(name)
    if over:
        return over, 0, "override"
    src = SOURCES.get(name)
    if not src:
        return None
    req = urllib.request.Request(src["api"], headers={
        "Accept": "application/vnd.github+json", "User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as r:
        rel = json.loads(r.read().decode("utf-8"))
    a = _pick_asset(rel, name)
    if not a:
        return None
    return a.get("browser_download_url", ""), int(a.get("size") or 0), rel.get("tag_name", "")


def _unpack(archive, dest):
    os.makedirs(dest, exist_ok=True)
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as z:
            z.extractall(dest)
        return True
    if tarfile.is_tarfile(archive):
        with tarfile.open(archive) as t:
            for m in t.getmembers():
                p = os.path.normpath(os.path.join(dest, m.name))
                if not p.startswith(os.path.normpath(dest) + os.sep):
                    return False          # a member escaping the folder
            t.extractall(dest)
        return True
    return False


def _flatten(dest, inner):
    """Move <dest>/<inner>/* up into <dest> (a vsix keeps the tree in extension/)."""
    src = os.path.join(dest, inner)
    if not os.path.isdir(src):
        return
    for n in os.listdir(src):
        shutil.move(os.path.join(src, n), os.path.join(dest, n))
    try:
        os.rmdir(src)
    except OSError:
        pass


def _make_executable(dest, exe_rel):
    p = os.path.join(dest, exe_rel)
    if os.path.isfile(p):
        try:
            os.chmod(p, 0o755)
        except OSError:
            pass


_TRIED = set()


def fetch_once(name, parent=None):
    """Fetch at most once per run, so a missing adapter cannot nag."""
    if name in _TRIED:
        return None
    _TRIED.add(name)
    return ensure(name, parent)


def ensure(name, parent=None):
    """Return the adapter folder, fetching it once if it is not installed."""
    label = (SOURCES.get(name) or {}).get("label", name)
    d = installed(name)
    if d:
        return d
    try:
        resolved = resolve(name)
    except Exception as e:
        confirm.notice(
            parent, "Z Code",
            T("could not ask %s for its download: %s | تعذّر سؤال %s عن رابط التنزيل: %s"
              % (label, e, label, e)))
        return None
    if not resolved or not resolved[0]:
        confirm.notice(
            parent, "Z Code",
            T("the %s debug adapter is not installed and no source is set for it. "
              "Set one in Settings (%s). | "
              "مهايئ التصحيح %s غير مثبت ولا يوجد مصدر له. اضبط المصدر (%s)."
              % (label, SETTING, label, SETTING)))
        return None
    url, size, tag = resolved
    mb = "%.1f MB" % (size / (1024.0 * 1024.0)) if size else "unknown size"
    box = QMessageBox(QMessageBox.Question, "Z Code",
                      T("the %s debug adapter is not installed.\n\n"
                        "Source: %s\nRelease: %s\nSize: %s\n\nDownload it now? | "
                        "مهايئ التصحيح %s غير مثبت.\n\nالمصدر: %s\nالإصدار: %s\nالحجم: %s\n\nأنزّله الآن؟"
                        % (label, url, tag, mb, label, url, tag, mb)),
                      QMessageBox.Yes | QMessageBox.No, parent)
    box.setDefaultButton(QMessageBox.Yes)
    if box.exec_() != QMessageBox.Yes:
        return None
    tmp = os.path.join(user_root(), name + ".download")
    os.makedirs(user_root(), exist_ok=True)
    from . import updater
    try:
        updater.download(url, tmp, timeout=600)
        dest = os.path.join(user_root(), name)
        if not _unpack(tmp, dest):
            raise OSError("the file that arrived is not a zip or tar archive")
        inner = (SOURCES.get(name) or {}).get("flatten")
        if inner:
            _flatten(dest, inner)
        _make_executable(dest, (SOURCES.get(name) or {}).get("exe", name))
        return dest
    except Exception as e:                       # reported, never swallowed
        confirm.notice(
            parent, "Z Code",
            T("could not download the %s debug adapter: %s | تعذّر تنزيل مهايئ %s: %s"
              % (label, e, label, e)))
        return None
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
