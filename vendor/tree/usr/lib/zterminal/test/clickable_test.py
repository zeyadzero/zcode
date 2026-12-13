#!/usr/bin/env python3
"""0.9.173: the Ctrl+click matcher, without GTK.

Every case is a line of terminal output and the tokens a Ctrl+click should
open. The matcher lives in clickable.py so this test needs no display.
"""
import os
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gate

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import clickable

GREEN = RED = 0


def check(name, got, want):
    global GREEN, RED
    if got == want:
        GREEN += 1
        print("PASS %s" % name)
    else:
        RED += 1
        print("FAIL %s\n  got  %r\n  want %r" % (name, got, want))


def kinds(line):
    return [(k, t) for k, t in clickable.find_clickable(line)]


# 1. a URL with a sentence period: the period is not part of the link
check("url keeps its slashes, drops the full stop",
      kinds("open https://tabby.sh/docs now."),
      [("url", "https://tabby.sh/docs")])

# 2. a bare IPv4 with a port
check("bare ip with port",
      kinds("listening on 10.0.0.5:8080"),
      [("ip", "10.0.0.5:8080")])

# 3. a bare IPv4 without a port
check("bare ip without port",
      kinds("ping 192.168.1.20 ok"),
      [("ip", "192.168.1.20")])

# 4. an absolute path with a trailing comma
check("absolute path, comma dropped",
      kinds("wrote /var/log/zterminal.log, done"),
      [("path", "/var/log/zterminal.log")])

# 5. a home path keeps its tilde
check("home path keeps the tilde",
      kinds("saved to ~/Downloads/report.pdf"),
      [("path", "~/Downloads/report.pdf")])

# 6. a relative path with a dot prefix
check("dot-relative path",
      kinds("see ./build/out.bin"),
      [("path", "./build/out.bin")])

# 7. a path inside a URL is not reported twice
check("url is one token, not a url plus a path",
      kinds("see https://tabby.sh/docs/install"),
      [("url", "https://tabby.sh/docs/install")])

# 8. a closing bracket after a path is dropped
check("closing bracket dropped",
      kinds("(at /etc/zterminal/config.json)"),
      [("path", "/etc/zterminal/config.json")])

# 9. prose with nothing openable
check("plain prose yields nothing",
      kinds("nothing to open on this line at all"),
      [])

# 10. two tokens on one line keep reading order
check("two tokens in order",
      kinds("/tmp/a.txt and /tmp/b.txt"),
      [("path", "/tmp/a.txt"), ("path", "/tmp/b.txt")])

sys.exit(_gate.finish("clickable_test", GREEN + RED, RED))
sys.exit(1 if RED else 0)
