"""The AI panel reads a key from local settings, and says "needs a key" when there is none.

Reading only: nothing on this path saves a key, so the settings file must not
change when a key is read. (The settings dialog stores one only when the user
presses Save - that path is covered by smoke_3740_ai_ui.)
Run: DISPLAY=:99 python3 test/smoke_AIKEY_needs_key.py
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
CFG = tempfile.mkdtemp(prefix="aikey-cfg-")
os.environ["XDG_CONFIG_HOME"] = CFG
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.pop("ZC_AI_KEY", None)

from PyQt5.QtCore import QSettings
from PyQt5.QtWidgets import QApplication, QWidget

app = QApplication.instance() or QApplication([])

from zcode import ai
from zcode.mainwindow import MainWindow

CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append((name, bool(ok), detail))


def find_panel(w):
    """The AI tab widget, or any child of it that can refresh the status line."""
    names = ("AI", "الذكاء الاصطناعي")
    for i in range(w.tools_tabs.count()):
        if w.tools_tabs.tabText(i) in names:
            top = w.tools_tabs.widget(i)
            if hasattr(top, "_refresh_status"):
                return top
            for c in top.findChildren(QWidget):
                if hasattr(c, "_refresh_status"):
                    return c
    return None


def status_of(panel):
    return (panel.status.text() or "")


w = MainWindow()
w.resize(1200, 760)
w.show()
app.processEvents()
w._lazy_extras()
app.processEvents()

panel = find_panel(w)
check("the AI panel was found", panel is not None)

if panel is not None:
    w.set_language("ar")
    app.processEvents()
    # 1. nothing anywhere -> an explicit "needs a key", naming both places
    ai.clear_api_key()
    panel._refresh_status()
    st_text = status_of(panel)
    check("with no key the status says it needs a key",
          "يحتاج مفتاحًا" in st_text, st_text[:80])
    check("the no-key status names both places to put it",
          "ZC_AI_KEY" in st_text and "ai/api_key" in st_text, st_text[:120])
    check("with no key the session really has no key", not ai.has_api_key())

    # 2. the environment variable is read
    os.environ["ZC_AI_KEY"] = "sk-from-env-123"
    ai.clear_api_key()
    panel._refresh_status()
    check("ZC_AI_KEY is read into the session", ai.api_key() == "sk-from-env-123", ai.api_key())
    check("the status then says ready and where the key came from",
          "جاهز" in status_of(panel) and "الإعدادات المحلية" in status_of(panel),
          status_of(panel)[:110])
    os.environ.pop("ZC_AI_KEY", None)

    # 3. the settings entry is read too, and reading it changes nothing on disk
    st = QSettings("Zeyad", "Z Code")
    st.setValue("ai/api_key", "sk-from-settings-456")
    st.sync()
    cfg_file = st.fileName()
    before = open(cfg_file, "rb").read() if os.path.exists(cfg_file) else b""
    ai.clear_api_key()
    panel._refresh_status()
    check("the ai/api_key setting is read into the session",
          ai.api_key() == "sk-from-settings-456", ai.api_key())
    after = open(cfg_file, "rb").read() if os.path.exists(cfg_file) else b""
    check("reading a key never rewrites the settings file", before == after,
          "%d -> %d bytes" % (len(before), len(after)))

    # 4. english side of the same state
    st.remove("ai/api_key")
    st.sync()
    ai.clear_api_key()
    w.set_language("en")
    app.processEvents()
    panel._refresh_status()
    check("in english the no-key state still says a key is needed",
          "Needs a key" in status_of(panel), status_of(panel)[:80])

bad = [c for c in CHECKS if not c[1]]
for name, ok, detail in CHECKS:
    print(("PASS " if ok else "FAIL ") + name + ((" :: " + detail) if (detail and not ok) else ""))
print("--- %d checks, %d failed" % (len(CHECKS), len(bad)))
sys.exit(1 if bad else 0)
