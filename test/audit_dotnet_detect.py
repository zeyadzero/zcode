#!/usr/bin/env python3
"""row: the dotnet tool says the SDK is missing when it lives in ~/.dotnet off the PATH.

dotnet-install.sh (Microsoft's own installer) puts the CLI in ~/.dotnet and only adds it to the
PATH if the user sources the profile line. `_have()` asked shutil.which() alone, so a machine
with a working ~/.dotnet/dotnet was told to go install the SDK it already had, and every button
on the panel was disabled.

red before the fix: on a tree whose _have() only asks the PATH, the first case below fails.
"""
import os
import stat
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
from zcode import dotnetpanel as DP

fails = 0


def check(name, got, want):
    global fails
    if got != want:
        print("FAIL %s: got %r want %r" % (name, got, want))
        fails += 1
    else:
        print("ok   %s: %r" % (name, got))


home = tempfile.mkdtemp(prefix="dnhome_")
os.makedirs(os.path.join(home, ".dotnet"), exist_ok=True)
fake = os.path.join(home, ".dotnet", "dotnet")
with open(fake, "w") as fh:
    fh.write("#!/bin/sh\necho 8.0.100\n")
os.chmod(fake, os.stat(fake).st_mode | stat.S_IXUSR)

old_home, old_path, old_root = os.environ.get("HOME"), os.environ.get("PATH"), os.environ.get("DOTNET_ROOT")
try:
    # 1) the installer layout: ~/.dotnet/dotnet present, PATH without dotnet
    os.environ["HOME"] = home
    os.environ["PATH"] = "/usr/bin:/bin"
    os.environ.pop("DOTNET_ROOT", None)
    check("~/.dotnet/dotnet off the PATH is found", DP._have("dotnet"), True)

    # 2) DOTNET_ROOT is honoured too
    root = tempfile.mkdtemp(prefix="dnroot_")
    with open(os.path.join(root, "dotnet"), "w") as fh:
        fh.write("#!/bin/sh\necho 8.0.100\n")
    os.chmod(os.path.join(root, "dotnet"), 0o755)
    os.environ["HOME"] = tempfile.mkdtemp(prefix="emptyhome_")
    os.environ["DOTNET_ROOT"] = root
    check("DOTNET_ROOT/dotnet is found", DP._have("dotnet"), True)

    # 3) a tool that is genuinely absent is still absent
    os.environ.pop("DOTNET_ROOT", None)
    check("a missing tool stays missing", DP._have("no-such-tool-xyz"), False)
finally:
    for k, v in (("HOME", old_home), ("PATH", old_path), ("DOTNET_ROOT", old_root)):
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v

print("FAILED %d check(s)" % fails if fails else "PASS: the SDK is found where the installer puts it")
sys.exit(1 if fails else 0)
