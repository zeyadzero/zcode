"""Settings dialog + keybinding editor (3.50).

General tab: theme, language, editor zoom, autosave, render whitespace -
all applied live and persisted through the same QSettings keys the app
already uses. Shortcuts tab: every registered shortcut with a
QKeySequenceEdit capture field and a reset; overrides persist under
shortcut/<id> and apply to the live QShortcut objects immediately.
"""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QComboBox,
    QCheckBox, QSpinBox, QDoubleSpinBox, QFontComboBox, QPushButton, QTabWidget, QWidget, QTableWidget,
    QTableWidgetItem, QKeySequenceEdit, QAbstractItemView, QHeaderView,
)
from PyQt5.QtGui import QKeySequence
from PyQt5.QtCore import QSettings

from .i18n import T
from .theme import THEMES

# id, label pair, default sequence, handler factory (takes the MainWindow)
SHORTCUT_TABLE = [
    ("toggle_bookmark", "toggle bookmark | بدّل العلامة", "Ctrl+F2",
     lambda w: (lambda: w.current_editor() and w.current_editor().toggle_bookmark())),
    ("hub", "tool hub | مركز الأدوات", "Ctrl+Shift+H", lambda w: w.show_hub),
    ("fullscreen", "full screen | ملء الشاشة", "Ctrl+F11", lambda w: w.toggle_fullscreen),
    # F11: steps into the code while a debug session is stopped, otherwise flips full screen in
    # place (it used to be the shortcut of the Step into button, so outside a debug session it
    # did nothing at all). One key, one handler, rebindable here like every other shortcut.
    ("step_into_fs", "step into / full screen | خطوة داخل / ملء الشاشة", "F11",
     lambda w: (lambda: w._f11())),
    ("tools_max", "maximize tools | تكبير الأدوات", "Ctrl+Alt+M", lambda w: w.toggle_tools_maximized),
    ("tools_grow", "widen tools | وسّع الأدوات", "Ctrl+Alt+=", lambda w: (lambda: w.resize_tools(80))),
    ("tools_shrink", "narrow tools | ضيّق الأدوات", "Ctrl+Alt+-", lambda w: (lambda: w.resize_tools(-80))),
    ("hover_help", "symbol help | مساعدة الرمز", "Ctrl+F1",
     lambda w: (lambda: w.current_editor() and w._lsp_hover(w.current_editor()))),
    ("next_bookmark", "next bookmark | العلامة التالية", "F2",
     lambda w: (lambda: w.current_editor() and w.current_editor().next_bookmark())),
    ("prev_bookmark", "previous bookmark | العلامة السابقة", "Shift+F2",
     lambda w: (lambda: w.current_editor() and w.current_editor().next_bookmark(backwards=True))),
    ("dbg_toggle_bp", "toggle breakpoint | بدّل نقطة التوقف", "F9",
     lambda w: (lambda: w.current_editor() and w.current_editor().toggle_breakpoint())),
    ("duplicate_line", "duplicate line | كرّر السطر", "Ctrl+D",
     lambda w: (lambda: w.current_editor() and w.current_editor().duplicate_line())),
    ("move_down", "move lines down | حرّك الأسطر لتحت", "Alt+Down",
     lambda w: (lambda: w.current_editor() and w.current_editor().move_lines(down=True))),
    ("move_up", "move lines up | حرّك الأسطر لفوق", "Alt+Up",
     lambda w: (lambda: w.current_editor() and w.current_editor().move_lines(down=False))),
    ("focus_next", "focus next pane | ركّز اللوحة التالية", "Alt+Right", lambda w: (lambda: w._focus_step(1))),
    ("focus_prev", "focus previous pane | ركّز اللوحة السابقة", "Alt+Left", lambda w: (lambda: w._focus_step(-1))),
    ("add_occurrence", "add next occurrence | أضف التكرار التالي", "Ctrl+Alt+D",
     lambda w: (lambda: w.current_editor() and w.current_editor().select_next_occurrence())),
    ("all_occurrences", "select all occurrences | حدّد كل التكرارات", "Ctrl+Shift+L",
     lambda w: (lambda: w.current_editor() and w.current_editor().select_all_occurrences())),
    ("format_document", "format document | نسّق المستند", "Ctrl+Alt+L", lambda w: w._lsp_format),
    ("lsp_servers", "language servers | خوادم اللغة", "Ctrl+Alt+Shift+S", lambda w: w.show_lsp_servers),
    ("rename_symbol", "rename symbol | إعادة تسمية الرمز", "Ctrl+R",
     lambda w: w._lsp_rename),
    ("fold_toggle", "fold/unfold block | اطوِ أو افرد البلوك", "Ctrl+Shift+[",
     lambda w: (lambda: w.current_editor() and w.current_editor().fold_toggle_current())),
    ("fold_all", "fold all | اطوِ الكل", "Ctrl+Alt+[",
     lambda w: (lambda: w.current_editor() and w.current_editor().fold_all())),
    ("unfold_all", "unfold all | افرد الكل", "Ctrl+Alt+]",
     lambda w: (lambda: w.current_editor() and w.current_editor().unfold_all())),
    ("goto_bracket", "go to matching bracket | انتقال إلى القوس المقابل", "Ctrl+Shift+\\",
     lambda w: (lambda: w.current_editor() and w.current_editor().goto_bracket())),
    ("goto_symbol", "go to symbol | انتقال إلى رمز", "Ctrl+Shift+O",
     lambda w: w.goto_symbol),
    ("format_doc", "format document | نسّق المستند", "Shift+Alt+F",
     lambda w: w.format_document),
]


def shortcut_sequence(key):
    """Persisted override or the default."""
    for k, _label, default, _make in SHORTCUT_TABLE:
        if k == key:
            st = QSettings("Zeyad", "Z Code")
            return str(st.value("shortcut/" + key, default))
    raise KeyError(key)


class SettingsDialog(QDialog):
    def __init__(self, mainwindow):
        super().__init__(mainwindow)
        self.mw = mainwindow
        self.setWindowTitle(T("Settings | الإعدادات"))
        self.resize(640, 480)
        lay = QVBoxLayout(self)
        tabs = self.tabs = QTabWidget()
        lay.addWidget(tabs)

        # ---------- general ----------
        gen = QWidget()
        form = QFormLayout(gen)
        self.theme = QComboBox()
        self.theme.addItems(list(THEMES))
        self.theme.setCurrentText(mainwindow.mode)
        form.addRow(QLabel("theme | السمة:"), self.theme)
        self.theme_note = QLabel("")
        self.theme_note.setObjectName("hint")
        self.theme_note.setWordWrap(True)
        form.addRow(self.theme_note)

        def _theme_note(*_):
            t = self.theme.currentText()
            if t.startswith("Rider"):
                self.theme_note.setText(T("Inspired by JetBrains Rider colours: the closest published values we could use, not an exact copy. | "
                                          "مستوحاة من ألوان JetBrains Rider: أقرب القيم المنشورة التي أمكن استخدامها، وليست نسخة مطابقة."))
            elif t == "VS Blue":
                self.theme_note.setText(T("Our own blue design, inspired by classic Visual Studio. Not a copy of any Microsoft theme. | "
                                          "تصميم أزرق خاص بنا مستوحى من Visual Studio القديم، وليس نسخة من أي سمة من Microsoft."))
            elif t.startswith("VS"):
                self.theme_note.setText(T("Inspired by Visual Studio colours: the closest published values we could use, not an exact copy. | "
                                          "مستوحاة من ألوان Visual Studio: أقرب القيم المنشورة التي أمكن استخدامها، وليست نسخة مطابقة."))
            else:
                self.theme_note.setText("")
            # an empty note must not leave a blank row between the theme box and the language row
            self.theme_note.setVisible(bool(self.theme_note.text()))
        self.theme.currentTextChanged.connect(_theme_note)
        _theme_note()
        self.lang = QComboBox()
        # 3.90.12: the box shows the language names; the stored code ("en"/"ar") rides along as item data
        self.lang.addItem("العربية", "ar")
        self.lang.addItem("English", "en")
        _li = self.lang.findData(str(mainwindow.lang))
        self.lang.setCurrentIndex(_li if _li >= 0 else 1)
        form.addRow(QLabel("language | اللغة:"), self.lang)
        self.zoom = QSpinBox()
        self.zoom.setRange(-8, 20)
        self.zoom.setValue(int(mainwindow.editor_zoom))
        form.addRow(QLabel("editor zoom | تكبير المحرر:"), self.zoom)
        self.autosave = QCheckBox("autosave every 10s | حفظ تلقائي كل 10 ثوانٍ")
        self.autosave.setChecked(bool(getattr(mainwindow, "_autosave_on", False)))
        form.addRow(self.autosave)
        self.render_ws = QCheckBox("show whitespace | إظهار المسافات")
        self.render_ws.setChecked(bool(getattr(mainwindow, "_render_ws", True)))
        # per-theme colour override (persists; reset puts the theme's own value back)
        from . import theme as _th
        self.ov_token = QComboBox()
        self._ov_labels = {"text": "text | النص", "dim": "dim text | النص الخافت", "accent": "accent | اللون المميز",
                           "term_fg": "terminal text | نص الطرفية", "term_bg": "terminal background | خلفية الطرفية",
                           "caret": "caret | المؤشر", "sel": "selection | التحديد", "ghost": "ghost text | الاقتراح الباهت"}
        for k in _th.OVERRIDE_TOKENS:
            self.ov_token.addItem(T(self._ov_labels[k]), k)
        # 3.90.12: the swatch is its own widget and the hex sits in its own LTR label, so neither
        # the colour block nor "#1B1B1B" gets pushed around (or clipped) by the RTL form
        self.ov_sw = QLabel()
        self.ov_sw.setFixedSize(18, 18)
        self.ov_name = QLabel("")
        self.ov_hex = QLabel("")
        self.ov_hex.setLayoutDirection(Qt.LeftToRight)
        self.ov_hex.setStyleSheet("font-family: monospace;")
        self.ov_note = QLabel("")
        self.ov_note.setObjectName("hint")
        self.ov_row = QWidget()
        _ovl = QHBoxLayout(self.ov_row)
        _ovl.setContentsMargins(0, 0, 0, 0)
        _ovl.setSpacing(8)
        _ovl.addWidget(self.ov_sw)
        _ovl.addWidget(self.ov_name)
        _ovl.addWidget(self.ov_hex)
        _ovl.addWidget(self.ov_note, 1)
        self.ov_btn = QPushButton("pick a colour | اختر لونًا")
        self.ov_btn.clicked.connect(self._ov_pick)
        self.ov_reset = QPushButton("reset this colour | استعادة هذا اللون")
        self.ov_reset.clicked.connect(lambda: self._ov_reset(False))
        self.ov_reset_all = QPushButton("reset all colours of this theme | استعادة كل ألوان السمة")
        self.ov_reset_all.clicked.connect(lambda: self._ov_reset(True))
        self.ov_state = QLabel("")
        self.ov_state.setObjectName("hint")
        form.addRow(QLabel("colour override for the selected theme | تعديل لون للسمة المختارة:"), self.ov_token)
        form.addRow(self.ov_row)
        form.addRow(self.ov_btn)
        form.addRow(self.ov_reset)
        form.addRow(self.ov_reset_all)
        form.addRow(self.ov_state)
        self.ov_token.currentIndexChanged.connect(self._ov_refresh)
        self.theme.currentTextChanged.connect(lambda *_: self._ov_refresh())
        self._ov_refresh()
        tabs.addTab(gen, T("General | عام"))

        # ---------- editor (3.56): typography + switchable extras ----------
        from . import editor as _ed
        P = _ed.PREFS
        edp = QWidget()
        ef = QFormLayout(edp)
        self.ed_family = QFontComboBox()
        self.ed_family.setFontFilters(QFontComboBox.MonospacedFonts)
        self.ed_family.setCurrentFont(_ed._mono_font())
        ef.addRow(QLabel("font | الخط:"), self.ed_family)
        self.ed_size = QSpinBox(); self.ed_size.setLocale(__import__("PyQt5.QtCore", fromlist=["QLocale"]).QLocale("en_US"))
        self.ed_size.setRange(7, 32); self.ed_size.setValue(int(P["size"]))
        ef.addRow(QLabel("font size | حجم الخط:"), self.ed_size)
        self.ed_lh = QDoubleSpinBox(); self.ed_lh.setLocale(self.ed_size.locale())
        self.ed_lh.setRange(1.0, 2.5); self.ed_lh.setSingleStep(0.05); self.ed_lh.setDecimals(2)
        self.ed_lh.setValue(float(P["line_height"]))
        ef.addRow(QLabel("line height | ارتفاع السطر:"), self.ed_lh)
        note = QLabel("letter spacing: not supported by the editor engine, so it is not offered | "
                      "تباعد الحروف: محرك المحرر لا يدعمه، لذا غير معروض")
        note.setWordWrap(True)
        ef.addRow(note)
        self.render_ws.setText(T("show whitespace (dots for spaces, arrows for tabs) | أظهر المسافات (نقط للمسافات وأسهم للتاب)"))
        ef.addRow(self.render_ws)
        self.ed_rb = QCheckBox("rainbow brackets | أقواس ملونة")
        self.ed_rb.setChecked(bool(P["rainbow_brackets"]))
        ef.addRow(self.ed_rb)
        self.ed_ri = QCheckBox("rainbow indent guides | مستويات المسافة الملونة")
        self.ed_ri.setChecked(bool(P["rainbow_indent"]))
        ef.addRow(self.ed_ri)
        rst = QPushButton("reset editor to defaults | استعادة الافتراضي")
        rst.clicked.connect(self._reset_editor)
        ef.addRow(rst)
        tabs.addTab(edp, T("Editor | المحرر"))

        # ---------- shortcuts ----------
        sc_page = QWidget()
        sc_lay = QVBoxLayout(sc_page)
        self.table = QTableWidget(len(SHORTCUT_TABLE), 2)
        self.table.setHorizontalHeaderLabels(["action | الإجراء", "shortcut | الاختصار"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._edits = {}
        for row, (key, label, _default, _make) in enumerate(SHORTCUT_TABLE):
            self.table.setItem(row, 0, QTableWidgetItem(T(label)))
            edit = QKeySequenceEdit(QKeySequence(mainwindow.shortcut_sequence(key)))
            edit.keySequenceChanged.connect(
                lambda seq, k=key: self.mw.rebind_shortcut(k, seq.toString()))
            self.table.setCellWidget(row, 1, edit)
            self._edits[key] = edit
        sc_lay.addWidget(self.table, 1)
        row = QHBoxLayout()
        reset = QPushButton("reset all shortcuts | إعادة ضبط كل الاختصارات")
        reset.clicked.connect(self._reset_shortcuts)
        row.addWidget(reset)
        row.addStretch(1)
        sc_lay.addLayout(row)
        # ---------- fonts (row 529) ----------
        from .fontpanel import FontPanel, apply_font_settings
        from PyQt5.QtCore import QSettings as _QS
        _st = _QS("Zeyad", "Z Code")
        self.fonts = FontPanel()
        from .fontpanel import SETTINGS_KEYS as _FK
        for _k, _set in (("latin", lambda v: self.fonts.latin.setCurrentIndex(self.fonts.latin.findData(v))),
                         ("arabic", lambda v: self.fonts.arabic.setCurrentIndex(self.fonts.arabic.findData(v))),
                         ("editor_size", lambda v: self.fonts.editor_size.setValue(int(v))),
                         ("terminal_size", lambda v: self.fonts.terminal_size.setValue(int(v)))):
            _v = _st.value(_FK[_k])
            if _v not in (None, ""):
                _set(_v)
        self.fonts.latin.currentIndexChanged.connect(lambda *_: apply_font_settings(mainwindow, self.fonts.settings()))
        self.fonts.arabic.currentIndexChanged.connect(lambda *_: apply_font_settings(mainwindow, self.fonts.settings()))
        self.fonts.editor_size.valueChanged.connect(lambda *_: apply_font_settings(mainwindow, self.fonts.settings()))
        self.fonts.terminal_size.valueChanged.connect(lambda *_: apply_font_settings(mainwindow, self.fonts.settings()))
        tabs.addTab(self.fonts, T("Fonts | الخطوط"))
        tabs.addTab(sc_page, T("Shortcuts | الاختصارات"))
        # row 284: the runtime environments live in the UI, saved with the app's settings -
        # no config file to edit and nothing that needs a text editor (owner, 13 Dec 13:52)
        from .envpanel import EnvironmentsPage
        self.env_page = EnvironmentsPage(settings=QSettings("Zeyad", "Z Code"), parent=None)
        tabs.addTab(self.env_page, T("Environments | البيئات"))

        close = QPushButton("close | إغلاق")
        close.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(close)
        lay.addLayout(row)

        # live apply
        self.theme.currentTextChanged.connect(self._apply_theme)
        self.lang.currentIndexChanged.connect(self._apply_lang)
        self.zoom.valueChanged.connect(self._apply_zoom)
        self.autosave.toggled.connect(self._apply_autosave)
        self.render_ws.toggled.connect(self._apply_render_ws)
        self.ed_family.currentFontChanged.connect(lambda f: self.mw.set_editor_pref("family", f.family()))
        self.ed_size.valueChanged.connect(lambda v: self.mw.set_editor_pref("size", int(v)))
        self.ed_lh.valueChanged.connect(lambda v: self.mw.set_editor_pref("line_height", float(v)))
        self.ed_rb.toggled.connect(lambda on: self.mw.set_editor_pref("rainbow_brackets", bool(on)))
        self.ed_ri.toggled.connect(lambda on: self.mw.set_editor_pref("rainbow_indent", bool(on)))

        # one language at a time: split every "EN | AR" pair in this dialog
        from .i18n import apply_language
        apply_language(self, mainwindow.lang)

    # ---------- live apply ----------
    def _apply_theme(self, name):
        self.mw.apply_theme(name)

    def _apply_lang(self, _index):
        # the code the app stores is the item's data, never the visible label
        code = self.lang.currentData()
        if code and code != self.mw.lang:
            self.mw.set_language(code)
            self._retranslate()

    def _retranslate(self):
        """Runtime-built texts (title, shortcut names) follow the live language."""
        self.setWindowTitle(T("Settings | الإعدادات"))
        for row, (_k, label, _d, _m) in enumerate(SHORTCUT_TABLE):
            it = self.table.item(row, 0)
            if it is not None:
                it.setText(T(label))

    def _apply_zoom(self, z):
        self.mw.set_editor_zoom(int(z))

    def _apply_autosave(self, on):
        self.mw.set_autosave(bool(on))

    def _apply_render_ws(self, on):
        self.mw.set_render_ws(bool(on))

    def _ov_refresh(self):
        from . import theme as _th
        t, k = self.theme.currentText(), self.ov_token.currentData()
        if t not in THEMES or not k:
            return
        from .i18n import set_textT
        cur = THEMES[t][k]
        mine = k in _th.get_overrides(t)
        set_textT(self.ov_name, self._ov_labels[k])
        self.ov_hex.setText(str(cur).upper())
        set_textT(self.ov_note, "changed by you | معدّل منك" if mine else "theme default | افتراضي السمة")
        self.ov_sw.setStyleSheet("background: %s; border: 1px solid %s; border-radius: 4px;"
                                 % (cur, THEMES[t]["border"]))
        self.ov_reset.setEnabled(mine)
        self.ov_reset_all.setEnabled(bool(_th.get_overrides(t)))

    def _ov_apply(self, t):
        if t == self.mw.mode:
            self.mw.apply_theme(t)
        self._ov_refresh()

    def _ov_pick(self):
        from PyQt5.QtWidgets import QColorDialog
        from PyQt5.QtGui import QColor
        from . import theme as _th
        t, k = self.theme.currentText(), self.ov_token.currentData()
        c = QColorDialog.getColor(QColor(THEMES[t][k]), self, T("Pick a colour | اختر لونًا"))
        if not c.isValid():
            return
        _th.set_override(t, k, c.name().upper())
        self.ov_state.setText(T("Saved. It stays after restart. | تم الحفظ. سيبقى بعد إعادة التشغيل."))
        self._ov_apply(t)

    def _ov_reset(self, everything):
        from . import theme as _th
        t, k = self.theme.currentText(), self.ov_token.currentData()
        _th.reset_overrides(t, None if everything else k)
        self.ov_state.setText(T("Back to the theme's own colours. | رجعت لألوان السمة الأصلية."))
        self._ov_apply(t)

    def _reset_editor(self):
        from . import editor as _ed
        self.mw.reset_editor_prefs()
        D = _ed.PREFS_DEFAULT
        for w_, v in ((self.ed_size, D["size"]), (self.ed_lh, D["line_height"]),
                      (self.ed_rb, D["rainbow_brackets"]), (self.ed_ri, D["rainbow_indent"])):
            w_.blockSignals(True)
            (w_.setChecked if isinstance(w_, QCheckBox) else w_.setValue)(v)
            w_.blockSignals(False)
        self.render_ws.blockSignals(True); self.render_ws.setChecked(True); self.render_ws.blockSignals(False)
        self.ed_family.blockSignals(True); self.ed_family.setCurrentFont(_ed._mono_font()); self.ed_family.blockSignals(False)

    def _reset_shortcuts(self):
        self.mw.reset_shortcuts()
        for key, edit in self._edits.items():
            edit.setKeySequence(QKeySequence(self.mw.shortcut_sequence(key)))
