"""Where a per-user data file lives (3.67.1).

~/.zcode normally holds it. If that folder or file is not writable (typically
because Z Code was once started with sudo, which left ~/.zcode owned by root),
saves used to fail silently and the data never showed up. userfile() then
falls back to ~/.local/share/zcode, seeding it from the readable original."""
import os
import shutil

PRIMARY_DIR = os.path.expanduser("~/.zcode")
FALLBACK_DIR = os.path.expanduser("~/.local/share/zcode")


def _writable_target(path):
    d = os.path.dirname(path)
    try:
        if os.path.isdir(d):
            ok_dir = os.access(d, os.W_OK | os.X_OK)
        else:
            os.makedirs(d, exist_ok=True)
            ok_dir = True
    except OSError:
        return False
    if not ok_dir:
        return False
    return (not os.path.exists(path)) or os.access(path, os.W_OK)


def userfile(name):
    primary = os.path.join(os.environ.get("ZC_DATA_DIR") or PRIMARY_DIR, name)
    if _writable_target(primary):
        return primary
    fb = os.path.join(FALLBACK_DIR, name)
    try:
        os.makedirs(FALLBACK_DIR, exist_ok=True)
        if not os.path.exists(fb) and os.path.isfile(primary) and os.access(primary, os.R_OK):
            shutil.copyfile(primary, fb)
    except OSError:
        pass
    return fb
