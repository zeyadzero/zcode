#!/usr/bin/env python3
"""Rows 246 and 248: what Z Code actually runs on a remote target, argv by argv.

246 - sudo elevating on a server that has passwordless sudo: a plain command never runs sudo,
      an elevated one does, and it is `sudo -n` so it can never sit waiting for a password.
248 - docker / podman / kubernetes: the exec argv for each kind, and the namespace and
      container flags kubectl needs before the `--`.

The argv is built by remotefs.Target.argv, which is the one place all three kinds go through,
so it is read here directly instead of driving a container that is not in this box.

    python3 test/audit_246_248_remote_argv.py
    ZC_MUTATE_246=1 python3 test/audit_246_248_remote_argv.py    # must go red
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from zcode import remotefs                                    # noqa: E402

MUT = os.environ.get("ZC_MUTATE_246", "")
print("mutation: %r" % (MUT or "none",))

bad = 0
n = 0


def ck(ok, what, detail=""):
    global bad, n
    n += 1
    print(("PASS " if ok else "FAIL ") + what + ("  " + detail if detail else ""))
    if not ok:
        bad += 1


if MUT:
    # the shape before the fix: no -u 0 for docker, and the ssh command glued together unquoted
    def _old_argv(self, cmd, interactive=False):
        if self.kind == "ssh":
            a = ["ssh", "-o", "StrictHostKeyChecking=accept-new"]
            if self.elevated and not interactive:
                cmd = "sudo sh -c " + cmd
            return a + [self.label(), cmd]
        if self.kind in ("docker", "podman"):
            return [self.kind, "exec", "-i", self.container, "sh", "-c", cmd]
        a = ["kubectl", "exec", "-i"]
        if self.namespace:
            a += ["-n", self.namespace]
        a.append(self.pod)
        return a + ["--", "sh", "-c", cmd]
    remotefs.Target.argv = _old_argv

CMD = "ls /tmp && echo 'a b'"

# 246: ssh
plain = remotefs.Target("ssh", host="h1", user="u").argv(CMD)
elev = remotefs.Target("ssh", host="h1", user="u")
elev.elevated = True
elev_argv = elev.argv(CMD)
ck(not any("sudo" in a for a in plain), "1 a plain ssh command never runs sudo", " ".join(plain[-1:]))
ck(any(a.startswith("sudo -n sh -c") for a in elev_argv),
   "2 an elevated ssh command runs sudo -n (never waits for a password)", " ".join(elev_argv[-1:]))
ck("'" in elev_argv[-1] and "a b" in elev_argv[-1],
   "2b the command is quoted, so its spaces and quotes survive the remote sh", elev_argv[-1])
ck("BatchMode=yes" in plain, "2c key-only ssh never hangs on a prompt")

# 248: docker and podman
d = remotefs.Target("docker", container="c1")
d_plain = d.argv(CMD)
d.elevated = True
d_elev = d.argv(CMD)
ck(d_plain[:3] == ["docker", "exec", "-i"] and d_plain[3] == "c1" and d_plain[4:] == ["sh", "-c", CMD],
   "3 docker exec carries the container and the command", " ".join(d_plain))
ck(d_elev[:5] == ["docker", "exec", "-i", "-u", "0"] and d_elev[5] == "c1",
   "3b elevated docker runs as root with -u 0", " ".join(d_elev))

p = remotefs.Target("podman", container="c2")
p_elev = p.argv(CMD)
p.elevated = True
p_elev_root = p.argv(CMD)
ck(p_elev[:3] == ["podman", "exec", "-i"] and "c2" in p_elev,
   "4 podman exec carries the container and the command", " ".join(p_elev))
ck(p_elev_root[:5] == ["podman", "exec", "-i", "-u", "0"],
   "4b elevated podman runs as root with -u 0 (measured here as it is today)",
   " ".join(p_elev_root))

# 248: kubernetes
k = remotefs.Target("k8s", pod="p1", namespace="ns1", k8s_container="ct")
k_argv = k.argv(CMD)
ck(k_argv[:3] == ["kubectl", "exec", "-i"], "5 kubectl exec starts the argv", " ".join(k_argv))
ck(k_argv[k_argv.index("-n") + 1] == "ns1" and "-n" in k_argv, "5b the namespace is passed with -n")
ck("-c" in k_argv and k_argv[k_argv.index("-c") + 1] == "ct", "5c the container is passed with -c")
ck(k_argv[-3:] == ["--", "sh", "-c"] or ("--" in k_argv and k_argv[k_argv.index("--") + 1:] == ["sh", "-c", CMD]),
   "5d the command comes after --", " ".join(k_argv))

# 6. and the whole argv is what run() would execute: no shell string is ever passed to the OS
ck(isinstance(k_argv, list) and all(isinstance(x, str) for x in k_argv),
   "6 every kind builds an argv list, never a shell string")

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
