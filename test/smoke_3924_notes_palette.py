"""Row 39 / R35e: the notes commands appear in the palette only with a library open."""
import os
import shutil
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

app = QApplication.instance() or QApplication([])

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


# the real window, because the palette is built inside it
from zcode.mainwindow import MainWindow  # noqa: E402

win = MainWindow()

root = tempfile.mkdtemp(prefix="vault-pal-")
try:
    check("no commands before a library is open", win._notes_commands() == [], str(win._notes_commands()))

    open(os.path.join(root, "alpha.md"), "w", encoding="utf-8").write("# alpha\n")
    win.notes_vault.set_root(root)
    cmds = win._notes_commands()
    labels = [c[0] for c in cmds]
    check("three notes commands with a library open", len(cmds) == 3, str(labels))
    check("open-a-note is one of them", any("open a note" in l for l in labels), str(labels))
    check("today's note is one of them", any("today's note" in l for l in labels), str(labels))
    check("template is one of them", any("from template" in l for l in labels), str(labels))
    check("each command is callable", all(callable(c[2]) for c in cmds))

    # the real palette list must contain them
    from zcode.palette import CommandPalette  # noqa: E402
    p = CommandPalette(win, win._notes_commands())
    texts = [p.list.item(i).text() for i in range(p.list.count())]
    p.close()
    check("the palette lists them", any("today's note" in t for t in texts), str(texts))
finally:
    shutil.rmtree(root, ignore_errors=True)

print("\n%d checks, %d failed" % (len(ran), len(fails)))
sys.exit(1 if fails else 0)
