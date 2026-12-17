"""Template library: the 89 file templates that ship with the Command tab, browsable
on their own, with their variables, a live preview, copy / save / write-to-folder,
plus 7 bundles that write a whole set of files into one folder.

One UI language at a time (the same rule as the Command tab): every label is built
from the current language only, and Arabic mirrors the layout.
"""
import os
import re

from PyQt5.QtCore import Qt, QSettings
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QLineEdit, QSizePolicy,
                             QComboBox, QListWidget, QListWidgetItem, QPlainTextEdit, QFrame,
                             QSplitter, QGridLayout, QTabWidget, QFileDialog, QApplication,
                             QMessageBox)

from . import devcmd_engine as E
from .devcmd import theme, I, L, bidi, split_pair
from .i18n import current_lang
from . import confirm

CSS = """
#tlRoot { background: @bg; }
#tlRoot QLabel { color: @tx; }
#tlRoot QCheckBox { color: @tx; }
#tlHead { background: @sf; border-bottom: 1px solid @bd; }
QLabel#tlTitle { color: @tx; font-size: 15px; font-weight: 700; }
QLabel#tlHint { color: @mu; font-size: 12px; }
QLabel#tlSec { color: @mu; font-size: 11px; font-weight: 700; }
QLineEdit#tlInput, QComboBox#tlInput { background: @sf2; border: 1px solid @bd; border-radius: 9px;
                                       padding: 4px 9px; color: @tx; }
QLineEdit#tlInput:focus, QComboBox#tlInput:focus { border: 1px solid @ac; }
QListWidget#tlList { background: @sf; border: 1px solid @bd; border-radius: 10px; outline: 0; }
QListWidget#tlList::item { padding: 6px 8px; border-radius: 8px; margin: 1px 4px; color: @tx; }
QListWidget#tlList::item:selected { background: @acs; color: @ac2; font-weight: 600; }
QPlainTextEdit#tlPrev { background: @code; color: @cd; border: 1px solid @bd; border-radius: 10px;
                        font-family: monospace; font-size: 12px; }
QFrame#tlPanel { background: @sf; border: 1px solid @bd; border-radius: 12px; }
#tlBtn { background: @sf2; color: @tx; border: 1px solid @bd; border-radius: 8px; padding: 4px 11px; }
#tlBtn:hover { border-color: @ac; }
#tlGo { background: @ac2; color: @on_ac; border: 1px solid @ac2; border-radius: 8px;
        padding: 4px 12px; font-weight: 600; }
#tlGo:hover { background: @ac; border-color: @ac; }
QTabWidget#tlTabs::pane { border: 0; background: @bg; }
QTabWidget#tlTabs QTabBar::tab { background: @sf2; color: @mu; border: 0; padding: 6px 14px;
                                 border-radius: 9px; margin: 2px; }
QTabWidget#tlTabs QTabBar::tab:selected { background: @ac; color: @on_ac; font-weight: 600; }
"""

# 7 bundles, each a set of template indexes written into one folder
BUNDLES = [
    ("b_docker", ["0", "6", "7"]),
    ("b_k8s", ["80", "14", "21"]),
    ("b_prod", ["11", "12", "13", "21", "25", "22"]),
    ("b_ci", ["52", "86", "6"]),
    ("b_aws", ["49", "46", "48"]),
    ("b_linux", ["55", "57", "61"]),
    ("b_mon", ["69", "70", "73"]),
]


# field labels in each language (the shipped library labels are Arabic only)
LBL = {
    "name": ("Application name", "اسم التطبيق"), "port": ("Port", "المنفذ"),
    "ver": ("Version", "الإصدار"), "image": ("Image", "الصورة"),
    "dbpw": ("DB password", "كلمة مرور قاعدة البيانات"), "replicas": ("Replicas", "عدد النسخ"),
    "ns": ("Namespace", "النطاق"), "cpu": ("CPU limit", "حد المعالج"),
    "mem": ("Memory limit", "حد الذاكرة"), "host": ("Domain", "الدومين"),
    "env": ("Environment", "البيئة"), "size": ("Size", "الحجم"),
    "sched": ("Cron schedule", "الجدولة"), "repo": ("Git repository", "رابط المستودع"),
    "branch": ("Branch", "الفرع"), "path": ("Manifest path", "مسار المانيفست"),
    "pkg": ("Package", "الحزمة"), "user": ("User", "المستخدم"),
    "region": ("Region", "المنطقة"), "itype": ("Instance type", "نوع الخادم"),
    "cidr": ("CIDR range", "نطاق الشبكة"), "bucket": ("Bucket", "الخزنة"),
    "reg": ("Registry", "مستودع الصور"), "cmd": ("Run command", "أمر التشغيل"),
    "dir": ("Folder", "المجلد"),
}


def qss():
    t = theme()
    css = CSS
    for k in sorted(t, key=len, reverse=True):
        css = css.replace("@" + k, str(t[k]))
    return css


def safe_name(name):
    """File name from a template: keep the folder part, drop anything dangerous."""
    name = (name or "file").replace("\\", "/")
    while "/../" in "/" + name + "/" or name.startswith("../"):
        name = re.sub(r"(^|/)\.\.(/|$)", "/", name)
    name = name.lstrip("/")
    return name or "file"


class TemplateLibrary(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("tlRoot")
        self.tpls = E.templates()
        self.fields = E.template_fields()
        self.vals = {}
        self.cat = "all"
        self.bundle = 0
        self.lang = current_lang()
        self.setStyleSheet(qss())
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        head = QFrame()
        head.setObjectName("tlHead")
        h = QHBoxLayout(head)
        h.setContentsMargins(12, 7, 12, 7)
        h.setSpacing(8)
        self.title = QLabel(I("tplTitle"))
        self.title.setObjectName("tlTitle")
        h.addWidget(self.title)
        self.count = QLabel("")
        self.count.setObjectName("tlHint")
        h.addWidget(self.count)
        h.addStretch(1)
        self.q = QLineEdit()
        self.q.setObjectName("tlInput")
        self.q.setPlaceholderText(I("tplSearch"))
        self.q.setClearButtonEnabled(True)
        self.q.textChanged.connect(lambda _t: self.fill_list())
        h.addWidget(self.q, 1)
        self.cat_box = QComboBox()
        self.cat_box.setObjectName("tlInput")
        self.cat_box.currentIndexChanged.connect(self._cat_changed)
        h.addWidget(self.cat_box)
        lay.addWidget(head)

        self.tabs = QTabWidget()
        self.tabs.setObjectName("tlTabs")
        self.tabs._i18n_skip = True   # this panel translates its own tabs
        self.tabs.addTab(self._tpl_page(), I("tplTabOne"))
        self.tabs.addTab(self._bundle_page(), I("tplTabBundle"))
        lay.addWidget(self.tabs, 1)
        self.retranslate()
        self.fill_list()

    # ---------- the list width the user left (row 61a) ----------
    def _save_tpl_split(self):
        """Remember the width the user dragged the list to: widen, close, reopen, same width."""
        try:
            QSettings("Zeyad", "Z Code").setValue("tpl/listWidth", int(self.list.width()))
        except Exception:
            pass

    def _restore_tpl_split(self):
        if getattr(self, "_tpl_split_done", False):
            return
        self._tpl_split_done = True
        try:
            w = QSettings("Zeyad", "Z Code").value("tpl/listWidth")
            if w:
                w = int(w)
                sp = self._tpl_sp
                total = sp.width() or (w + 600)
                sp.setSizes([w, max(1, total - w)])
        except Exception:
            pass

    def showEvent(self, e):
        super().showEvent(e)
        self._restore_tpl_split()

    def hideEvent(self, e):
        self._save_tpl_split()
        super().hideEvent(e)

    # ---------- templates page ----------
    def _tpl_page(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 10, 12, 12)
        sp = QSplitter(Qt.Horizontal)
        sp.setChildrenCollapsible(False)
        self._tpl_sp = sp
        sp.splitterMoved.connect(lambda *_: self._save_tpl_split())
        self.list = QListWidget()
        self.list.setObjectName("tlList")
        self.list._i18n_items = {}   # item text is data, never a translated pair
        self.list.setProperty("i18n_data", True)
        # row 61a: at 230px 38 of the 89 names were cut (11 at 280px). The elide is the
        # intended behaviour and the tooltip carries the whole name; the floor moves to 264
        # so the default list already shows the common names whole.
        self.list.setMinimumWidth(264)
        self.list.setMaximumWidth(340)
        self.list.currentRowChanged.connect(lambda _r: self.show_tpl())
        sp.addWidget(self.list)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(10, 0, 0, 0)
        rl.setSpacing(6)
        self.file_lbl = QLabel("")
        self.file_lbl.setObjectName("tlHint")
        rl.addWidget(self.file_lbl)
        self.form_box = QFrame()
        self.form_box.setObjectName("tlPanel")
        self.form_box.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Minimum)
        self.form = QGridLayout(self.form_box)
        self.form.setContentsMargins(10, 8, 10, 8)
        self.form.setSpacing(8)
        rl.addWidget(self.form_box)
        self.preview = QPlainTextEdit()
        self.preview.setObjectName("tlPrev")
        self.preview.setReadOnly(True)
        self.preview.setLayoutDirection(Qt.LeftToRight)
        self.preview.setMinimumHeight(240)
        rl.addWidget(self.preview, 1)
        bar = QHBoxLayout()
        bar.setSpacing(6)
        self.btn = {}
        for key, fn, obj in (("tplCopy", self.copy, "tlBtn"), ("tplSaveAs", self.save_as, "tlBtn"),
                             ("tplWriteDir", self.write_dir, "tlGo")):
            b = QPushButton(I(key))
            b.setObjectName(obj)
            b.clicked.connect(fn)
            bar.addWidget(b)
            self.btn[key] = b
        bar.addStretch(1)
        rl.addLayout(bar)
        sp.addWidget(right)
        sp.setStretchFactor(1, 1)
        sp.setSizes([280, 720])
        lay.addWidget(sp, 1)
        return w

    # ---------- bundles page ----------
    def _bundle_page(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(12, 10, 12, 12)
        sp = QSplitter(Qt.Horizontal)
        self.bundles = QListWidget()
        self.bundles.setObjectName("tlList")
        self.bundles._i18n_items = {}
        self.bundles.setProperty("i18n_data", True)
        self.bundles.setMinimumWidth(230)
        self.bundles.setMaximumWidth(340)
        self.bundles.currentRowChanged.connect(self._bundle_changed)
        sp.addWidget(self.bundles)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(10, 0, 0, 0)
        rl.setSpacing(6)
        self.bdesc = QLabel("")
        self.bdesc.setObjectName("tlHint")
        self.bdesc.setWordWrap(True)
        rl.addWidget(self.bdesc)
        self.blist = QListWidget()
        self.blist.setObjectName("tlList")
        self.blist._i18n_items = {}
        self.blist.setProperty("i18n_data", True)
        self.blist.setMaximumHeight(200)
        self.blist.currentRowChanged.connect(lambda _r: self._file_changed())
        rl.addWidget(self.blist)
        self.bprev = QPlainTextEdit()
        self.bprev.setObjectName("tlPrev")
        self.bprev.setReadOnly(True)
        self.bprev.setLayoutDirection(Qt.LeftToRight)
        rl.addWidget(self.bprev, 1)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.dest = QLineEdit()
        self.dest.setObjectName("tlInput")
        self.dest.setPlaceholderText(I("tplDest"))
        row.addWidget(self.dest, 1)
        b = QPushButton("...")
        b.setObjectName("tlBtn")
        b.clicked.connect(self._pick_dest)
        row.addWidget(b)
        self.btn["tplWriteBundle"] = QPushButton(I("tplWriteBundle"))
        self.btn["tplWriteBundle"].setObjectName("tlGo")
        self.btn["tplWriteBundle"].clicked.connect(self.write_bundle)
        row.addWidget(self.btn["tplWriteBundle"])
        rl.addLayout(row)
        sp.addWidget(right)
        sp.setStretchFactor(1, 1)
        sp.setSizes([280, 720])
        lay.addWidget(sp, 1)
        return w

    # ---------- data ----------
    def cats(self):
        out = []
        for t in self.tpls:
            if t["c"] not in out:
                out.append(t["c"])
        return out

    def visible(self):
        q = self.q.text().strip().lower()
        out = []
        for i, t in enumerate(self.tpls):
            if self.cat != "all" and t["c"] != self.cat:
                continue
            hay = (t["n"] + " " + t["f"] + " " + t["c"]).lower()
            if q and not all(w in hay for w in q.split()):
                continue
            out.append((i, t))
        return out

    def fill_list(self):
        # No horizontal scrollbar: a name that does not fit is cut with dots in place.
        self.list.setTextElideMode(Qt.ElideRight)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.blockSignals(True)
        self.list.clear()
        for i, t in self.visible():
            name = t["n"]
            pair = split_pair(name)   # "English|العربية", splits only where the right side is Arabic
            if pair is not None:
                en, ar = pair
                name = ar if self.lang == "ar" else en
            # Let the list cut the name, not a character count and not a measurement taken
            # at fill time. The same 34 characters are 232px in one Arabic font and 260px in
            # another, and a count that fits here is cut on a machine with a different font
            # and DPI (15 Dec 08:27: the widest Arabic name drew 233px of 236px of room).
            # ElideRight cuts whatever does not fit at paint time, at any width, in any font,
            # and the tooltip below still carries the whole name.
            short = name
            it = QListWidgetItem("%s\n%s" % (bidi(short), bidi(t["f"])))
            it.setData(Qt.UserRole, i)
            it.setToolTip("%s\n%s" % (bidi(name), bidi(t["c"])))
            self.list.addItem(it)
        self.list.blockSignals(False)
        self.count.setText("%d / %d" % (self.list.count(), len(self.tpls)))
        if self.list.count():
            self.list.setCurrentRow(0)
        else:
            self.preview.setPlainText("")
            self.file_lbl.setText(I("tplNone"))

    def cur(self):
        it = self.list.currentItem()
        if it is None:
            return None
        return self.tpls[it.data(Qt.UserRole)]

    def store(self, tpl):
        """One value set per template, so edits survive switching templates."""
        return self.vals.setdefault((tpl["c"], tpl["n"], tpl["f"]), {})

    def values(self, tpl):
        saved = self.store(tpl)
        return {k: saved.get(k, self.fields.get(k, ["", ""])[1]) for k in tpl["k"]}

    def show_tpl(self):
        t = self.cur()
        if t is None:
            self.form_box.setMinimumHeight(0)
            return
        while self.form.count():
            it = self.form.takeAt(0)
            wdg = it.widget()
            if wdg is not None:
                wdg.setParent(None)   # leave the widget tree now, not on the next loop turn
                wdg.deleteLater()
        for i, k in enumerate(t["k"]):
            pair = LBL.get(k)
            lab = QLabel(pair[1] if pair and self.lang == "ar" else (pair[0] if pair else self.fields.get(k, [k, ""])[0]))
            lab.setObjectName("tlHint")
            cell = QWidget()
            cv = QVBoxLayout(cell)
            cv.setContentsMargins(0, 0, 0, 0)
            cv.setSpacing(5)
            cv.addWidget(lab)
            e = QLineEdit(self.values(t)[k])
            e.setObjectName("tlInput")
            e.setLayoutDirection(Qt.LeftToRight)
            e.textChanged.connect(lambda txt, kk=k, tt=t: (self.store(tt).__setitem__(kk, txt), self.draw()))
            cv.addWidget(e)
            self.form.addWidget(cell, i // 2, i % 2)
        rows = (len(t["k"]) + 1) // 2
        self.form_box.setMinimumHeight(rows * 62 + 20)
        self.file_lbl.setText("%s  ·  %s" % (bidi(t["c"]), bidi(t["f"])))
        self.draw()

    def draw(self):
        t = self.cur()
        if t is None:
            return
        self.preview.setPlainText(E.render_template(t, self.values(t)))

    # ---------- actions ----------
    def copy(self):
        self.preview.selectAll()
        self.preview.copy()
        QApplication.clipboard().setText(self.preview.toPlainText())

    def save_as(self):
        t = self.cur()
        if t is None:
            return
        name = os.path.basename(safe_name(t["f"]))
        path, _ = QFileDialog.getSaveFileName(self, name, os.path.join(os.path.expanduser("~"), name))
        if path:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.preview.toPlainText())
            from .savefeedback import saved
            saved(self, path)

    def write_dir(self):
        t = self.cur()
        if t is None:
            return
        d = QFileDialog.getExistingDirectory(self, "", os.path.expanduser("~"))
        if not d:
            return
        path = os.path.join(d, safe_name(t["f"]))
        if os.path.exists(path) and not self._overwrite(path):
            return
        os.makedirs(os.path.dirname(path) or d, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.preview.toPlainText())
        self._done(path)

    def _overwrite(self, what):
        r = confirm.ask(self, I("tplTitle"), I("tplOver") + str(what))
        return r

    def _done(self, path):
        from .savefeedback import saved
        saved(self, path)

    # ---------- bundles ----------
    def fill_bundles(self):
        if self.bundles.count() == len(BUNDLES):
            for i, (key, _idxs) in enumerate(BUNDLES):
                self.bundles.item(i).setText(I(key))
            return
        self.bundles.clear()
        for key, idxs in BUNDLES:
            it = QListWidgetItem(bidi(I(key)))
            it.setData(Qt.UserRole, idxs)
            self.bundles.addItem(it)
        if self.bundles.count():
            self.bundles.setCurrentRow(0)

    def _bundle_changed(self, row):
        self.bundle = max(row, 0)
        it = self.bundles.item(self.bundle)
        if it is None:
            return
        idxs = it.data(Qt.UserRole)
        self.bdesc.setText("%s\n%s\n%d %s" % (bidi(it.text()), bidi(I(BUNDLES[self.bundle][0] + "_d")),
                                                 len(idxs), I("tplFiles")))
        self.blist.blockSignals(True)
        self.blist.clear()
        for i in idxs:
            li = QListWidgetItem(bidi(safe_name(self.tpls[int(i)]["f"])))
            li.setData(Qt.UserRole, int(i))
            self.blist.addItem(li)
        self.blist.blockSignals(False)
        if self.blist.count():
            self.blist.setCurrentRow(0)
        self._file_changed()

    def _file_changed(self):
        li = self.blist.currentItem()
        if li is None:
            self.bprev.setPlainText("")
            return
        t = self.tpls[li.data(Qt.UserRole)]
        self.bprev.setPlainText(E.render_template(t, self.values(t)))

    def _pick_dest(self):
        d = QFileDialog.getExistingDirectory(self, "", os.path.expanduser("~"))
        if d:
            self.dest.setText(d)

    def write_bundle(self):
        it = self.bundles.currentItem()
        d = self.dest.text().strip()
        if it is None or not d:
            return
        made = []
        existing = []
        for i in it.data(Qt.UserRole):
            path = os.path.join(d, safe_name(self.tpls[int(i)]["f"]))
            if os.path.exists(path):
                existing.append(safe_name(self.tpls[int(i)]["f"]))
        if existing and not self._overwrite("%d %s" % (len(existing), I("tplFiles"))):
            return
        for i in it.data(Qt.UserRole):
            t = self.tpls[int(i)]
            rel = safe_name(t["f"])
            path = os.path.join(d, rel)
            os.makedirs(os.path.dirname(path) or d, exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(E.render_template(t, self.values(t)))
            made.append(rel)
        self._done(d)

    # ---------- language / theme ----------
    def retranslate(self):
        self.lang = current_lang()
        self.setLayoutDirection(Qt.RightToLeft if self.lang == "ar" else Qt.LeftToRight)
        self.q.setPlaceholderText(I("tplSearch"))
        self.q.setLayoutDirection(Qt.LeftToRight)
        self.cat_box.blockSignals(True)
        self.cat_box.clear()
        self.cat_box.addItem(I("tplAllCats"), "all")
        for c in self.cats():
            self.cat_box.addItem(c, c)
        i = self.cat_box.findData(self.cat)
        self.cat_box.setCurrentIndex(max(i, 0))
        self.cat_box.blockSignals(False)
        self.title.setText(I("tplTitle"))
        self.tabs.setTabText(0, I("tplTabOne"))
        self.tabs.setTabText(1, I("tplTabBundle"))
        self.dest.setPlaceholderText(I("tplDest"))
        for k, b in self.btn.items():
            b.setText(I(k))
        self.fill_bundles()
        self._bundle_changed(max(self.bundles.currentRow(), 0))
        self.fill_list()
        self.show_tpl()

    def set_lang(self, lang):
        from . import i18n
        i18n._CURRENT = lang
        self.retranslate()

    def refresh_theme(self):
        self.setStyleSheet(qss())

    def _cat_changed(self, _i):
        self.cat = self.cat_box.currentData() or "all"
        self.fill_list()
