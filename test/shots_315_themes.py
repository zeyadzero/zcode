"""3.15.0: main editor view in every theme (contrast audit visual proof)."""
import os
import sys
import time
import tempfile

sys.path.insert(0, "src")
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp(prefix="zc-shots314-")
from PyQt5.QtWidgets import QApplication
from PyQt5.QtCore import QSettings

app = QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402

tmp = tempfile.mkdtemp(prefix="zc-shot314-")
py = os.path.join(tmp, "demo.py")
open(py, "w").write(
    'import sys\n\n\n# greet the world\ndef main(name: str) -> int:\n'
    '    msg = f"hello {name}"  # f-string\n'
    '    for i in range(3):\n        print(msg, i, None, True)\n'
    '    return 42 if name else -1\n\n\nif __name__ == "__main__":\n    main("zeyad")\n')
yml = os.path.join(tmp, "docker-compose.yml")
open(yml, "w").write(
    'services:\n  web:\n    image: nginx:latest\n    ports:\n      - "8080:80"\n'
    '  db:\n    image: postgres:16\n    environment:\n      POSTGRES_PASSWORD: secret\n')
md = os.path.join(tmp, "README.md")
open(md, "w").write(
    '# Z Code\n\n**Bold** and *italic* with `inline code`.\n\n'
    '- item one\n- item two\n\n> a quote\n\n```python\nprint("code block")\n```\n')

from zcode.theme import THEMES as _T
THEMES = list(_T.keys())

# one window per theme costs ~8 s (a full MainWindow build each time), so a slice can be run
# per call: ZC_315_THEMES="0:6" renders themes [0:6] and keeps the same file numbering
_slice = os.environ.get("ZC_315_THEMES")
_rng = range(len(THEMES))
if _slice:
    _a, _, _b = _slice.partition(":")
    _rng = range(int(_a), int(_b) if _b else len(THEMES))
for i in _rng:
    theme = THEMES[i]
    st = QSettings("Zeyad", "Z Code")
    st.setValue("theme_name", theme)
    st.sync()
    w = MainWindow(tmp)
    w.resize(1500, 900)
    w.show()
    w.open_path(py)
    w.open_path(yml)
    w.open_path(md)
    from PyQt5.QtWidgets import QDockWidget
    from PyQt5.QtCore import Qt
    for d in w.findChildren(QDockWidget):
        title = d.windowTitle()
        if "File" in title or "ملف" in title:
            w.resizeDocks([d], [200], Qt.Horizontal)
        elif "DevOps" in title:
            w.resizeDocks([d], [420], Qt.Horizontal)
    for _ in range(12):
        time.sleep(0.1)
        app.processEvents()
    w.open_path(yml)  # after lazy extras settle, make the code editor current
    for _ in range(4):
        time.sleep(0.1)
        app.processEvents()
    shot = "/downloads/72-theme%02d-%s.png" % (i + 1, theme.replace(" ", "").lower())
    w.grab().save(shot)
    print(shot, os.path.getsize(shot))
    w.close()
    app.processEvents()
print("done")
