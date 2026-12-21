"""Row 523 frame: two fenced blocks in two languages, coloured in one Arabic window.

The frame answers one question: does a reader see the colour, with Arabic prose around the blocks
and an Arabic string inside the code, without the Arabic turning over (owner, 21 Dec 09:28).
"""
import os, sys, tempfile, subprocess, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_523_")
os.environ["XDG_CONFIG_HOME"] = os.path.join(os.environ["HOME"], ".config")
os.environ["USER"] = "zeyad"
os.environ["HOSTNAME"] = "zeyad-pc"
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication, QWidget, QVBoxLayout, QTabBar
app = QApplication([])
from zcode import i18n
from zcode.theme import qss
from zcode.vaultui import VaultPage

root = os.path.join(os.environ["HOME"], "vault")
os.makedirs(root, exist_ok=True)
note = os.path.join(root, "درس-الكود.md")
open(note, "w", encoding="utf-8").write(
    "# الكود في الصفحة\n\n"
    "البلوك اللي تحت مكتوب بايثون، وجواه سطر عربي بيتكتب زي ما هو.\n\n"
    "```python\n"
    "def read(path):\n"
    "    # الملف اتقرا كله\n"
    "    return open(path).read()\n"
    "```\n\n"
    "والبلوك اللي تحت SQL، وبرضه بيتلوّن بلغته.\n\n"
    "```sql\n"
    "select id, name from users where id = 3;\n"
    "```\n\n"
    "آخر سطر عادي.\n")

host = QWidget()
host.setStyleSheet(qss("z-dark"))
lay = QVBoxLayout(host)
page = VaultPage(root=root)
lay.setContentsMargins(0, 0, 0, 0)
lay.addWidget(page)
host.resize(1240, 1420)
host.show()
for _ in range(40):
    app.processEvents(); time.sleep(0.02)
page.open_note("درس-الكود.md")
if not getattr(page, "_preview_on", True):
    page.toggle_preview()
else:
    page.render_preview()
for _ in range(60):
    app.processEvents(); time.sleep(0.03)

FORBIDDEN = ("sandbox", "modal", "/root", "/tmp", "zcode@")
if os.environ.get("FRAME_EXTRA_FORBIDDEN"):
    FORBIDDEN = FORBIDDEN + (os.environ["FRAME_EXTRA_FORBIDDEN"],)


def frame_problems(widget):
    seen = []
    for w in [widget] + widget.findChildren(QWidget):
        if isinstance(w, QTabBar):
            seen.append(" ".join(w.tabText(i) for i in range(w.count())))
            continue
        t = ""
        for attr in ("text", "toPlainText"):
            if hasattr(w, attr):
                try:
                    t = getattr(w, attr)() or ""
                except Exception:
                    t = ""
                if t:
                    break
        if not t and hasattr(w, "page"):
            try:
                t = w.page().toPlainText()
            except Exception:
                t = ""
        if t:
            seen.append(t)
    blob = "\n".join(seen)
    return sorted({b for b in FORBIDDEN if b in blob})


problems = frame_problems(host)
if problems:
    print("REFUSED: the frame shows this machine, not the app:", ", ".join(problems))
    raise SystemExit(2)

out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/frame-523.png"


def shot(path):
    for _ in range(20):
        app.processEvents(); time.sleep(0.01)
    th = threading.Thread(target=lambda: subprocess.run(["scrot", "-o", path]))
    th.start(); th.join()
    for _ in range(10):
        app.processEvents(); time.sleep(0.01)


shot(out)
print("frame:", out, os.path.getsize(out), "bytes")
