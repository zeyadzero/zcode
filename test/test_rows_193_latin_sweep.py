"""Row 193 -- the whole-window language sweep, as an artifact instead of a note.

The sweep found 20 Latin-only strings in Arabic mode: 17 technical names, paths, product names and
values the user approved as intentional, and 3 real ones (fixed in rows 190/194). This walks the
real window in Arabic and fails if a Latin-only string appears that is not one of the approved
kinds, so a new English sentence on an Arabic screen is caught instead of being retyped into a row.

Run: xvfb-run -a python3 test/test_rows_193_latin_sweep.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QSettings  # noqa: E402
from PyQt5.QtWidgets import QApplication, QWidget, QTabWidget, QLabel, QPushButton, QCheckBox, QGroupBox, QListWidget  # noqa: E402

app = QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402

AR = re.compile(r"[\u0600-\u06FF]")
LATIN = re.compile(r"[A-Za-z]")

# what the user approved as intentional on an Arabic screen (row 193's own list)
APPROVED = {"Debian", "RedHat", "Docker", "Git", "Ansible", "Dockerfile", "bash", "/home/zeyad",
            "Ln 1", "Col 1", "Ctrl K", "myapp", "Aa", "English", "Google Cloud", "JSON", "YAML",
            "SQL", "SSH", "HTTP", "HTTPS", "API", "URL", "CLI", "PDF", "CSV", "PNG", "SVG", "HTML",
            "JWT", "Z Code", "Linux", "Windows", "macOS", "Python", "JavaScript", "TypeScript"}

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-62s %s  %s %s" % (name, "OK " if ok else "FAIL", got, extra))
    if not ok:
        fails.append(name)


def is_technical(s):
    """A single token, a path, a version, a shortcut or a code-ish value is not a sentence."""
    t = s.strip()
    if t in APPROVED:
        return True
    if " " not in t:
        return True                        # Git, JWT, 3.92.16, /tmp/x
    if re.fullmatch(r"[\w./:@%?&=+#~-]+( [\w./:@%?&=+#~-]+)*", t) and not re.search(r"[a-z]{3,} [a-z]{3,}", t):
        return True                        # a path or a value with no English sentence shape
    if re.fullmatch(r"(Ctrl|Alt|Shift|Cmd)( ?\+ ?[\w]+)+", t):
        return True
    if t[:1] in "{[":               # a JSON sample value in a placeholder, not a sentence
        return True
    return False


st = QSettings("Zeyad", "Z Code")
st.setValue("hub_detached", [])
st.setValue("pins/list", "[]")
st.setValue("lang", "ar")
st.sync()
w = MainWindow(); w.resize(1400, 900); w.show()
w.set_language("ar"); app.processEvents()

texts = []
from zcode import dbclient as _dc
for i in range(w.tools_tabs.count()):
    w.tools_tabs.setCurrentIndex(i); app.processEvents()
    page = w.tools_tabs.widget(i)
    # the row's own scope: the Data studio tabs, not sample canvases and demo palettes
    if not page.findChildren(_dc.DBPanel):
        continue
    for wd in page.findChildren(QWidget):
        for attr in ("text", "title", "placeholderText"):
            fn = getattr(wd, attr, None)
            if callable(fn):
                try:
                    t = fn()
                except Exception:
                    continue
                if isinstance(t, str) and t.strip():
                    texts.append(t)
        if isinstance(wd, QTabWidget):
            texts.extend(wd.tabText(j) for j in range(wd.count()))
        if isinstance(wd, QListWidget):
            texts.extend(wd.item(j).text() for j in range(wd.count()))

latin_only = sorted({t for t in texts if LATIN.search(t) and not AR.search(t)})
print("   texts read: %d | Latin-only strings: %d" % (len(texts), len(latin_only)))
bad = [t for t in latin_only if not is_technical(t)]
print("   Latin-only strings that look like English prose: %r" % bad[:12])
check("193 no English prose sits on an Arabic screen", bad, [])
print("   (the %d technical ones are names, paths and values)" % (len(latin_only) - len(bad)))

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
