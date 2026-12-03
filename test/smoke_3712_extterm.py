"""3.71.0: external-terminal launch. Picks the desktop's DEFAULT terminal
(gsettings / xdg-terminals.list / kdeglobals), falls back to a wide list,
keeps the window open after the command, and never hangs the IDE.
Unit checks use fake which/detect; the last check launches for real on Xvfb
when a terminal exists (sandbox: x-terminal-emulator -> xfce4-terminal)."""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

fails = []
def chk(n, c, extra=""):
    print(("ok   " if c else "FAIL ") + n, extra)
    if not c:
        fails.append(n)

from zcode import pinning

cmd = pinning.external_terminal_cmd(["bash", "-lc", "echo hi"],
    which=lambda n: "/usr/bin/x-terminal-emulator" if n == "x-terminal-emulator" else None)
chk("x-terminal-emulator alternative wins", cmd and cmd[0] == "/usr/bin/x-terminal-emulator")
chk("wrapper keeps the window open", cmd and "press Enter to close" in cmd[4])

class _R:
    returncode = 0
    stdout = b"'kgx'\n"
cmd = pinning.external_terminal_cmd(["echo", "hi"],
    which=lambda n: "/usr/bin/kgx" if n == "kgx" else None,
    detect=lambda: pinning._detect_default_terminal(run=lambda *a, **k: _R()))
chk("gsettings default terminal honored (kgx)", cmd and cmd[0] == "/usr/bin/kgx" and cmd[1] == "--")

det = lambda: pinning._detect_default_terminal(
    run=lambda *a, **k: type("R", (), {"returncode": 0, "stdout": b"'myterm --flag'"})())
cmd = pinning.external_terminal_cmd(["echo", "hi"], which=lambda n: "/usr/bin/myterm" if n == "myterm" else None, detect=det)
chk("unknown default terminal gets generic -e form", cmd and cmd[0] == "/usr/bin/myterm" and cmd[1] == "-e")

cmd = pinning.external_terminal_cmd(["echo", "hi"], which=lambda n: "/usr/bin/konsole" if n == "konsole" else None, detect=lambda: None)
chk("fallback list used when no default", cmd and cmd[0] == "/usr/bin/konsole")

cmd = pinning.external_terminal_cmd(["echo", "hi"], which=lambda n: "/usr/local/bin/zterminal" if n == "zterminal" else None, detect=lambda: None)
chk("zterminal supported as fallback", cmd and cmd[0] == "/usr/local/bin/zterminal")

chk("None when nothing is installed", pinning.external_terminal_cmd(["echo", "hi"], which=lambda n: None, detect=lambda: None) is None)
chk("launch_external False when nothing installed", pinning.launch_external(["echo", "hi"], which=lambda n: None) is False)

f = tempfile.NamedTemporaryFile("w", suffix=".list", delete=False)
f.write("# comment\norg.kde.konsole.desktop\n")
f.close()
chk("xdg-terminals.list maps .desktop ids", pinning._detect_default_terminal(run=lambda *a, **k: (_ for _ in ()).throw(OSError), xdg_paths=[f.name]) == "konsole")

# real launch on the live display when a terminal exists (Xvfb run)
import shutil
if os.environ.get("DISPLAY") and shutil.which("x-terminal-emulator"):
    os.environ.pop("QT_QPA_PLATFORM", None)
    from PyQt5.QtWidgets import QApplication
    app = QApplication([])
    proof = "/tmp/z3712_proof.txt"
    if os.path.exists(proof):
        os.unlink(proof)
    ok = pinning.launch_external(["bash", "-lc", "echo RAN-OK > " + proof])
    import time
    for _ in range(40):
        app.processEvents()
        time.sleep(0.25)
        if os.path.exists(proof):
            break
    ran = os.path.exists(proof) and open(proof).read().strip() == "RAN-OK"
    chk("real launch: command ran in a real external terminal", ok and ran)
else:
    print("skip  real launch (no DISPLAY/terminal here)")

print()
print("FAILS", len(fails))
sys.exit(1 if fails else 0)
