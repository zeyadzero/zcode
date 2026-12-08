"""Row 77: a button or label that a person reads in Arabic mode carries Arabic."""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "src"))

from PyQt5.QtWidgets import QApplication, QLabel  # noqa: E402

app = QApplication.instance() or QApplication([])
from zcode import cloudpanel, i18n  # noqa: E402

fails, ran = [], []


def check(name, cond, extra=""):
    print(("ok   " if cond else "FAIL ") + name + ((" - " + extra) if extra and not cond else ""))
    ran.append(name)
    if not cond:
        fails.append(name)


def has_arabic(text):
    return any("\u0600" <= ch <= "\u06ff" for ch in text)


# every quick-action button in the cloud pages is a label a person reads, so each
# one must carry both halves - a bare "VMs" in an Arabic window is the defect
for page in (cloudpanel.AzurePage, cloudpanel.GCloudPage):
    bare = [label for label, _argv in page.BUTTONS if not has_arabic(label)]
    check("%s buttons all carry Arabic" % page.__name__, bare == [], str(bare))

# and the label beside the runtime combo is a word, not a tool name
from zcode import dotnetpanel  # noqa: E402
page = dotnetpanel.AzureDeployPage()
i18n.apply_language(page, "en", app)   # a raw pair resolves only once the language is applied
labels_en = [w.text() for w in page.findChildren(QLabel)]
check("in English the label reads runtime", "runtime" in labels_en,
      str([t for t in labels_en if "runtime" in t]))
i18n.apply_language(page, "ar", app)
labels_ar = [w.text() for w in page.findChildren(QLabel)]
check("switching to Arabic translates it", "runtime" not in labels_ar,
      str([t for t in labels_ar if "runtime" in t]))
check("and the Arabic half is what shows",
      any("وقت التشغيل" in t for t in labels_ar),
      str([t for t in labels_ar if has_arabic(t)][:4]))

print("%d checks, %d failed" % (len(ran), len(fails)))
if fails:
    print("FAILS: " + ", ".join(fails))
sys.exit(1 if fails else 0)
