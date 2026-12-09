"""smoke_3774: honest 'not installed' panels (PATH emptied so the tools really are missing), git-128 status text, no brand in
generated files, generator dialog language, LSP actions on an untitled file. Frames /downloads/review/missing_*.png"""
import os, sys, tempfile, faulthandler, re
faulthandler.dump_traceback_later(80, exit=True)
HOME = tempfile.mkdtemp(prefix="zc_home_"); os.environ["HOME"] = HOME
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PyQt5.QtWidgets import QApplication, QDialog, QInputDialog, QLabel
app = QApplication(sys.argv)
from zcode.i18n import install_guards; install_guards()
bad = []
def chk(c, m):
    print(("PASS " if c else "FAIL ") + m); sys.stdout.flush()
    if not c: bad.append(m)
import shutil
real_which = shutil.which
EMPTY = tempfile.mkdtemp()
os.environ["PATH"] = EMPTY      # docker, aws, wg, crontab truly absent for the panels below
from zcode import panels, cronpanel, certpanel, busy
def labels(w): return [l for l in w.findChildren(QLabel) if l.text()]
BIDI = dict.fromkeys(map(ord, "\u200e\u200f\u202a\u202b\u202c\u202d\u202e"), None)
def flat(s):
    """Arabic text isolates each Latin run with LRM marks, so "aws cli" is not a contiguous
    substring there even though the words are right; search the text without the marks."""
    return s.translate(BIDI)
for lang in ("en", "ar"):
    from zcode import i18n; i18n._CURRENT = lang
    d = panels.DockerPanel(); d.resize(380, 400); d.show(); app.processEvents()
    c = cronpanel.CronPanel(); c.resize(380, 300); c.show()
    wg = certpanel.WireGuardPage(); wg.resize(380, 400); wg.show()
    aws = panels.AWSPanel(); aws.resize(380, 500); aws.show(); app.processEvents()
    for nm, w, key in (("docker", d, "Docker"), ("cron", c, "crontab"), ("wireguard", wg, "wireguard-tools"), ("aws", aws, "aws cli")):
        ls = [l for l in labels(w) if key in flat(l.text()) and ("not installed" in flat(l.text()) or "غير مثبّت" in flat(l.text()) or " | " in flat(l.text()))]
        chk(ls and ls[0].wordWrap(), "%s/%s: not-installed text present and wraps" % (nm, lang))
        if ls:
            t = ls[0].text()
            chk(" | " not in t and ("غير مثبّت" in t if lang == "ar" else "not installed" in t), "%s/%s: one language, says not installed: %r" % (nm, lang, t[:70]))
            chk(ls[0].heightForWidth(ls[0].width()) <= ls[0].height() + 4 or ls[0].sizeHint().width() <= w.width(), "%s/%s: not clipped at 380px" % (nm, lang))
        w.grab().save("/downloads/review/missing_%s_%s.png" % (nm, lang))
# git exit 128 -> friendly status, raw text kept
import zcode.i18n as _i0
_i0._CURRENT = "en"
t = busy._failed_text(128, "git log --all")
chk("not a Git repository" in t and "128" not in t and any("exit 128" in r for r in busy.RAW_LOG) and "exit 128" in open(HOME + "/.config/zcode/command.log").read(), "git 128: friendly text in status, raw kept in RAW_LOG + command.log: %r" % t)
import zcode.i18n as _i
_i._CURRENT = "ar"
_ta = busy._failed_text(128, "git log --all")
chk("ليس مستودع Git" in _ta and " | " not in _ta and "not a Git" not in _ta, "git 128 in AR is one language: %r" % _ta)
_i._CURRENT = "en"
chk("exit 2" in busy._failed_text(2, "ls /nope") and "exit 2" in busy._failed_text(2, "ls /nope"), "other failures keep the exit code")
# brand-free generated content
from zcode import iacgen, completion
y = iacgen.ansible_playbook()
txt = y if isinstance(y, str) else "\n".join(y)
chk("Zeyad" not in txt and "zeyad" not in txt.lower(), "ansible generator output has no brand/user name")
chk(not any("Zeyad" in s for s in completion.TEMPLATES.get("dockerfile", [])), "dockerfile completion templates have no brand")
w = None
os.environ["PATH"] = "/usr/bin:/bin"
from zcode.mainwindow import MainWindow
w = MainWindow(); w._offer_recovery = lambda: None; w.recovery.clear_all(); w.show(); w.set_language("en"); app.processEvents()
seen = []
QDialog.exec_ = lambda self, *a: (seen.append((self.windowTitle(), self.labelText() if hasattr(self, "labelText") else "")), 0)[1]
w.run_generator({"filename": "x.txt", "body": "b"})
chk(seen and seen[0] == ("Generate", "directory:"), "generator dialog in EN is English only: %r" % (seen,))
w.new_tab(None, "x=1\n", "t.py"); w.statusBar().clearMessage()
w._lsp_format(); chk("save the file first" in w.statusBar().currentMessage(), "Format Document on untitled says why: " + w.statusBar().currentMessage())
w.statusBar().clearMessage(); w._lsp_rename(); chk("save the file first" in w.statusBar().currentMessage(), "Rename on untitled says why")
w.statusBar().clearMessage(); w._lsp_hover(w.current_editor()); chk("save the file first" in w.statusBar().currentMessage(), "Symbol Help on untitled says why")
w.recovery.clear_all()
print("FAILS", len(bad), bad); sys.stdout.flush(); os._exit(1 if bad else 0)
