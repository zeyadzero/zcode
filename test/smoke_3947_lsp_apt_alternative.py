"""Row 71: a language server whose hint is an apt line offers that line as a button.

clangd's record carries hint="sudo apt install clangd". The panel's own Install
downloads a release zip, so the apt line the hint names was only a tooltip: a
user who wanted the distro package had to retype it. The panel must show the
line as a button while that server is missing, and must not show it for a
server whose hint is not an apt line.
"""
import os, sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "test"))

from PyQt5.QtWidgets import QApplication, QMainWindow

app = QApplication([])
from zcode import i18n, lspmanager, lspregistry as R
import installcheck

lspmanager.R.installed = lambda key: False   # nothing installed, so every row is "missing"


class _Sig(object):
    def connect(self, *a, **k):
        pass


class _Bridge(object):
    def __getattr__(self, name):
        return _Sig()


class Stub(QMainWindow):
    _lsp_bridge = _Bridge()

    def __getattr__(self, name):
        if name.startswith("_lsp"):
            return {}
        raise AttributeError(name)


fails = 0


def check(cond, msg):
    global fails
    if not cond:
        print("FAIL " + msg)
        fails += 1


dlg = lspmanager.LspManagerDialog(Stub())
dlg.show()
app.processEvents()


def pick(key):
    dlg.table.setCurrentCell(dlg.keys.index(key), 0)
    app.processEvents()
    return getattr(dlg, "_apt_btn", None)


btn = pick("cpp")
check(btn is not None, "cpp/clangd is missing and its hint is an apt line, but no button is offered")
if btn is not None:
    check(btn.toolTip().strip() == "sudo apt install clangd",
          "button tooltip is %r, expected the exact apt line" % btn.toolTip())
    check(btn.text() != dlg.btn_install.text(),
          "apt button reads %r, the same as the panel's own Install button" % btn.text())
    check(installcheck.on_screen(dlg, btn),
          "apt button is not on screen inside the panel: %s" % (installcheck.where(dlg, btn),))

# clicking it must open the install dialog with exactly that line, not a copy of it
from zcode import cliwidgets
opened = []
cliwidgets._open_install = lambda parent, hint: opened.append((parent, hint))
if btn is not None:
    btn.click()
    app.processEvents()
    check(len(opened) == 1, "clicking the apt button opened %d install dialogs, expected 1" % len(opened))
    if opened:
        check(opened[0][1] == "sudo apt install clangd",
              "the dialog was handed %r, expected the exact line" % (opened[0][1],))
        check(opened[0][0] is dlg, "the dialog's parent is not the LSP panel")

npm_key = next(k for k in dlg.keys if str(R.SERVERS[k].get("hint", "")).startswith("npm "))
btn2 = pick(npm_key)
check(btn2 is None or not btn2.isVisible(),
      "%s has an npm hint but an apt button is visible" % npm_key)

print("%d checks, %d failed" % (3 if btn is None else 8, fails))
sys.exit(1 if fails else 0)
