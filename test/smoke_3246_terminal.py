"""3.24.6 terminal freeze regression:
- typing into the PTY round-trips (bash echoes, screen shows it, no hang)
- batched renderer paints a full screen fast (per-cell drawText was the freeze)
- 500 keystrokes through keyPressEvent stay cheap
Run: xvfb-run -a -s "-screen 0 1366x768x24" python3 test/smoke_3246_terminal.py
"""
import os, sys, tempfile, time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, "src")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QKeyEvent
from PyQt5.QtCore import QEvent, Qt

app = QApplication([])
from zcode.terminal import PtyTerminal

fails = []


def check(name, cond):
    print(("ok  " if cond else "FAIL"), "-", name)
    if not cond:
        fails.append(name)


def pump(sec):
    t = time.time()
    while time.time() - t < sec:
        app.processEvents()


term = PtyTerminal(cwd="/tmp")
term.resize(900, 500)
term.show()
pump(1.2)  # let bash start and print its prompt

# 1) PTY roundtrip: a typed command must echo and run
term.write(b"echo ZC$((40+2))\r")
t = time.time()
seen = ""
while time.time() - t < 6:
    pump(.1)
    seen = term.view.toPlainText()
    if "ZC42" in seen:
        break
check("typed command echoes and runs (ZC42)", "ZC42" in seen)

# 2) 500 keystrokes through keyPressEvent: bytes emitted, no stall
sent = []
term.view.send.connect(lambda b: sent.append(b))
t0 = time.time()
for i in range(500):
    ch = chr(ord('a') + i % 26)
    ev = QKeyEvent(QEvent.KeyPress, ord(ch.upper()), Qt.NoModifier, ch)
    term.view.keyPressEvent(ev)
keys_ms = (time.time() - t0) * 1000
check("500 keyPressEvents emit 500 byte packets (%.0fms total)" % keys_ms,
      len(sent) == 500 and keys_ms < 1500)
pump(1.0)
term.write(b"\x03")  # Ctrl-C: don't leave the junk command running
term.write(b"clear\r")
pump(.8)

# 3) renderer speed on a busy screen (colors + full width lines)
line = b"\x1b[1;31mred\x1b[0m \x1b[32mgreen\x1b[0m " + b"x" * 150 + b"\r\n"
for _ in range(120):
    term.view.feed_bytes(line)
pump(.3)
term.view.resize(1200, 700)
pump(.2)
times = []
for _ in range(15):
    t0 = time.time()
    term.view.repaint()  # synchronous full paint
    app.processEvents()
    times.append((time.time() - t0) * 1000)
times.sort()
med = times[len(times) // 2]
check("full-screen paint median %.1fms < 60ms (was per-cell)" % med, med < 60)

# 4) scrolling output during paint stays responsive: 2000 lines burst
t0 = time.time()
big = b"\x1b[36mlog line\x1b[0m " + b"y" * 100 + b"\r\n"
for _ in range(2000):
    term.view.feed_bytes(big)
pump(.5)
burst_ms = (time.time() - t0) * 1000
check("2000-line burst fed+flushed in %.0fms < 3000ms" % burst_ms, burst_ms < 3000)

term.shutdown()
print("FAILS:", fails or "none")
sys.exit(1 if fails else 0)
