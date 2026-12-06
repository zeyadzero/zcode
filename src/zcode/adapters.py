"""Debug adapters that are not shipped in the package (3.92.0).

The C/C++, C# and Kotlin debug adapters are large (the LLDB one alone is
140 MB), so the package carries none of them. The first time a language is
debugged, the adapter is fetched from one configured source and unpacked
under the user's data directory. Nothing is invented: with no source set the
app says so and stops, and a failed fetch is reported as a failure.
"""
import os
import shutil
import tarfile
import zipfile

from PyQt5.QtWidgets import QMessageBox

from .i18n import T

SETTING = "debug/adapters_url"
# name -> (label, approximate size for the prompt)
KNOWN = {
    "codelldb": ("CodeLLDB", 140),
    "netcoredbg": ("netcoredbg", 9),
    "kotlin-debug-adapter": ("kotlin-debug-adapter", 10),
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


def source_for(name):
    from PyQt5.QtCore import QSettings
    st = QSettings("Zeyad", "Z Code")
    base = (st.value(SETTING, "") or "").strip()
    if not base:
        return ""
    return base.rstrip("/") + "/" + name + ".tar.gz"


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


_TRIED = set()


def fetch_once(name, parent=None):
    """Fetch at most once per run, so a missing adapter cannot nag on every call."""
    if name in _TRIED:
        return None
    _TRIED.add(name)
    return ensure(name, parent)


def ensure(name, parent=None):
    """Return the adapter folder, fetching it once if it is not installed.

    Returns None when there is nothing to use, after telling the user why.
    """
    label, size_mb = KNOWN.get(name, (name, 0))
    d = installed(name)
    if d:
        return d
    url = source_for(name)
    if not url:
        QMessageBox.warning(
            parent, "Z Code",
            T("the %s debug adapter is not installed, and no download source is set. "
              "Set one in Settings (%s) to fetch it. | "
              "مهايئ التصحيح %s غير مثبت، ولا يوجد مصدر تنزيل. اضبط المصدر (%s) لتنزيله."
              % (label, SETTING, label, SETTING)))
        return None
    box = QMessageBox(QMessageBox.Question, "Z Code",
                      T("the %s debug adapter is not installed. Download it now (about %s MB) "
                        "from %s? | "
                        "مهايئ التصحيح %s غير مثبت. أنزّله الآن (نحو %s ميجابايت) من %s؟"
                        % (label, size_mb, url, label, size_mb, url)),
                      QMessageBox.Yes | QMessageBox.No, parent)
    box.setDefaultButton(QMessageBox.Yes)
    if box.exec_() != QMessageBox.Yes:
        return None
    tmp = os.path.join(user_root(), name + ".tar.gz")
    os.makedirs(user_root(), exist_ok=True)
    from . import updater
    try:
        updater.download(url, tmp, timeout=300)
        dest = os.path.join(user_root(), name)
        if not _unpack(tmp, dest):
            raise OSError("the file that arrived is not a zip or tar archive")
        for root, _dirs, files in os.walk(dest):
            for f in files:
                p = os.path.join(root, f)
                if os.access(p, os.X_OK) is False and (f in (name, "codelldb", "netcoredbg")):
                    os.chmod(p, 0o755)
        return dest
    except Exception as e:                       # reported, never swallowed
        QMessageBox.critical(
            parent, "Z Code",
            T("could not download the %s debug adapter: %s | تعذّر تنزيل مهايئ %s: %s"
              % (label, e, label, e)))
        return None
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
