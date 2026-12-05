"""Fail when a lazily-built page still shows a raw "EN | AR" pair.

Tool pages are built the first time their tab is shown, which can be after a
language switch. scrolltabs.retranslate_tree is supposed to split their labels;
this check proves it for every page in both languages.

Exit 0 clean, 1 with the offending widget texts listed.
"""
import os
import re
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from PyQt5.QtCore import QSettings  # noqa: E402
from PyQt5.QtWidgets import QApplication, QTabWidget, QWidget  # noqa: E402

AR = re.compile(r"[\u0600-\u06FF]")


def texts(w):
    out = []
    for name in ("text", "title", "placeholderText", "windowTitle"):
        fn = getattr(w, name, None)
        if callable(fn):
            try:
                t = fn()
            except Exception:
                continue
            if isinstance(t, str) and " | " in t and AR.search(t):
                out.append((type(w).__name__, name, t[:90]))
    return out


def scan(root):
    bad = []
    for w in root.findChildren(QWidget):
        bad.extend(texts(w))
    return bad


def main():
    app = QApplication(sys.argv[:1])
    from zcode.mainwindow import MainWindow

    st = QSettings("Zeyad", "Z Code")
    st.setValue("hub_detached", [])
    st.setValue("pins/list", "[]")
    w = MainWindow()
    w.show()
    problems = []
    for lang in ("en", "ar"):
        w.set_language(lang)
        app.processEvents()
        for i in range(w.tools_tabs.count()):
            w.tools_tabs.setCurrentIndex(i)
            app.processEvents()
            page = w.tools_tabs.widget(i)
            for tw in page.findChildren(QTabWidget):
                for k in range(tw.count()):
                    tw.setCurrentIndex(k)
                    app.processEvents()
            for cls, attr, t in scan(page):
                problems.append((lang, w.tools_tabs.tabText(i), cls, attr, t))
    seen = set()
    uniq = []
    for p in problems:
        key = (p[1], p[2], p[4])
        if key in seen:
            continue
        seen.add(key)
        uniq.append(p)
    if uniq:
        print("lazy_i18n_lint: %d raw pair(s) after a language switch" % len(uniq))
        for lang, tab, cls, attr, t in uniq[:40]:
            print("  [%s] %s :: %s.%s = %r" % (lang, tab, cls, attr, t))
        return 1
    print("lazy_i18n_lint: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
