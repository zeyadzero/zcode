"""Does a Windows build of Z Code have a way to run a shell in a tab?

The terminal tabs are built on pty/termios/fcntl, which Python on Windows does not
have; the Windows equivalent is ConPTY. This asks the only question that matters
for a PyInstaller bundle: can pywinpty spawn a process and hand its output back,
in a frozen exe, on a real Windows runner.
"""
import sys

# A Windows-only question, asked on every platform by the suite runner. On anything that is
# not Windows there is no ConPTY to ask about, so this skips with a reason instead of failing
# and printing a red line that is not about the product (parent 15 Dec 08:23).
if sys.platform != "win32":
    print("SKIP win_conpty_probe: ConPTY is a Windows API and this is %s" % sys.platform)
    sys.exit(0)

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)))
    if not ok:
        fails.append(name)


try:
    from winpty import PtyProcess
except Exception as e:                                    # noqa: BLE001
    print("FAIL import pywinpty: %s: %s" % (type(e).__name__, e))
    sys.exit(1)

check("pywinpty imports on Windows", True)
try:
    p = PtyProcess.spawn("cmd.exe /c echo ZCODE-CONPTY-OK")
    out = ""
    for _ in range(60):
        try:
            chunk = p.read(1024)
        except EOFError:
            break
        if not chunk:
            break
        out += chunk
    check("ConPTY spawns a process and its output comes back", "ZCODE-CONPTY-OK" in out, repr(out[-200:]))
    try:
        p.close()
    except Exception:
        pass
except Exception as e:                                    # noqa: BLE001
    check("ConPTY spawns a process and its output comes back", False, "%s: %s" % (type(e).__name__, e))

# ---- when exactly does a shell die, and does /k change it? ----
# Frozen builds lose the shell; plain python keeps it. This polls every second
# and asks whether the shell that keeps its input open survives longer.
import time as _t2  # noqa: E402

for _label, _argv in (("powershell", ["powershell.exe"]),
                      ("cmd", ["cmd.exe"]),
                      ("cmd /k", ["cmd.exe", "/k"]),
                      ("powershell -NoExit", ["powershell.exe", "-NoExit"])):
    try:
        _p = PtyProcess.spawn(_argv, dimensions=(24, 80))
        _died_at = None
        for _i in range(1, 16):
            _t2.sleep(1)
            if not _p.isalive():
                _died_at = _i
                break
        print("LIFE %-20s died_at=%r exitstatus=%r"
              % (_label, _died_at, getattr(_p, "exitstatus", "?")))
        try:
            _p.close()
        except Exception:
            pass
    except Exception as _e:                                # noqa: BLE001
        print("LIFE %-20s spawn failed: %s: %s" % (_label, type(_e).__name__, _e))

# ---- does a shell stay alive, or does this runner kill it? ----
# The exe's tab spawns powershell and the shell is gone ~7-10s later with
# 0xC000013A, with nothing written into the tab. This asks the same question
# outside the app: spawn each shell, wait 15s, and report whether it is alive.
import time  # noqa: E402

for _shell in ("powershell.exe", "cmd.exe"):
    try:
        p = PtyProcess.spawn([_shell], dimensions=(24, 80))
        alive_at_1 = p.isalive()
        time.sleep(15)
        alive_at_15 = p.isalive()
        print("PROBE %-16s alive@1s=%r alive@15s=%r exitstatus=%r"
              % (_shell, alive_at_1, alive_at_15, getattr(p, "exitstatus", "?")))
        check("%s stays alive for 15s on this runner" % _shell, bool(alive_at_15),
              "exitstatus=%r" % (getattr(p, "exitstatus", "?"),))
        try:
            p.close()
        except Exception:
            pass
    except Exception as e:                                # noqa: BLE001
        check("%s spawns and stays alive" % _shell, False, "%s: %s" % (type(e).__name__, e))

print("")
print("checks: %d, failed: %d" % (len(fails) + 3, len(fails)))
sys.exit(1 if fails else 0)
