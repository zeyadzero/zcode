"""Row 254 frame: the crash box - the app's dialog with a scrollable, selectable log."""
import os, sys, tempfile, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
os.environ["HOME"] = tempfile.mkdtemp(prefix="zc_crash_")
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
from PyQt5.QtWidgets import QApplication
app = QApplication([])
from zcode import i18n, confirm
from PyQt5.QtWidgets import QWidget
win = QWidget(); i18n.apply_language(win, "ar", app)
# the app applies its sheet per top-level window; without it this frame showed a dialog in
# the platform's light colours that no user ever sees
from zcode.theme import set_root_qss, app_palette, set_language_font, qss
from zcode import mainwindow as _mw
_name = _mw.DEFAULT_THEME
app.setPalette(app_palette(_name))
set_language_font("ar")
set_root_qss(win, qss(_name))
text = ("Traceback (most recent call last):\n"
        '  File "/opt/z-code/zcode/main.py", line 208, in <module>\n'
        "    from zcode import msgbox\n"
        "ImportError: cannot import name 'msgbox' from 'zcode'\n")
d = confirm.TextNoticeDialog(win, "Z Code can't start | Z Code مش قادر يبدأ", text,
                             footer="السجل: " + confirm.ltr("/home/zeyad/.zcode/zcode.log"))
d.show()
for _ in range(30):
    app.processEvents(); time.sleep(0.02)
subprocess.run(["scrot", "-o", "/downloads/reports/r151-crash-box-ar.png"])
print("frame /downloads/reports/r151-crash-box-ar.png")
print("title:", d.windowTitle())
print("log line:", d.body_text_raw)
print("text field:", d.text_edit.toPlainText().splitlines()[0][:50])
print("button:", d.ok_btn.text(), "| default:", d.ok_btn.isDefault())
os._exit(0)
