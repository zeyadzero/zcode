"""Row 217 -- the 31 EN/AR pairs from the five batches, read back off the real widget tree.

The row's remaining gap: the frame proved two of the 31 pairs on screen and the other 29 rested on
the lints. This walks every tool tab and every inner tab in Arabic and in English, collects what the
widgets actually hold, and then asks, pair by pair, whether the Arabic half is on screen in Arabic
mode and the English half in English mode. Nothing here trusts a lint.

Run: xvfb-run -a python3 test/test_rows_217_pairs_on_screen.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QSettings  # noqa: E402
from PyQt5.QtWidgets import (QApplication, QTabWidget, QWidget, QListWidget,  # noqa: E402
                             QTableWidget, QAction)

app = QApplication([])
from zcode.mainwindow import MainWindow  # noqa: E402

AR = re.compile(r"[\u0600-\u06FF]")

# The 30 distinct pair literals added by the five batches the row names.
PAIRS = [
    "listen port: | منفذ الاستماع:",
    "peer pubkey: | مفتاح الطرف:",
    "datasource uid: | معرّف مصدر البيانات:",
    "YAML syntax check | فحص صيغة YAML",
    "document (JSON) | مستند (JSON)",
    "zoom reset 100% | إعادة التكبير ١٠٠٪",
    "schema error: %s | خطأ في المخطط: %s",
    "USE failed: %s | فشل USE: %s",
    "+%d / -%d / %d unchanged lines | +%d / -%d / %d سطر بدون تغيير",
    "HTTP %d — %d bytes | HTTP %d — %d بايت",
    "error: %s | خطأ: %s",
    "method (btree/hash/gin) | الطريقة (btree/hash/gin)",
    "* = all namespaces | * = كل النطاقات",
    "up ✓ | شغّال ✓",
    "down ✗ | واقف ✗",
    "→ %s → %s (ttl %s) | → %s → %s (مدة %s)",
    "✓ deliver at %s | ✓ يوصل عند %s",
    "✗ drop at %s (%s) | ✗ يسقط عند %s (%s)",
    "✗ loop at %s | ✗ لفة عند %s",
    "Root | الجذر",
    "input: a URL or text, or key=value lines for join | المدخل: رابط أو نص، أو أسطر key=value للدمج",
    "Subject: %s\\nIssuer: %s\\nValid: %s → %s  %s | الموضوع: %s\\nالمُصدر: %s\\nصالح: %s → %s  %s",
    "~$%.2f / month%s | ~$%.2f / شهر%s",
    "%s  |  %d x %d px  |  %d bytes | %s  |  %d x %d px  |  %d بايت",
    "querying %s ... | جارٍ الاستعلام من %s ...",
    "%d machine(s). | %d ماكينة.",
    "zoom %d%% | تكبير %d%%",
    "%s%s   [%s · ns %s] | %s%s   [%s · نطاق %s]",
    "+ Markdown | + ماركداون",
    "Shell: | الشل:",
]

fails = []


def check(name, got, want, extra=""):
    ok = got == want
    print("%-64s %s  %s %s" % (name, "OK " if ok else "FAIL", got, extra))
    if not ok:
        fails.append(name)


def add_text(out, t):
    if isinstance(t, str) and t.strip():
        out.append(t)


def walk(page, out):
    for w in page.findChildren(QWidget):
        for name in ("text", "title", "placeholderText", "windowTitle"):
            fn = getattr(w, name, None)
            if callable(fn):
                try:
                    add_text(out, fn())
                except Exception:
                    pass
        if isinstance(w, QTabWidget):
            for i in range(w.count()):
                add_text(out, w.tabText(i))
        if isinstance(w, QListWidget):
            for i in range(w.count()):
                try:
                    add_text(out, w.item(i).text())
                except Exception:
                    pass
        if isinstance(w, QTableWidget):
            for c in range(w.columnCount()):
                try:
                    add_text(out, w.horizontalHeaderItem(c).text())
                except Exception:
                    pass
    for a in page.findChildren(QAction):
        try:
            add_text(out, a.text())
        except Exception:
            pass


def snapshot(lang):
    w.set_language(lang)
    app.processEvents()
    texts = []
    for i in range(w.tools_tabs.count()):
        w.tools_tabs.setCurrentIndex(i)
        app.processEvents()
        page = w.tools_tabs.widget(i)
        walk(page, texts)
        for tw in page.findChildren(QTabWidget):
            for j in range(tw.count()):
                tw.setCurrentIndex(j)
                app.processEvents()
                walk(tw.widget(j) or page, texts)
    add_text(texts, w.windowTitle())
    return texts


st = QSettings("Zeyad", "Z Code")
st.setValue("hub_detached", [])
st.setValue("pins/list", "[]")
w = MainWindow()
w.resize(1400, 900)
w.show()
app.processEvents()

ar_texts = snapshot("ar")
en_texts = snapshot("en")
ar_hay = "\n".join(ar_texts)
en_hay = "\n".join(en_texts)
print("   widgets' texts collected: %d in Arabic, %d in English" % (len(ar_texts), len(en_texts)))


def prefix(side):
    """The longest run of literal text between placeholders -- what must be on screen verbatim.

    A pair like "+%d / -%d / %d unchanged lines" has no useful text before its first placeholder,
    so the matcher takes the longest literal chunk instead of the head of the string.
    """
    chunks = [c.strip() for c in re.split(r"%[-+ #0-9.]*[a-zA-Z]|\\n", side)]
    return [c for c in chunks if len(c) >= 3]


# ---- stage 2: the pairs whose page the tab walk does not build (they need a click, a live
# connection or data), driven by instantiating the owning page directly ----
OWNERS = [
    ("zcode.certpanel", "WireGuardPage", {}),
    ("zcode.toolbox", "ValidatePage", {}),
    ("zcode.prompanel", "PromQueryPage", {}),
    ("zcode.terminal", "TerminalTabs", {}),
    ("zcode.remotepanel", "WorkspacePanel", {}),
    ("zcode.vagrantpanel", "VagrantPanel", {}),
]
direct_texts = []
en_direct = []
for mod_name, cls_name, kwargs in OWNERS:
    try:
        mod = __import__(mod_name, fromlist=[cls_name])
        cls = getattr(mod, cls_name)
        w.set_language("ar")
        app.processEvents()
        page = cls(**kwargs)
        page.resize(1000, 700)
        page.show()
        app.processEvents()
        walk(page, direct_texts)
        for tw in page.findChildren(QTabWidget):
            for j in range(tw.count()):
                tw.setCurrentIndex(j)
                app.processEvents()
                walk(tw.widget(j) or page, direct_texts)
        page.close()
        w.set_language("en")
        app.processEvents()
        page = cls(**kwargs)
        page.resize(1000, 700)
        page.show()
        app.processEvents()
        walk(page, en_direct)
        for tw in page.findChildren(QTabWidget):
            for j in range(tw.count()):
                tw.setCurrentIndex(j)
                app.processEvents()
                walk(tw.widget(j) or page, en_direct)
        page.close()
        print("   stage 2: built %s.%s in both languages" % (mod_name.split(".")[-1], cls_name))
    except Exception as e:
        print("   stage 2: could not build %s.%s (%s: %s)" % (mod_name, cls_name, type(e).__name__, e))
ar_hay += "\n" + "\n".join(direct_texts)
en_hay += "\n" + "\n".join(en_direct)
print("   stage 2 added %d texts" % len(direct_texts))

# ---- stage 3: the pairs that only appear once the panel has real data ----
data_texts_ar, data_texts_en = [], []
try:
    import tempfile
    from zcode.diffpanel import FileDiffPage
    d = tempfile.mkdtemp(prefix="r217-")
    a = os.path.join(d, "a.txt"); b = os.path.join(d, "b.txt")
    open(a, "w").write("one\ntwo\nthree\n")
    open(b, "w").write("one\nTWO\nthree\n")
    for lang, bucket in (("ar", data_texts_ar), ("en", data_texts_en)):
        w.set_language(lang); app.processEvents()
        pg = FileDiffPage(); pg.resize(900, 600); pg.show(); app.processEvents()
        pg.left.setText(a); pg.right.setText(b)
        pg.diff(); app.processEvents()
        walk(pg, bucket)
        pg.close()
    print("   stage 3: diffpanel compared two real files in both languages")
except Exception as e:
    print("   stage 3: diffpanel could not be driven (%s: %s)" % (type(e).__name__, e))
ar_hay += "\n" + "\n".join(data_texts_ar)
en_hay += "\n" + "\n".join(data_texts_en)
print("   stage 3 added %d Arabic and %d English texts" % (len(data_texts_ar), len(data_texts_en)))

missing = []
checked = []
for pair in PAIRS:
    en_side, ar_side = pair.split(" | ", 1)
    ar_parts, en_parts = prefix(ar_side), prefix(en_side)
    if not ar_parts or not en_parts:
        print("   skipped (nothing literal to look for): %r" % pair[:60])
        continue
    checked.append(pair)
    on_ar = any(p in ar_hay for p in ar_parts)
    on_en = any(p in en_hay for p in en_parts)
    if not (on_ar and on_en):
        missing.append((pair, on_ar, on_en))
    print("   %-58s AR:%s EN:%s" % (pair[:58], "yes" if on_ar else "NO ", "yes" if on_en else "NO "))

check("217 every pair's Arabic half is on screen in Arabic mode",
      [p for p, a, e in missing if not a], [])
check("217 every pair's English half is on screen in English mode",
      [p for p, a, e in missing if not e], [])
print("   pairs with something literal to look for: %d of %d (the rest carry only placeholders)"
      % (len(checked), len(PAIRS)))
check("217 every pair that can be looked for was found on screen", len(checked) - len(missing), len(checked))

print("\n%s  (%d failures)" % ("ALL GREEN" if not fails else "FAILED: " + ", ".join(fails), len(fails)))
sys.exit(0 if not fails else 1)
