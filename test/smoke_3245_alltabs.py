"""3.24.5 all-tabs audit:
1) every tools/bottom tab in BOTH languages: no wrong-language text (reuses
   smoke_313 ALLOW), no blank panel (visible text or enabled controls);
2) white-gap pixel audit: in dark themes, no tab page may be a big pure-white
   area (>4% near-white pixels) - those are unstyled widgets.
Run: xvfb-run -a -s "-screen 0 1366x768x24" python3 test/smoke_3245_alltabs.py
"""
import os, re, sys, tempfile, time

# pages here include WebEngine (Browser, Web preview); offscreen cannot render those,
# so run on a real display when one is given and only fall back to offscreen
if not os.environ.get("DISPLAY"):
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, "src")
from PyQt5.QtWidgets import (QApplication, QLabel, QAbstractButton, QGroupBox,
                             QLineEdit, QComboBox)
from PyQt5.QtGui import QImage, QColor

app = QApplication([])

# reuse the allowlist from smoke_313
src = open("test/smoke_313_i18n.py").read()
exec(src[:src.index("fails = []")])

from zcode.i18n import install_guards
install_guards()  # production installs these in main(); tests must too
from zcode.mainwindow import MainWindow
from zcode.i18n import apply_language, AR_RE
from zcode.theme import THEMES, is_dark, set_current

w = MainWindow()
w.resize(1366, 768)
w.show()
w._lazy_extras()
app.processEvents()
try:
    w.db_panel._reload()
    w.netlab_panel.load_demo()
except Exception:
    pass
app.processEvents()

fails = []


def page_text(page):
    """All user-visible text inside a tab page."""
    out = []
    from PyQt5.QtWidgets import QTreeWidget as _QTW
    if isinstance(page, _QTW) and page.headerItem() is not None:
        hi = page.headerItem()
        out.extend(hi.text(c) for c in range(page.columnCount()) if hi.text(c).strip())
    for lab in page.findChildren(QLabel):
        if lab.isVisibleTo(page) and lab.text().strip():
            out.append(lab.text())
    for b in page.findChildren(QAbstractButton):
        if b.isVisibleTo(page) and b.text().strip():
            out.append(b.text())
    for g in page.findChildren(QGroupBox):
        if g.isVisibleTo(page) and g.title().strip():
            out.append(g.title())
    for le in page.findChildren(QLineEdit):
        if le.isVisibleTo(page) and le.placeholderText().strip():
            out.append(le.placeholderText())
    from PyQt5.QtWidgets import QPlainTextEdit, QTreeWidget
    for twd in page.findChildren(QTreeWidget):
        hi = twd.headerItem()
        if hi is not None:
            out.extend(hi.text(c) for c in range(twd.columnCount()) if hi.text(c).strip())
    for pte in page.findChildren(QPlainTextEdit):
        if pte.isVisibleTo(page) and pte.placeholderText().strip():
            out.append(pte.placeholderText())
    return out


def enabled_controls(page):
    n = 0
    for b in page.findChildren(QAbstractButton):
        if b.isVisibleTo(page) and b.isEnabled():
            n += 1
    for le in page.findChildren(QLineEdit):
        if le.isVisibleTo(page) and le.isEnabled():
            n += 1
    for cb in page.findChildren(QComboBox):
        if cb.isVisibleTo(page) and cb.isEnabled():
            n += 1
    return n


ALLOW = re.compile(ALLOW.pattern + "|Zeyad DevOps Command|Zeyad|DevOps|Command", ALLOW.flags)


def latin_residual(t):
    t_scan = re.sub(r"\\[A-Za-z]", "", t)
    t_scan = re.sub(r"/[\w.\-/]+", " ", t_scan)
    t_scan = ALLOW.sub(" ", t_scan)
    words = [x for x in re.findall(r"[A-Za-z][A-Za-z0-9+.#_-]*", t_scan) if len(x) > 1]
    return [x for x in words if not ALLOW.search(x)]


# ---- part 1: language + blank audit in EN and AR -------------------------
for lang in ("en", "ar"):
    w.set_language(lang); apply_language(w, lang); w._apply_lang_extras()
    app.processEvents()
    for tabs_name in ("tools_tabs", "bottom_tabs"):
        tabs = getattr(w, tabs_name)
        for i in range(tabs.count()):
            tabs.setCurrentIndex(i)
            app.processEvents()
            page = tabs.currentWidget()
            title = tabs.tabText(i)
            texts = page_text(page)
            joined = " ".join(texts)
            has_ar = bool(AR_RE.search(joined))
            residual = []
            for t in texts:
                residual += latin_residual(t)
            if lang == "en" and has_ar:
                fails.append("EN tab %s/%s has Arabic: %s" % (tabs_name, title, joined[:80]))
            if lang == "ar" and residual:
                fails.append("AR tab %s/%s has untranslated Latin %s: %s"
                             % (tabs_name, title, sorted(set(residual))[:6], joined[:80]))
            total_chars = sum(len(t) for t in texts)
            if total_chars < 10 and enabled_controls(page) < 2:
                fails.append("BLANK? %s tab %s/%s: %d chars, %d controls"
                             % (lang, tabs_name, title, total_chars, enabled_controls(page)))

# ---- part 2: white-gap pixel audit over all themes ------------------------
w.set_language("en")
app.processEvents()
os.makedirs("/tmp/wg3245", exist_ok=True)
def pump(sec=.12):
    t = time.time()
    while time.time() - t < sec:
        app.processEvents()

from PyQt5.QtCore import QPoint, QRect, Qt
# optional slice for slow sandboxes: ZC_3245_THEMES="0:6" runs themes [0:6]
_slice = os.environ.get("ZC_3245_THEMES")
THEMES_RUN = list(THEMES)
if _slice:
    a, _, b = _slice.partition(":")
    THEMES_RUN = list(THEMES)[int(a):int(b) if b else None]
for theme_name in THEMES_RUN:
    print("theme:", theme_name, flush=True)
    dark = is_dark(theme_name)
    w.apply_theme(theme_name)
    pump(.3)
    set_current(theme_name)
    for tabs_name in ("tools_tabs", "bottom_tabs"):
        tabs = getattr(w, tabs_name)
        for i in range(tabs.count()):
            tabs.setCurrentIndex(i)
            pump(.06)
            page = tabs.currentWidget()
            full = w.grab().toImage().convertToFormat(QImage.Format_RGB32)
            tl = page.mapTo(w, QPoint(0, 0))
            r = QRect(tl, page.size()).intersected(full.rect())
            if r.isEmpty():
                continue
            img = full.copy(r)
            if img.width() < 50 or img.height() < 50:
                continue
            white = 0
            total = 0
            lum_sum = 0.0
            # sample every 3rd pixel, exactly: a nearest-neighbour 1/3 reduction keeps the
            # real pixel values and cuts the Python loop 9x (896 grabs x 1M pixels was the hang)
            img = img.scaled(max(1, img.width() // 3), max(1, img.height() // 3),
                             Qt.IgnoreAspectRatio, Qt.FastTransformation)
            for y in range(img.height()):
                for x in range(img.width()):
                    c = QColor(img.pixel(x, y))
                    total += 1
                    lum = (0.2126 * c.red() + 0.7152 * c.green() + 0.0722 * c.blue()) / 255.0
                    lum_sum += lum
                    if c.red() >= 245 and c.green() >= 245 and c.blue() >= 245:
                        white += 1
            frac = white / float(total or 1)
            mean_lum = lum_sum / float(total or 1)
            if dark and frac > 0.04:
                tag = "%s-%s-%s" % (theme_name.replace(" ", "_"), tabs_name, i)
                img.save("/tmp/wg3245/%s.png" % tag)
                fails.append("WHITE-GAP %s tab %s/%s: %.1f%% near-white (saved /tmp/wg3245/%s.png)"
                             % (theme_name, tabs_name, tabs.tabText(i), frac * 100, tag))
            if not dark and mean_lum < 0.45 and img.width() > 400:
                # light theme page that renders mostly dark = unstyled dark hole
                tag = "%s-%s-%s" % (theme_name.replace(" ", "_"), tabs_name, i)
                img.save("/tmp/wg3245/%s.png" % tag)
                fails.append("DARK-HOLE %s tab %s/%s: mean luminance %.2f (saved /tmp/wg3245/%s.png)"
                             % (theme_name, tabs_name, tabs.tabText(i), mean_lum, tag))

print("tabs per language:", w.tools_tabs.count() + w.bottom_tabs.count(), "themes:", len(THEMES))
for f in fails[:30]:
    print("FLAG", f)
print("total flagged:", len(fails))
print("ok - all tabs bilingual and finished" if not fails else "FAIL - %d" % len(fails))
sys.exit(1 if fails else 0)
