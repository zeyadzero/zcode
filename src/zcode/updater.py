"""Auto-update for Z Code (3.82.0) via GitHub releases.

Design locked with the user:
  - the GitHub repo is ONE setting ("owner/name"), stored in QSettings under
    updates/repo - nothing hardcoded, no publishing from the app ever
  - check on start and periodically (the main window owns the timers)
  - a newer release shows a passive notice (banner) - never a forced install
  - the .deb is downloaded together with its <name>.sha256 asset and the
    checksum is verified BEFORE anything is installed
  - installing uses pkexec dpkg -i so the dpkg database stays the source of
    truth (no side-by-side copies, no broken package state)

The network/checksum core below is pure python and unit-tested against a
local HTTP server (test/smoke_3737_autoupdate.py); the Qt banner lives in
mainwindow.py.
"""
import hashlib
import json
import os
import time
import re
import shutil
import subprocess
import urllib.request

SETTINGS_GROUP = "updates"
REPO_KEY = "updates/repo"
ENABLED_KEY = "updates/enabled"
API_TEMPLATE = "https://api.github.com/repos/{repo}/releases/latest"

USER_AGENT = "z-code-updater"


LAST_CHECK_KEY = "updates/last_check"
SKIPPED_KEY = "updates/skipped"
AUTO_HOURS = 24


def last_check(st):
    """When the last automatic check ran, as a unix time (0 = never)."""
    try:
        return float(st.value(LAST_CHECK_KEY, 0) or 0)
    except (TypeError, ValueError):
        return 0.0


def set_last_check(st, when=None):
    st.setValue(LAST_CHECK_KEY, float(when if when is not None else time.time()))


def skipped_tag(st):
    """The release the user pressed Later on, so it is not offered again."""
    return str(st.value(SKIPPED_KEY, "") or "")


def set_skipped(st, tag):
    st.setValue(SKIPPED_KEY, tag or "")


def auto_due(st, hours=AUTO_HOURS):
    """Is an automatic check due? Enabled, repo set, and not checked recently."""
    if not updates_enabled(st) or not get_repo(st):
        return False
    return (time.time() - last_check(st)) >= hours * 3600


class UpdateError(RuntimeError):
    """A refusal the user has to read. Messages are 'EN | AR' so the window
    can show one language at a time."""


# The releases repo Zeyad decided on, 13 Dec 12:41: the source stays private and
# the deb goes to a public repo of its own. It is a default, not a hardcoded
# address - the setting still wins, so pointing the app somewhere else needs no
# code change.
DEFAULT_REPO = "zeyadzero/zcode-releases"


def get_repo(st):
    return (st.value(REPO_KEY, DEFAULT_REPO) or "").strip()


def set_repo(st, repo):
    st.setValue(REPO_KEY, repo.strip())


def updates_enabled(st):
    v = st.value(ENABLED_KEY, "1")
    return str(v) not in ("0", "false", "False")


def parse_version(text):
    """'v3.82.0' / '3.82.0' -> (3, 82, 0). Returns None when unparsable."""
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", text or "")
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)))


def is_newer(latest_tag, current_version):
    lv = parse_version(latest_tag)
    cv = parse_version(current_version)
    if lv is None or cv is None:
        return False
    return lv > cv


TEMPLATE_KEY = "updates/api_template"


def api_template(st=None):
    """The release API to ask. Defaults to GitHub; a settings override lets a
    test server (or a mirror) stand in without touching the code."""
    from PyQt5.QtCore import QSettings
    st = st or QSettings("Zeyad", "Z Code")
    t = (st.value(TEMPLATE_KEY, "") or "").strip()
    return t or API_TEMPLATE


def fetch_latest_release(repo, api_template=None, timeout=15):
    """Return the parsed JSON of the latest release, or raise."""
    url = (api_template or globals()["api_template"]()).format(repo=repo)
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def find_deb_asset(release):
    for a in release.get("assets", []):
        name = a.get("name", "")
        if name.startswith("z-code") and name.endswith("_all.deb"):
            return a
    return None


def find_sha_asset(release, deb_name):
    want = deb_name + ".sha256"
    for a in release.get("assets", []):
        if a.get("name") == want:
            return a
    return None


def download(url, dest, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(dest, "wb") as f:
        shutil.copyfileobj(r, f)
    return dest


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_checksum(deb_path, sha256_text):
    """sha256_text is the content of the .sha256 asset ('<hex>  filename')."""
    want = (sha256_text or "").split()[0].strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", want):
        return False
    return sha256_of(deb_path) == want


def check_for_update(repo, current_version, api_template=None):
    """Return dict(latest=True/False, tag, notes, deb_asset, sha_asset) or
    raise on network/parse errors. Pure data - the caller decides the UI."""
    rel = fetch_latest_release(repo, api_template)
    tag = rel.get("tag_name", "")
    out = {
        "latest": not is_newer(tag, current_version),
        "tag": tag,
        "notes": rel.get("body", "") or "",
        "html_url": rel.get("html_url", ""),
        "deb_asset": None,
        "sha_asset": None,
    }
    deb = find_deb_asset(rel)
    if deb:
        out["deb_asset"] = {"name": deb["name"],
                            "url": deb.get("browser_download_url", "")}
        sha = find_sha_asset(rel, deb["name"])
        if sha:
            out["sha_asset"] = {"name": sha["name"],
                                "url": sha.get("browser_download_url", "")}
    return out


def download_update(info, dest_dir):
    """Download the deb + its sha256 and verify. Returns the verified deb
    path. Raises RuntimeError with a clear message on any failure."""
    if not info.get("deb_asset"):
        raise UpdateError("the release has no z-code .deb file | لا يحتوي الإصدار على ملف deb لـ Z Code")
    if not info.get("sha_asset"):
        raise UpdateError("the release has no .sha256 file, so nothing is installed | "
                          "لا يحتوي الإصدار على ملف sha256، لذلك لا يُثبَّت أي شيء")
    os.makedirs(dest_dir, exist_ok=True)
    deb_path = os.path.join(dest_dir, info["deb_asset"]["name"])
    download(info["deb_asset"]["url"], deb_path)
    req = urllib.request.Request(info["sha_asset"]["url"], headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as r:
        sha_text = r.read().decode("utf-8")
    if not verify_checksum(deb_path, sha_text):
        try:
            os.unlink(deb_path)
        except OSError:
            pass
        raise UpdateError("checksum mismatch: the downloaded file was deleted and nothing was installed | "
                          "بصمة الملف المنزَّل لا تطابق البصمة المنشورة، فحُذف الملف ولم يُثبَّت شيء")
    return deb_path


def install_deb(deb_path):
    """Install through dpkg so package state stays consistent. Needs root:
    use pkexec when available, else sudo in a terminal."""
    if shutil.which("pkexec"):
        return subprocess.Popen(["pkexec", "dpkg", "-i", deb_path])
    for term in ("zterminal", "x-terminal-emulator", "gnome-terminal", "konsole", "xterm"):
        t = shutil.which(term)
        if t:
            if term in ("gnome-terminal", "konsole"):
                return subprocess.Popen([t, "--", "sudo", "dpkg", "-i", deb_path])
            return subprocess.Popen([t, "-e", "sudo dpkg -i %s; echo; echo 'Press Enter to close'; read" % deb_path])
    raise UpdateError("no pkexec and no terminal were found for the install step | "
                      "لا يوجد pkexec ولا طرفية لتشغيل خطوة التثبيت")
