"""Password auth for ssh/scp subprocesses without a terminal and without storing
anything: OpenSSH's SSH_ASKPASS mechanism. A throwaway directory (0700) holds a
helper script that prints the password from a 0600 file; SSH_ASKPASS_REQUIRE=force
makes ssh read it even with a TTY. cleanup() wipes the directory. The password
lives only in that file, only for the one run, and is never logged."""
import os
import shutil
import stat
import tempfile


class Askpass:
    def __init__(self, password):
        self.dir = tempfile.mkdtemp(prefix="zcode-askpass-")
        os.chmod(self.dir, 0o700)
        self._pw = os.path.join(self.dir, "pw")
        with open(self._pw, "w") as f:
            f.write(password)
        os.chmod(self._pw, 0o600)
        self.script = os.path.join(self.dir, "askpass.sh")
        with open(self.script, "w") as f:
            f.write("#!/bin/sh\ncat \"$(dirname \"$0\")/pw\"\n")
        os.chmod(self.script, 0o700)

    def env(self, base=None):
        e = dict(base if base is not None else os.environ)
        e["SSH_ASKPASS"] = self.script
        e["SSH_ASKPASS_REQUIRE"] = "force"
        e.setdefault("DISPLAY", ":0")  # OpenSSH only consults askpass when DISPLAY is set
        return e

    def cleanup(self):
        shutil.rmtree(self.dir, ignore_errors=True)
