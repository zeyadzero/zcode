"""Running as root (sudo z-code): Chromium refuses to start without
--no-sandbox, and XDG_RUNTIME_DIR is missing or owned by another user.
prepare() fixes both before Qt/WebEngine is imported. Pure env logic so it
is testable with a fake euid/environ."""
import os
import stat
import tempfile


def prepare(environ=None, euid=None):
    """-> list of one-line notices (empty when not root). Mutates environ."""
    env = os.environ if environ is None else environ
    uid = os.geteuid() if euid is None else euid
    if uid != 0:
        return []
    notes = []
    flags = env.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    if "--no-sandbox" not in flags:
        env["QTWEBENGINE_CHROMIUM_FLAGS"] = (flags + " --no-sandbox").strip()
    rd = env.get("XDG_RUNTIME_DIR", "")
    ok = False
    if rd and os.path.isdir(rd):
        try:
            st = os.stat(rd)
            ok = st.st_uid == 0 and not (st.st_mode & (stat.S_IRWXG | stat.S_IRWXO))
        except OSError:
            ok = False
    if not ok:
        path = os.path.join(tempfile.gettempdir(), "runtime-root")
        try:
            os.makedirs(path, mode=0o700, exist_ok=True)
            os.chmod(path, 0o700)
            env["XDG_RUNTIME_DIR"] = path
        except OSError:
            pass
    notes.append("Z Code is running as root: the web engine sandbox is off "
                 "(--no-sandbox) and files you edit keep root ownership. "
                 "Use root only for system files. | Z Code يعمل بصلاحيات root: "
                 "sandbox معطّل وأي ملف تعدّله يصبح بصلاحيات root.")
    return notes
