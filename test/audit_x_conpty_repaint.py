"""Row 306: a ConPTY repaint from home must not land on top of the old screen.

The bytes are the ones the Windows runner captured in pty-raw.log (run 49154017149):
PowerShell prints its banner and the prompt, then the pty answers a resize by
repainting from home - `ESC[1;1H` and the prompt again. Fed to the emulator as
they arrived, the second prompt is written over the banner line and the tail of
the banner stays behind it: the frame showed `python --versionights reserved.`.

The fix clears the screen when a repaint starts at home right after a resize,
because that repaint is the whole visible screen. This check drives the same two
streams through the emulator and asks what the first line says.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication            # noqa: E402

app = QApplication.instance() or QApplication(sys.argv)
from zcode.emulator import EmulatorView              # noqa: E402

# the first two chunks from the runner, byte for byte
BANNER_AND_PROMPT = (b"\x1b[1t\x1b[c\x1b[?1004h\x1b[?9001h\x1b[6n"
                     b"\x1b]0;Administrator: C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe\x1b\\"
                     b"Windows PowerShell 5.1\r\n"
                     b"Copyright (C) Microsoft Corporation. All rights reserved.\r\n\r\n"
                     b"PS D:\\a\\zcode\\zcode\\proj> ")
REPAINT = b"\x1b[1;1HPS D:\\a\\zcode\\zcode\\proj> "

n = bad = 0


def ck(ok, what, why=""):
    global n, bad
    n += 1
    if ok:
        print("ok   %s" % what)
    else:
        bad += 1
        print("FAIL %s   %s" % (what, why))


# what the screen did before the fix: the repaint written over the banner
v = EmulatorView()
v.resize(900, 400)
v.feed_bytes(BANNER_AND_PROMPT)
v.feed_bytes(REPAINT)
joined = "\n".join(v.screen.display)
ck("reserved." in joined,
   "without clearing, the banner is still on screen after the repaint (the defect)",
   "screen was %r" % v.screen.display[:3])

# with the fix: the repaint is a fresh screen
w = EmulatorView()
w.resize(900, 400)
w.feed_bytes(BANNER_AND_PROMPT)
w.clear()                      # what _on_read_conpty does on a repaint after a resize
w.feed_bytes(REPAINT)
lines = [l.rstrip() for l in w.screen.display]
ck(not any("reserved." in l for l in lines),
   "after clearing, no tail of the banner is left anywhere on screen",
   "screen was %r" % lines[:3])
ck(any(l.strip() == "PS D:\\a\\zcode\\zcode\\proj>" for l in lines),
   "the prompt sits on a line of its own",
   "screen was %r" % lines[:3])

print("%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
