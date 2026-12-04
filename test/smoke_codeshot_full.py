"""R52: the code screenshot holds the WHOLE file: 250 lines + one 600-char line + an Arabic line."""
import os, sys, tempfile
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from PyQt5.QtWidgets import QApplication
from zcode.mainwindow import MainWindow
from zcode import codeshot
app = QApplication(sys.argv)
w = MainWindow(); w.resize(1200, 800); w.show(); app.processEvents()
lines = ["LINE_%03d = %d  # first" % (i, i) if i else "FIRST_LINE = 0" for i in range(250)]
lines[100] = "long_value = '" + "abcdefghij" * 60 + "END_OF_LONG'"
lines[120] = "# تعليق عربي: مرحبا بالعالم"
lines[-1] = "LAST_LINE = 249"
src = "\n".join(lines) + "\n"
p = os.path.join(tempfile.mkdtemp(), "big.py"); open(p, "w").write(src)
w.open_path(p); app.processEvents()
ed = w.current_editor()
pm = codeshot.render_code_pixmap(ed, src, "python")
out = sys.argv[1] if len(sys.argv) > 1 else "/downloads/review/codeshot"
os.makedirs(out, exist_ok=True)
pm.save(os.path.join(out, "codeshot_full.png"), "PNG")
fs = os.path.getsize(os.path.join(out, "codeshot_full.png"))
i = codeshot.LAST_INFO
print("file lines:", len(lines), "| lines in image:", i["shown"], "of", i["lines"], "| image %dx%d px, png %.1f KB" % (pm.width(), pm.height(), fs / 1024))
ok = i["shown"] >= len(lines) and pm.height() > 250 * 14
print("PASS full file" if ok else "FAIL")
os._exit(0 if ok else 1)
