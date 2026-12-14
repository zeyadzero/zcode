"""About dialog and runtime dialogs show exactly one language."""
import os
import sys, sys, tempfile, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("XDG_CONFIG_HOME", tempfile.mkdtemp(prefix="zc-ab-"))
from PyQt5.QtWebEngineWidgets import QWebEngineView
from PyQt5.QtWidgets import QApplication, QMessageBox, QDialog, QLabel
from PyQt5.QtCore import QTimer
app = QApplication([])
from zcode.i18n import install_guards, apply_language, AR_RE
install_guards()
from zcode.mainwindow import MainWindow
w = MainWindow(None); w.show()
fails = []
texts = {}
def grab(lang):
    def f():
        for b in app.topLevelWidgets():
            # About is a QDialog since the brand work (3.90.x): its text is the labels it holds
            if isinstance(b, QDialog) and b.isVisible():
                texts[lang] = "\n".join(l.text() for l in b.findChildren(QLabel) if l.text())
                if os.environ.get("SHOT"):
                    b.grab().save(os.environ["SHOT"] % lang)
                b.close()
    return f
for lang in ("en", "ar"):
    w.lang = lang; apply_language(w, lang)
    QTimer.singleShot(400, grab(lang)); w._about()
en, ar = texts.get("en", ""), texts.get("ar", "")
if AR_RE.search(en) or "|" in en: fails.append(("en has arabic", en))
if "DevOps IDE" not in en or "Developed by Eng. Zeyad Hossam" not in en: fails.append(("en text", en))
if re.search(r"\b(smart|completion|terminal|tools)\b", ar): fails.append(("ar has english words", ar))
# runtime dialog guard
QTimer.singleShot(300, lambda: [b.close() for b in app.topLevelWidgets() if isinstance(b, QMessageBox)])
b = QMessageBox(); b.setText("Hello | مرحبا")
if "|" in b.text() or ("Hello" in b.text() and AR_RE.search(b.text())): fails.append(("QMessageBox.setText not guarded", b.text()))
print("FAILS:", fails or "none")
# a test that prints its failures and exits 0 cannot fail (row 320 class)
sys.exit(1 if fails else 0)
