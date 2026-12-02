"""Plugin system | نظام الإضافات: drop a .py file in ~/.zcode/plugins and it gets a tab.

Plugin contract — the file defines:
    def register(api):
        api.add_tab("My tool | أداتي", MyWidget)   # QWidget subclass or instance
api also has: api.current_editor(), api.open_path(path), api.run_in_terminal(cmd)
"""
import importlib.util
import json
import os
import traceback

from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                             QPushButton, QCheckBox, QGroupBox, QScrollArea)

PLUGIN_DIR = os.path.expanduser("~/.zcode/plugins")
DISABLED_FILE = os.path.join(PLUGIN_DIR, "_disabled.json")

SAMPLE = '''"""Sample Z Code plugin: word counter tab."""
from PyQt5.QtWidgets import QWidget, QVBoxLayout, QPushButton, QLabel


class WordCounter(QWidget):
    def __init__(self, api):
        super().__init__()
        self.api = api
        lay = QVBoxLayout(self)
        self.lbl = QLabel("اضغط عشان تعد كلمات الملف المفتوح | count open file words")
        btn = QPushButton("عد | Count")
        btn.clicked.connect(self.count)
        lay.addWidget(self.lbl)
        lay.addWidget(btn)

    def count(self):
        ed = self.api.current_editor()
        if ed is None:
            self.lbl.setText("مفيش ملف مفتوح | no open file")
            return
        n = len(ed.text().split())
        self.lbl.setText(f"الكلمات | words: {n}")


def register(api):
    api.add_tab("Word Count | عداد", WordCounter(api))
'''


class PluginAPI:
    def __init__(self):
        self.tabs = []          # (title, widget)
        self._editor_getter = None
        self._opener = None
        self._terminal = None

    def add_tab(self, title, widget):
        self.tabs.append((title, widget))

    def current_editor(self):
        return self._editor_getter() if self._editor_getter else None

    def open_path(self, path):
        if self._opener:
            self._opener(path)

    def run_in_terminal(self, cmd):
        if self._terminal:
            self._terminal(cmd)


def ensure_dir():
    os.makedirs(PLUGIN_DIR, exist_ok=True)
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
        before = len(api.tabs)
        path = os.path.join(PLUGIN_DIR, fn)
        try:
            spec = importlib.util.spec_from_file_location("zcode_plugin_" + fn[:-3], path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if hasattr(mod, "register"):
                mod.register(api)
        except Exception:
            errors.append((fn, traceback.format_exc(limit=2)))
        api.entries[fn] = api.tabs[before:]
    return api, errors


class PluginManagerWidget(QWidget):
    """The Plugins tab: what plugins are, what is loaded, enable/disable,
    where the folder is, and how to write one."""
    def __init__(self, api, errors, parent=None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        self._disabled = load_disabled()

        head = QLabel(
            "Plugins are small Python files that add their own tool tabs to Z Code. "
            "They load from the folder below at startup. | "
            "الإضافات ملفات بايثون صغيرة بتضيف تابات أدوات خاصة بيها لـ Z Code. "
            "بتتحمل من الفولدر اللي تحت وقت التشغيل.")
        head.setWordWrap(True)
        lay.addWidget(head)

        frow = QHBoxLayout()
        frow.addWidget(QLabel("Folder | المجلد:"))
        path_lbl = QLabel(PLUGIN_DIR)
        path_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        path_lbl.setObjectName("hint")
        frow.addWidget(path_lbl, 1)
        ob = QPushButton("Open folder | افتح المجلد")
        ob.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(PLUGIN_DIR)))
        frow.addWidget(ob)
        lay.addLayout(frow)

        gb = QGroupBox("Installed plugins | الإضافات المتسطبة")
        gl = QVBoxLayout(gb)
        entries = getattr(api, "entries", {})
        if not entries:
            gl.addWidget(QLabel(
                "No plugins yet. Press 'Create sample plugin' below, or drop any .py file "
                "with a register(api) function in the folder. | "
                "مفيش إضافات لسه. دوس 'اعمل إضافة تجريبية' تحت، أو حط أي ملف .py "
                "فيه دالة register(api) في الفولدر."))
        for fn, tabs in entries.items():
            row = QHBoxLayout()
            cb = QCheckBox(fn)
            cb.setChecked(fn not in self._disabled)
            cb.toggled.connect(lambda on, f=fn: self._toggle(f, on))
            row.addWidget(cb, 1)
            desc = ", ".join(t for t, _w in tabs) if tabs else ("disabled | معطّلة" if fn in self._disabled else "—")
            dl = QLabel(desc)
            dl.setObjectName("hint")
            row.addWidget(dl, 1)
            gl.addLayout(row)
        if entries:
            note = QLabel("Enable/disable applies after restarting Z Code. | التفعيل/التعطيل بيشتغل بعد إعادة تشغيل Z Code.")
            note.setObjectName("hint")
            gl.addWidget(note)
        lay.addWidget(gb)

        if errors:
            ge = QGroupBox("Plugins with errors | إضافات فيها أخطاء")
            el = QVBoxLayout(ge)
            for fn, err in errors:
                lbl = QLabel(fn + ":\n" + err.strip().splitlines()[-1])
                lbl.setWordWrap(True)
                el.addWidget(lbl)
            lay.addWidget(ge)

        how = QLabel(
            "Write your own: create a .py file in the folder above with\n\n"
            "    def register(api):\n"
            "        api.add_tab('My tool', MyWidget)\n\n"
            "api gives you: api.current_editor(), api.open_path(path), api.run_in_terminal(cmd). "
            "Restart Z Code and the tab appears next to the other tools. | "
            "اعمل إضافتك: أنشئ ملف .py في الفولدر اللي فوق فيه\n\n"
            "    def register(api):\n"
            "        api.add_tab('أداتي', MyWidget)\n\n"
            "الـ api بيديك: api.current_editor() و api.open_path('/tmp/a.py') و api.run_in_terminal('make'). "
            "أعد تشغيل Z Code والتاب هيظهر جنب باقي الأدوات.")
        how.setWordWrap(True)
        how.setObjectName("hint")
        lay.addWidget(how)
        sb = QPushButton("Create sample plugin | اعمل إضافة تجريبية")
        sb.clicked.connect(self._sample)
        lay.addWidget(sb)
        self._sample_msg = QLabel("")
        self._sample_msg.setObjectName("hint")
        lay.addWidget(self._sample_msg)
        lay.addStretch(1)

    def _toggle(self, fn, on):
        if on:
            self._disabled.discard(fn)
        else:
            self._disabled.add(fn)
        save_disabled(self._disabled)

    def _sample(self):
        path = os.path.join(PLUGIN_DIR, "hello_plugin.py")
        if os.path.exists(path):
            self._sample_msg.setText(
                "sample already exists: hello_plugin.py | العينة موجودة: hello_plugin.py")
            return
        ensure_dir()
        self._sample_msg.setText(
            "created hello_plugin.py - restart Z Code to load it | "
            "اتعمل hello_plugin.py - أعد تشغيل Z Code عشان يتحمل")
