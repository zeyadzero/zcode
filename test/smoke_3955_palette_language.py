"""Row 88 / the naming rule: one language per label, never both together.

The owner objected to the Z Draw shapes palette showing «خدمة» next to
«Docker container» as if the translation stopped halfway. The rule he set:
a label that has a normal Arabic word is Arabic alone, a technical name
(Docker, K8s, Terraform, Git, SQL, JSON, YAML, PDF, SVG, HTML, API, SSH)
stays Latin alone, and no label ever carries both languages.

This walks the real palette in both languages and fails on any label that
still holds a "EN | AR" pair or mixes the two scripts.
"""
import os, re, sys
os.environ.setdefault("DISPLAY", ":99")
os.environ.setdefault("ZCODE_GUIDE_MODE", "0")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))
from PyQt5.QtWidgets import QApplication, QLabel, QListWidget
app = QApplication(sys.argv)
from zcode import i18n
from zcode.zdraw import DrawPanel

AR = re.compile(r"[\u0600-\u06FF]")
LAT = re.compile(r"[A-Za-z]{2,}")
fails = []
checks = 0
allowed = 0


def check(where, text, lang):
    global checks
    checks += 1
    if " | " in text:
        fails.append("%s: pair shown together: %r" % (where, text))
    if AR.search(text) and LAT.search(text):
        fails.append("%s: Arabic and Latin in one label: %r" % (where, text))
    if lang == "ar" and LAT.search(text) and not AR.search(text):
        pass  # a technical name alone is allowed by the rule
    if lang == "en" and AR.search(text):
        fails.append("%s: Arabic left in the English UI: %r" % (where, text))


def walk(lang):
    global allowed
    i18n._CURRENT = lang
    p = DrawPanel()
    p.resize(1200, 800)
    p.show()
    for _ in range(6):
        app.processEvents()
    # p.pal is the shapes library. findChild would hand back the icon pack list
    # first, which is why the first version of this test could not bite.
    pal = p.pal
    for i in range(pal.count()):
        check("%s palette item %d" % (lang, i), pal.item(i).text(), lang)
    for extra in p.findChildren(QListWidget):
        if extra is pal:
            continue
        for i in range(extra.count()):
            check("%s other list item %d" % (lang, i), extra.item(i).text(), lang)
    global allowed
    for lb in p.findChildren(QLabel):
        t = lb.text()
        if not t:
            continue
        if lb.objectName() == "licenses":
            # legal attribution: pack and licence ids are verbatim in both languages
            allowed += 1
            continue
        check("%s label %r" % (lang, t[:30]), t, lang)
    for i in range(p.side_tabs.count()):
        check("%s side tab %d" % (lang, i), p.side_tabs.tabText(i), lang)
    p.close()


for lang in ("ar", "en"):
    walk(lang)

print("--- %d checks, %d failed, %d legal-attribution label(s) allowed verbatim" % (checks, len(fails), allowed))
for f in fails:
    print("FAIL", f)
sys.exit(1 if fails else 0)
