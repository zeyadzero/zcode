"""Plugin system | نظام الإضافات: drop a .py file in ~/.zcode/plugins and it gets a tab.

Plugin contract — the file defines:
    def register(api):
        api.add_tab("My tool | أداتي", MyWidget)   # QWidget subclass or instance
api also has: api.current_editor(), api.open_path(path), api.run_in_terminal(cmd),
    api.get_setting(key, default), api.set_setting(key, value), api.version, api.plugin_file
"""
import importlib.util
import json
import os
import traceback

from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QCheckBox, QGroupBox, QScrollArea, QSizePolicy)

PLUGIN_DIR = os.path.expanduser("~/.zcode/plugins")
DISABLED_FILE = os.path.join(PLUGIN_DIR, "_disabled.json")


def short_path(p=None):
    """Row 439: the folder label showed the whole absolute home path (/home/<user>/...), the same
    shape row 435 fixed in the canvas tab. The label shows ~ instead; the tooltip keeps the real
    path, so nothing is hidden, only shortened."""
    p = PLUGIN_DIR if p is None else p
    home = os.path.expanduser("~")
    try:
        if home and home != "/" and os.path.commonpath([os.path.abspath(p), home]) == home:
            return "~" + os.path.abspath(p)[len(home):]
    except Exception:
        pass
    return p

SAMPLE = '''"""Hello sample: a word counter tab."""
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLabel
from zcode.i18n import T


class WordCounter(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        lay = QVBoxLayout(self)
        self.lbl = QLabel("click to count the words of the open file | انقر لعدّ كلمات الملف المفتوح")
        btn = QPushButton("Count | العدد")
        btn.clicked.connect(self.count)
        lay.addWidget(self.lbl)
        lay.addWidget(btn)

    def count(self):
        ed = self.api.current_editor()
        if ed is None:
            self.lbl.setText(T("no open file | لا يوجد ملف مفتوح"))
            return
        n = len(ed.text().split())
        self.lbl.setText(T("words | الكلمات") + f": {n}")


def register(api):
    api.add_tab("Hello Sample | مثال", WordCounter(api))
'''


class PluginAPI:
    version = 2

    def __init__(self, plugin_file=""):
        self.tabs = []          # (title, widget)
        self.tab_icons = {}     # title -> motif name the plugin asked for (row 75)
        self.plugin_file = plugin_file
        self._editor_getter = None
        self._opener = None
        self._terminal = None

    def clone_for(self, fn):
        c = PluginAPI(fn)
        c._editor_getter, c._opener, c._terminal = self._editor_getter, self._opener, self._terminal
        return c

    def add_tab(self, title, widget, icon=None):
        """Add a tab; `icon` is an optional motif name (see toolicons.MOTIFS).

        Without it a plugin tab with a title nobody knows gets a neutral letter
        badge, which is the one thing row 75 forbids; with it the tab carries the
        same drawing the built-in tool of that name carries.
        """
        self.tabs.append((title, widget))
        if icon:
            self.tab_icons[title] = icon

    def current_editor(self):
        return self._editor_getter() if self._editor_getter else None

    def open_path(self, path):
        if self._opener:
            self._opener(path)

    def run_in_terminal(self, cmd):
        if self._terminal:
            self._terminal(cmd)

    def _settings_path(self):
        return os.path.join(PLUGIN_DIR, "_settings.json")

    def _all_settings(self):
        try:
            with open(self._settings_path(), "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def get_setting(self, key, default=None):
        return self._all_settings().get(self.plugin_file, {}).get(key, default)

    def set_setting(self, key, value):
        d = self._all_settings()
        d.setdefault(self.plugin_file, {})[key] = value
        ensure_dir()
        try:
            with open(self._settings_path(), "w", encoding="utf-8") as f:
                json.dump(d, f)
        except OSError:
            pass


BUNDLED_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bundled_plugins")


def describe(path):
    """First line of the module docstring: 'Name | الاسم: what it does'."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            txt = f.read(2000)
        i = txt.find('"""')
        if i >= 0:
            j = txt.find('"""', i + 3)
            if j > 0:
                return txt[i + 3:j].strip().splitlines()[0]
    except OSError:
        pass
    return ""


def split_desc(fn, desc):
    """('Name | الاسم', 'what it does | بيعمل إيه') from 'Name: what | الاسم: بيعمل' docstrings."""
    parts = desc.split(" | ")
    if len(parts) == 2 and ":" in parts[0] and ":" in parts[1]:
        en_n, en_d = parts[0].split(":", 1)
        ar_n, ar_d = parts[1].split(":", 1)
        return "%s | %s" % (en_n.strip(), ar_n.strip()), "%s | %s" % (en_d.strip(), ar_d.strip())
    return fn, desc


def bundled_catalog():
    """[(filename, description)] of the plugins that ship inside the package."""
    out = []
    try:
        for fn in sorted(os.listdir(BUNDLED_DIR)):
            if fn.endswith(".py") and not fn.startswith("_"):
                out.append((fn, describe(os.path.join(BUNDLED_DIR, fn))))
    except OSError:
        pass
    return out


def install_file(src, name=None):
    """Copy a .py file into the plugin folder. Returns the installed filename."""
    import shutil
    ensure_dir()
    fn = name or os.path.basename(src)
    if not fn.endswith(".py") or fn.startswith("_"):
        raise ValueError("a plugin must be a .py file not starting with _")
    shutil.copyfile(src, os.path.join(PLUGIN_DIR, fn))
    d = load_disabled()
    d.discard(fn)
    save_disabled(d)
    return fn


def remove_plugin(fn):
    try:
        os.remove(os.path.join(PLUGIN_DIR, fn))
    except OSError:
        pass
    d = load_disabled()
    d.discard(fn)
    save_disabled(d)


def load_one(base_api, fn):
    """Load a single plugin file. Returns (tabs, error_or_None)."""
    path = os.path.join(PLUGIN_DIR, fn)
    papi = base_api.clone_for(fn)
    try:
        spec = importlib.util.spec_from_file_location("zcode_plugin_" + fn[:-3], path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        if hasattr(mod, "register"):
            mod.register(papi)
    except Exception:
        return [], traceback.format_exc(limit=2)
    return list(papi.tabs), None


def ensure_dir():
    """Only the folder: a sample tab is never created behind the user's back (it is the 'Create sample' button's job)."""
    os.makedirs(PLUGIN_DIR, exist_ok=True)


def write_sample():
    ensure_dir()
    sample = os.path.join(PLUGIN_DIR, "hello_plugin.py")
    if not os.path.exists(sample):
        try:
            with open(sample, "w", encoding="utf-8") as f:
                f.write(SAMPLE)
        except OSError:
            pass


def load_disabled():
    try:
        with open(DISABLED_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    except Exception:
        return set()


def save_disabled(disabled):
    ensure_dir()
    try:
        with open(DISABLED_FILE, "w", encoding="utf-8") as f:
            json.dump(sorted(disabled), f)
    except OSError:
        pass


def load_plugins(editor_getter=None, opener=None, terminal=None):
    """Returns (api, errors): api.tabs holds (title, widget); api.entries maps
    filename -> [(title, widget)]; errors = [(file, msg)]."""
    ensure_dir()
    api = PluginAPI()
    api._editor_getter = editor_getter
    api._opener = opener
    api._terminal = terminal
    api.entries = {}
    disabled = load_disabled()
    errors = []
    for fn in sorted(os.listdir(PLUGIN_DIR)):
        if not fn.endswith(".py") or fn.startswith("_"):
            continue
        if fn in disabled:
            api.entries[fn] = []
            continue
        tabs, err = load_one(api, fn)
        if err:
            errors.append((fn, err))
        api.tabs.extend(tabs)
        api.entries[fn] = tabs
    return api, errors


class PluginManagerWidget(QWidget):
    """The Plugins tab: installed plugins (enable / disable / remove, applied
    live), install from a file, the bundled plugin directory, and how to write one."""
    def __init__(self, api, errors, parent=None, tools_tabs=None, translate=None):
        super().__init__(parent)
        self.api = api
        self.errors = list(errors)
        self.tools_tabs = tools_tabs
        self._T = translate or (lambda t: t)
        self._msg_text = ""
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._inner = None
        self._scroll = scroll
        outer.addWidget(scroll)
        self.rebuild()

    # ----- live apply -----
    def _tab_add(self, fn, tabs):
        if self.tools_tabs is not None:
            for title, w in tabs:
                i = self.tools_tabs.indexOf(self)
                if i < 0:
                    i = self.tools_tabs.count()
                self.tools_tabs.insertTab(i, w, self._T(title))
        try:
            from .i18n import apply_language, current_lang
            from PyQt5.QtWidgets import QApplication
            for _t, w in tabs:
                apply_language(w, current_lang(), QApplication.instance())
        except Exception:
            pass
        self.api.entries[fn] = tabs
        self.api.tabs.extend(tabs)

    def _tab_drop(self, fn):
        for title, w in self.api.entries.get(fn, []):
            if self.tools_tabs is not None:
                i = self.tools_tabs.indexOf(w)
                if i >= 0:
                    self.tools_tabs.removeTab(i)
            if (title, w) in self.api.tabs:
                self.api.tabs.remove((title, w))
            w.deleteLater()
        self.api.entries[fn] = []

    def _enable(self, fn):
        self.errors = [e for e in self.errors if e[0] != fn]
        # Enabling a plugin that is already enabled must not add its tabs a second time
        # (row 330, measured 15 Dec 06:19: a second _enable() took the strip 60 -> 61 and left
        # three "Demo plugin" tabs). The old code appended blindly; the tabs it added before
        # are dropped first, which is the same undo the disable path uses.
        if self.api.entries.get(fn):
            self._tab_drop(fn)
        tabs, err = load_one(self.api, fn)
        if err:
            self.errors.append((fn, err))
        else:
            self._tab_add(fn, tabs)
        return err is None

    def _toggle(self, fn, on):
        d = load_disabled()
        if on:
            d.discard(fn)
            save_disabled(d)
            self._enable(fn)
            self._msg_text = "enabled %s | تم تفعيل %s" % (fn, fn)
        else:
            d.add(fn)
            save_disabled(d)
            self._tab_drop(fn)
            self._msg_text = "disabled %s | تم تعطيل %s" % (fn, fn)
        self.rebuild()

    def _remove(self, fn):
        from .danger import ask
        if not ask(self, "remove a plugin | مسح إضافة",
                   "%s will be deleted from %s and its tab closes now. | "
                   "سيُزال %s من %s وسيُغلق تبويبه حالًا."
                   % (fn, PLUGIN_DIR, fn, PLUGIN_DIR),
                   note="لا توجد سلة للإضافات: يُحذف الملف نهائيًا | "
                        "plugins have no trash: the file is gone for good"):
            return
        self._tab_drop(fn)
        remove_plugin(fn)
        self.api.entries.pop(fn, None)
        self.errors = [e for e in self.errors if e[0] != fn]
        self._msg_text = "removed %s | تم الحذف %s" % (fn, fn)
        self.rebuild()

    def _install_bundled(self, fn):
        try:
            install_file(os.path.join(BUNDLED_DIR, fn))
            ok = self._enable(fn)
            self._msg_text = ("installed %s | تم تثبيت %s" if ok else "installed with errors %s | تم التثبيت مع وجود أخطاء: %s") % (fn, fn)
            from .savefeedback import saved
            _dest, _ok = os.path.join(PLUGIN_DIR, fn), ok
        except (OSError, ValueError) as e:
            self._msg_text = "install failed: %s | فشل التثبيت: %s" % (e, e)
            _dest, _ok = None, False
        self.rebuild()
        if _dest:
            saved(self, _dest, note="" if _ok else
                  "the plugin loaded with errors - see the line above | حُمّلت الإضافة بأخطاء، راجع السطر أعلاه")

    def _install_file(self):
        from PyQt5.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self, "Plugin (.py)", os.path.expanduser("~"), "Python (*.py)")
        if not path:
            return
        self.install_path(path)

    def install_path(self, path):
        try:
            fn = install_file(path)
            self._tab_drop(fn)
            ok = self._enable(fn)
            self._msg_text = ("installed %s | تم تثبيت %s" if ok else "installed with errors %s | تم التثبيت مع وجود أخطاء: %s") % (fn, fn)
            from .savefeedback import saved
            _dest, _ok = os.path.join(PLUGIN_DIR, fn), ok
        except (OSError, ValueError) as e:
            self._msg_text = "install failed: %s | فشل التثبيت: %s" % (e, e)
            _dest, _ok = None, False
        self.rebuild()
        if _dest:
            saved(self, _dest, note="" if _ok else
                  "the plugin loaded with errors - see the line above | حُمّلت الإضافة بأخطاء، راجع السطر أعلاه")

    def _sample(self):
        path = os.path.join(PLUGIN_DIR, "hello_plugin.py")
        if os.path.exists(path):
            self._msg_text = "sample already exists: hello_plugin.py | العينة موجودة: hello_plugin.py"
        else:
            write_sample()
            # load it now, the same live path the bundled install uses: writing the
            # file alone left the sample dormant until a toggle or a restart
            ok = self._enable("hello_plugin.py")
            self._msg_text = ("sample created: hello_plugin.py - loaded | تم إنشاء العينة: hello_plugin.py - وحُمّلت"
                              if ok else
                              "sample created with errors: hello_plugin.py | تم إنشاء العينة مع وجود أخطاء: hello_plugin.py")
            from .savefeedback import saved
            saved(self, path, note="" if ok else
                  "the plugin loaded with errors - see the line above | حُمّلت الإضافة بأخطاء، راجع السطر أعلاه")
        self.rebuild()

    # ----- UI -----
    def rebuild(self):
        # row 376: this used to be T = lambda t: t, on the theory that apply_language picks a side.
        # It does - but only for widgets that exist when it runs. This page is rebuilt after an
        # install, long after the walk, so every label here was created as the raw pair and the
        # page showed "Install | تثبيت" with the language set. The translate handed in by the
        # window is the one that picks.
        T = self._T
        from PyQt5.QtWidgets import QApplication
        inner = QWidget()
        lay = QVBoxLayout(inner)
        disabled = load_disabled()
        ensure_dir()

        head = QLabel(T(
            "Plugins are small Python files that add their own tool tabs to Z Code. "
            "Install, enable, disable or remove them here, no restart needed. | "
            "الإضافات ملفات Python صغيرة تضيف تبويبات أدوات خاصة بها إلى Z Code. "
            "ثبّتها وفعّلها وعطّلها واحذفها من هنا دون إعادة تشغيل."))
        head.setWordWrap(True)
        lay.addWidget(head)

        # Row 241: this row was a QHBoxLayout, so it was always as wide as its children
        # and the last button was drawn past the edge of the pane (measured: right edge
        # 668 in a 533 px panel). The buttons now wrap onto a second line instead.
        from .flowlayout import FlowLayout
        top = QVBoxLayout()
        frow = QHBoxLayout()
        frow.addWidget(QLabel("Folder | المجلد:"))
        path_lbl = QLabel(short_path())
        path_lbl.setToolTip(PLUGIN_DIR)
        path_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        path_lbl.setObjectName("hint")
        path_lbl.setMinimumWidth(60)
        path_lbl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        frow.addWidget(path_lbl, 1)
        top.addLayout(frow)
        frow = FlowLayout()
        ob = QPushButton("Open folder | افتح المجلد")
        ob.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(PLUGIN_DIR)))
        frow.addWidget(ob)
        ib = QPushButton("Install from file | تثبيت من ملف")
        ib.clicked.connect(self._install_file)
        frow.addWidget(ib)
        sb = QPushButton("Create a sample | اعمل عينة")
        sb.setToolTip(T("اكتب إضافة صغيرة جاهزة في هذا المجلد لترى الشكل | "
                        "write a small ready-made plugin into this folder to see the shape"))
        sb.clicked.connect(self._sample)
        frow.addWidget(sb)
        top.addLayout(frow)
        lay.addLayout(top)

        self._msg = QLabel(T(self._msg_text) if self._msg_text else "")
        self._msg.setObjectName("hint")
        self._msg.setWordWrap(True)
        lay.addWidget(self._msg)

        gb = QGroupBox("Installed plugins | الإضافات المثبّتة")
        gl = QVBoxLayout(gb)
        files = sorted(fn for fn in os.listdir(PLUGIN_DIR)
                       if fn.endswith(".py") and not fn.startswith("_"))
        if not files:
            gl.addWidget(QLabel(T(
                "No plugins yet. Pick one from the directory below. | "
                "لا توجد إضافات بعد. اختر واحدة من الدليل في الأسفل.")))
        for fn in files:
            row = QHBoxLayout()
            desc = describe(os.path.join(PLUGIN_DIR, fn))
            nm, desc = split_desc(fn, desc)
            cb = QCheckBox(nm)
            cb.setToolTip(fn)
            cb.setChecked(fn not in disabled)
            cb.toggled.connect(lambda on, f=fn: self._toggle(f, on))
            row.addWidget(cb, 1)
            dl = QLabel(T(desc) if desc else "—")
            dl.setObjectName("hint")
            dl.setWordWrap(True)
            row.addWidget(dl, 2)
            rb = QPushButton("Remove | إزالة")
            rb.clicked.connect(lambda _c=False, f=fn: self._remove(f))
            row.addWidget(rb)
            gl.addLayout(row)
        lay.addWidget(gb)

        if self.errors:
            ge = QGroupBox("Plugins with errors | إضافات بها أخطاء")
            el = QVBoxLayout(ge)
            for fn, err in self.errors:
                lbl = QLabel(fn + ":\n" + err.strip().splitlines()[-1])
                lbl.setWordWrap(True)
                el.addWidget(lbl)
            lay.addWidget(ge)

        dg = QGroupBox("Plugin directory (bundled) | دليل الإضافات (مرفقة)")
        dl_ = QVBoxLayout(dg)
        for fn, desc in bundled_catalog():
            row = QHBoxLayout()
            nm, desc = split_desc(fn, desc)
            row.addWidget(QLabel(nm), 1)
            dd = QLabel(T(desc))
            dd.setObjectName("hint")
            dd.setWordWrap(True)
            row.addWidget(dd, 2)
            have = os.path.exists(os.path.join(PLUGIN_DIR, fn))
            b = QPushButton("Installed | مثبّتة" if have else "Install | تثبيت")
            b.setEnabled(not have)
            b.clicked.connect(lambda _c=False, f=fn: self._install_bundled(f))
            row.addWidget(b)
            dl_.addLayout(row)
        lay.addWidget(dg)

        how = QLabel(T(
            "Write your own: create a .py file with\n\n    def register(api):\n        api.add_tab('My tool', MyWidget)\n\napi gives you: api.current_editor(), api.open_path(path), api.run_in_terminal(cmd), api.get_setting(key, default), api.set_setting(key, value). Then press Install from file. | اعمل إضافتك: أنشئ ملف .py يحتوي على\n\n    def register(api):\n        api.add_tab('أداتي', MyWidget)\n\napi يوفّر لك: api.current_editor() و api.open_path('app.py') و api.run_in_terminal('make') وكذلك حفظ إعدادات الإضافة واسترجاعها. ثم انقر زر تثبيت من ملف."))
        how.setWordWrap(True)
        how.setObjectName("hint")
        lay.addWidget(how)
        lay.addStretch(1)
        old = self._scroll.takeWidget()
        self._scroll.setWidget(inner)
        if old is not None:
            old.deleteLater()
        try:
            from .i18n import apply_language, apply_language_soon, current_lang
            # row 376: the rebuild used to rely on apply_language_soon alone, and "soon" is the
            # next event-loop turn - so between the install and that turn the page showed every
            # label as the raw "EN | AR" pair, which is what the guide photographed twice. The
            # walk runs here, before the page is on screen, and the deferred one stays as a net.
            apply_language(inner, current_lang(), QApplication.instance())
            apply_language_soon(inner, current_lang(), QApplication.instance())
        except Exception:
            pass
