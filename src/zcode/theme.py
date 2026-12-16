# Z Code themes: every palette key the QSS and the editor need.
ACCENT = "#E8B33C"
ACCENT_DIM = "#9A7420"

# Each theme: app chrome colors + editor colors in one dict.
# Keys: bg panel panel2 border text dim sel editor_bg gutter caret accent accent_dim
#       keyword string comment number operator cls func
#       term_bg term_fg
THEMES = {
    "Z Dark": dict(
        bg="#0B1020", panel="#111A2E", panel2="#16213A", border="#2D3957",
        text="#E6EAF2", dim="#8B97B4", sel="#2A3A5F", editor_bg="#0D1426",
        gutter="#0A0F1E", caret="#E8B33C", accent="#E8B33C", accent_dim="#9A7420",
        keyword="#E8B33C", string="#7EC699", comment="#73809C", number="#D08CE0",
        operator="#6FB7E8", cls="#6FE3D0", func="#8FB8FF",
        caret_line="#18223C", indent_guide="#1E2B4A",
        term_bg="#0A0F1C", term_fg="#D6DEEB", ghost="#6E7B9E",
    ),
    "Dracula": dict(
        bg="#282A36", panel="#21222C", panel2="#2E3040", border="#44475A",
        text="#F8F8F2", dim="#8D92AA", sel="#44475A", editor_bg="#282A36",
        gutter="#21222C", caret="#F8F8F2", accent="#BD93F9", accent_dim="#7B5FB0",
        keyword="#FF79C6", string="#F1FA8C", comment="#8692B9", number="#BD93F9",
        operator="#FF79C6", cls="#8BE9FD", func="#50FA7B",
        caret_line="#343746", indent_guide="#3B3E52",
        term_bg="#1E1F29", term_fg="#F8F8F2", ghost="#6272A4",
    ),
    "Monokai": dict(
        bg="#272822", panel="#1E1F1C", panel2="#2D2E27", border="#47463C",
        text="#F8F8F2", dim="#909080", sel="#49483E", editor_bg="#272822",
        gutter="#1E1F1C", caret="#F8F8F0", accent="#A6E22E", accent_dim="#6E9020",
        keyword="#FA4F8D", string="#E6DB74", comment="#939081", number="#AE81FF",
        operator="#FA4F8D", cls="#66D9EF", func="#A6E22E",
        caret_line="#3E3D32", indent_guide="#3A3B30",
        term_bg="#1E1F1C", term_fg="#F8F8F2", ghost="#75715E",
    ),
    "Z Light": dict(
        bg="#F5F0E4", panel="#FBF7EC", panel2="#EFE7D2", border="#CEC4A7",
        text="#1A2340", dim="#626875", sel="#DACDA3", editor_bg="#FFFDF6",
        gutter="#EFE9D6", caret="#1A2340", accent="#8A6414", accent_dim="#B08D3C",
        keyword="#8A6414", string="#2E7D46", comment="#6D7483", number="#8B44AC",
        operator="#2B6EA6", cls="#0E7C74", func="#3A5FCD",
        caret_line="#EFE7CE", indent_guide="#D8CCAC",
        term_bg="#FBF7EC", term_fg="#1A2340", ghost="#7A84A0",
    ),
    "High Contrast": dict(
        bg="#000000", panel="#0A0A0A", panel2="#141414", border="#3A3A3A",
        text="#FFFFFF", dim="#B0B0B0", sel="#1F3A5F", editor_bg="#000000",
        gutter="#0A0A0A", caret="#FFFFFF", accent="#FFD700", accent_dim="#B89A00",
        keyword="#FFD700", string="#00E676", comment="#7C8BA0", number="#FF80FF",
        operator="#00BFFF", cls="#00FFFF", func="#FFFFFF",
        caret_line="#1A1A1A", indent_guide="#333333",
        term_bg="#000000", term_fg="#FFFFFF", ghost="#808080",
    ),
    "One Dark": dict(
        bg="#282C34", panel="#21252B", panel2="#2C313C", border="#3E4451",
        text="#ABB2BF", dim="#8E95A3", sel="#3E4451", editor_bg="#282C34",
        gutter="#21252B", caret="#528BFF", accent="#61AFEF", accent_dim="#3D6FA0",
        keyword="#C678DD", string="#98C379", comment="#8E96A5", number="#D19A66",
        operator="#56B6C2", cls="#E5C07B", func="#61AFEF",
        caret_line="#2C313C", indent_guide="#3B4048",
        term_bg="#21252B", term_fg="#ABB2BF", ghost="#6B7180",
    ),
    "Nord": dict(
        bg="#2E3440", panel="#3B4252", panel2="#434C5E", border="#535D70",
        text="#D8DEE9", dim="#A7AEBE", sel="#434C5E", editor_bg="#2E3440",
        gutter="#3B4252", caret="#D8DEE9", accent="#88C0D0", accent_dim="#5E8B97",
        keyword="#81A1C1", string="#A3BE8C", comment="#939FB4", number="#B793B1",
        operator="#81A1C1", cls="#8FBCBB", func="#88C0D0",
        caret_line="#3B4252", indent_guide="#434C5E",
        term_bg="#2E3440", term_fg="#D8DEE9", ghost="#7B8798",
    ),
    "Solarized Dark": dict(
        bg="#002B36", panel="#073642", panel2="#0A4351", border="#265562",
        text="#A1ADAD", dim="#8E9E9F", sel="#164450", editor_bg="#002B36",
        gutter="#073642", caret="#FDF6E3", accent="#BD961C", accent_dim="#7A5E10",
        keyword="#859900", string="#2AA198", comment="#7C9499", number="#DE66A0",
        operator="#859900", cls="#B58900", func="#3A96D6",
        caret_line="#073642", indent_guide="#184B5A",
        term_bg="#002B36", term_fg="#93A1A1", ghost="#657B83",
    ),
    "Solarized Light": dict(
        bg="#FDF6E3", panel="#EEE8D5", panel2="#E3DCC3", border="#C6C2AC",
        text="#4F6268", dim="#566970", sel="#D9D2B7", editor_bg="#FDF6E3",
        gutter="#EEE8D5", caret="#073642", accent="#816200", accent_dim="#8A6A12",
        keyword="#677600", string="#207B74", comment="#637175", number="#C7337A",
        operator="#677600", cls="#8C6A00", func="#2074AF",
        caret_line="#EEE8D5", indent_guide="#D3CDB4",
        term_bg="#FDF6E3", term_fg="#586E75", ghost="#7C8E90",
    ),
    "GitHub Dark": dict(
        bg="#0D1117", panel="#161B22", panel2="#1C2128", border="#30363D",
        text="#C9D1D9", dim="#8B949E", sel="#163B6E", editor_bg="#0D1117",
        gutter="#0D1117", caret="#58A6FF", accent="#58A6FF", accent_dim="#2F5F9E",
        keyword="#FF7B72", string="#A5D6FF", comment="#8B949E", number="#79C0FF",
        operator="#FF7B72", cls="#FFA657", func="#D2A8FF",
        caret_line="#161B22", indent_guide="#21262D",
        term_bg="#0D1117", term_fg="#C9D1D9", ghost="#6E7681",
    ),
    "GitHub Light": dict(
        bg="#FFFFFF", panel="#F6F8FA", panel2="#EAEEF2", border="#C7CED5",
        text="#1F2328", dim="#59636E", sel="#B6E3FF", editor_bg="#FFFFFF",
        gutter="#F6F8FA", caret="#1F2328", accent="#0969DA", accent_dim="#4D7FC0",
        keyword="#CF222E", string="#0A3069", comment="#59636E", number="#0550AE",
        operator="#CF222E", cls="#953800", func="#6639BA",
        caret_line="#F6F8FA", indent_guide="#D8DEE4",
        term_bg="#FFFFFF", term_fg="#1F2328", ghost="#8C959F",
    ),
}


# ---- 3.90.9: Rider (JetBrains) and Visual Studio families as real themes ----
# Palette sources (see the release note for what is published vs interpolated):
#  Rider Darcula / Rider Light: dark and light schemes inspired by the JetBrains
#  editor look (not exact copies); chrome and ANSI16 partly interpolated.
#  VS Dark / VS Light: Visual Studio "Dark+/Light+" editor tokens and the
#  VS Code integrated-terminal ANSI16 (published).  VS Blue: interpolated
#  (see note), no published editor scheme.
THEMES.update({
    "Rider Darcula": dict(
        bg="#2B2D30", panel="#3C3F41", panel2="#45494A", border="#575A5B",
        text="#BBBBBB", dim="#A9A9A9", sel="#214283", editor_bg="#2B2B2B",
        gutter="#313335", caret="#BBBBBB", accent="#82ADD8", accent_dim="#3A6C9E",
        keyword="#D6803A", string="#7C9B69", comment="#929292", number="#6897BB",
        operator="#A9B7C6", cls="#A9B7C6", func="#FFC66D",
        caret_line="#323232", indent_guide="#3F4142",
        term_bg="#2B2B2B", term_fg="#BBBBBB", ghost="#7F7F7F",
        ansi16=["#000000", "#FF6B68", "#A8C023", "#D6BF55", "#5394EC", "#AE8ABE", "#299999", "#BBBBBB",
                "#555555", "#FF8785", "#A8C023", "#FFFF00", "#7EAEF1", "#FF99FF", "#6CDADA", "#FFFFFF"],
    ),
    "Rider Light": dict(
        bg="#F7F8FA", panel="#F2F2F2", panel2="#E6E9EE", border="#C9CCD6",
        text="#080808", dim="#696D7A", sel="#A6D2FF", editor_bg="#FFFFFF",
        gutter="#F0F0F0", caret="#000000", accent="#3068D8", accent_dim="#5C8CF0",
        keyword="#0033B3", string="#067D17", comment="#6A6E78", number="#1750EB",
        operator="#080808", cls="#00627A", func="#00627A",
        caret_line="#FCFAED", indent_guide="#E0E0E0",
        term_bg="#FFFFFF", term_fg="#080808", ghost="#7A7E87",
        ansi16=["#000000", "#C7222D", "#0F7B24", "#8A6D00", "#0033B3", "#871094", "#007A7A", "#6E6E6E",
                "#595959", "#E0343F", "#1A9B34", "#A68500", "#1750EB", "#A12CB0", "#009A9A", "#262626"],
    ),
    "VS Dark": dict(
        bg="#1F1F1F", panel="#252526", panel2="#2D2D30", border="#3F3F46",
        text="#D4D4D4", dim="#9D9D9D", sel="#264F78", editor_bg="#1E1E1E",
        gutter="#1E1E1E", caret="#AEAFAD", accent="#2E92D5", accent_dim="#005A9E",
        keyword="#569CD6", string="#CE9178", comment="#6A9955", number="#B5CEA8",
        operator="#D4D4D4", cls="#4EC9B0", func="#DCDCAA",
        caret_line="#282828", indent_guide="#404040",
        term_bg="#1E1E1E", term_fg="#CCCCCC", ghost="#7A7A7A",
        ansi16=["#000000", "#CD3131", "#0DBC79", "#E5E510", "#2472C8", "#BC3FBC", "#11A8CD", "#E5E5E5",
                "#666666", "#F14C4C", "#23D18B", "#F5F543", "#3B8EEA", "#D670D6", "#29B8DB", "#E5E5E5"],
    ),
    "VS Light": dict(
        bg="#F3F3F3", panel="#F3F3F3", panel2="#E7E7E7", border="#C3C5D2",
        text="#1E1E1E", dim="#616161", sel="#ADD6FF", editor_bg="#FFFFFF",
        gutter="#FFFFFF", caret="#000000", accent="#0071BE", accent_dim="#3399DD",
        keyword="#0000FF", string="#A31515", comment="#007A00", number="#098658",
        operator="#000000", cls="#267F99", func="#795E26",
        caret_line="#F5F5F5", indent_guide="#D3D3D3",
        term_bg="#FFFFFF", term_fg="#333333", ghost="#767676",
        ansi16=["#000000", "#CD3131", "#007A00", "#7D8000", "#0451A5", "#BC05BC", "#057A99", "#555555",
                "#666666", "#CD3131", "#0F8A0F", "#8F9400", "#0451A5", "#BC05BC", "#057A99", "#444444"],
    ),
    "VS Blue": dict(
        bg="#CFD6E5", panel="#DDE3F0", panel2="#C4CDE0", border="#8F9DBE",
        text="#1E1E1E", dim="#4A5776", sel="#A1B7DB", editor_bg="#FFFFFF",
        gutter="#EEF1F8", caret="#000000", accent="#3A5A9B", accent_dim="#6F87BC",
        keyword="#0000FF", string="#A31515", comment="#007A00", number="#098658",
        operator="#000000", cls="#267F99", func="#795E26",
        caret_line="#EEF1F8", indent_guide="#CCD3E4",
        term_bg="#FFFFFF", term_fg="#1E1E1E", ghost="#6B7590",
        ansi16=["#000000", "#CD3131", "#007A00", "#7D8000", "#0451A5", "#BC05BC", "#057A99", "#555555",
                "#666666", "#CD3131", "#0F8A0F", "#8F9400", "#0451A5", "#BC05BC", "#057A99", "#444444"],
    ),
})

DARK_THEMES = ("Z Dark", "Dracula", "Monokai", "High Contrast", "One Dark", "Nord", "Solarized Dark", "GitHub Dark", "Rider Darcula", "VS Dark")
DEFAULT_THEME = "Z Dark"

# legacy mode names from 2.0/2.1 settings
LEGACY = {"dark": "Z Dark", "light": "Z Light"}


def is_dark(theme):
    return theme in DARK_THEMES


_CURRENT = DEFAULT_THEME

_WARNED = set()


def theme_by_name(name):
    """The theme dict for an exact name, or ValueError naming the valid ones.

    A tool or a test that is told a theme name has to be told when the name is
    not a theme: is_dark("dark") is False, so a silent fallback measures the
    wrong polarity and reports a clash that is not there (row 320).
    """
    if name in THEMES:
        return THEMES[name]
    raise ValueError("no theme %r - valid: %s" % (name, ", ".join(sorted(THEMES))))


def _warn_once(name):
    if name not in _WARNED:
        _WARNED.add(name)
        import sys
        sys.stderr.write("zcode.theme: no theme %r, using %s\n" % (name, DEFAULT_THEME))


def set_current(theme):
    global _CURRENT
    if theme not in THEMES:
        _warn_once(theme)
    _CURRENT = theme

def current():
    return _CURRENT

def ui(theme=None):
    name = theme or _CURRENT
    if name not in THEMES:
        _warn_once(name)
    return THEMES.get(name, THEMES[DEFAULT_THEME])

def _toward(colour, surface, amount):
    """`colour` moved `amount` of the way to `surface` (0..1). Used for disabled text: the
    theme's own dim colour is close to the normal text in a couple of themes, so the disabled
    state is derived from it and always reads fainter than an enabled button (row 411)."""
    def parts(h):
        h = h.lstrip("#")
        return [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    a, b = parts(colour), parts(surface)
    return "#%02x%02x%02x" % tuple(int(round(x + (y - x) * amount)) for x, y in zip(a, b))


def qss(theme=DEFAULT_THEME):
    if theme not in THEMES:
        _warn_once(theme)
    c = THEMES.get(theme, THEMES[DEFAULT_THEME])
    accent = c["accent"]
    accent_dim = c["accent_dim"]
    on_accent = "#10131C" if is_dark(theme) or theme == "High Contrast" else "#FFFDF6"
    disabled_text = _toward(c["dim"], c["panel"], 0.45)
    # the one colour that says "this button destroys": same rule as editor_colors()
    error = "#E58289" if is_dark(theme) else "#C0392B"
    return f"""
QMainWindow, QDialog {{ background: {c['bg']}; }}
QWidget {{ color: {c['text']}; font-family: 'Segoe UI','Noto Sans',sans-serif; font-size: 13px; }}
/* a page inside a dock: it paints its own ground, so the gaps between the
   buttons are the theme's, not whatever was under the widget */
QWidget#vaultPage, QWidget#docPage {{ background: {c['bg']}; }}
QFrame#pageBar {{ background: {c['panel']}; border: none; border-bottom: 1px solid {c['border']}; }}
QFrame#pageBar QLabel, QFrame#pageBar QWidget {{ background: transparent; }}
QLabel#hint {{ color: {c['dim']}; background: transparent; }}
QFrame#pageRule {{ background: {c['border']}; border: none; }}
QMenuBar {{ background: {c['panel']}; border-bottom: 1px solid {c['border']}; padding: 2px; }}
QMenuBar::item {{ padding: 5px 12px; border-radius: 6px; }}
QMenuBar::item:selected {{ background: {c['panel2']}; }}
QMenu {{ background: {c['panel']}; border: 1px solid {c['border']}; padding: 4px; }}
QMenu::item {{ padding: 6px 24px 6px 12px; border-radius: 5px; }}
QMenu::item:selected {{ background: {c['sel']}; }}
QToolBar {{ background: {c['panel']}; border: 1px solid {c['border']}; spacing: 6px; padding: 6px; }}
QToolBar::separator {{ background: {c['border']}; width: 1px; height: 1px; margin: 4px 6px; }}
QToolButton {{ background: transparent; border-radius: 7px; padding: 6px 10px; font-weight: 600; }}
QToolButton:hover {{ background: {c['panel2']}; }}
QToolButton:pressed {{ background: {c['sel']}; }}
QToolButton:checked {{ background: {c['sel']}; color: {accent}; }}
QToolButton#tabStep {{ background: {c['panel']}; border: 1px solid {c['border']}; border-radius: 6px; padding: 2px 7px; font-weight: 700; color: {c['text']}; }}
QToolButton#tabStep:hover {{ background: {c['panel2']}; border-color: {accent}; color: {accent}; }}
QToolButton#tabStep:pressed {{ background: {c['sel']}; border-color: {accent}; }}
QToolButton#tabStep:disabled {{ color: {c['dim']}; border-color: {c['border']}; }}
QSplitter::handle {{ background: {c['border']}; }}
QSplitter::handle:hover {{ background: {accent}; }}
QMainWindow::separator {{ background: {c['border']}; width: 4px; height: 4px; }}
QMainWindow::separator:hover {{ background: {accent}; }}
QSplitter::handle:horizontal {{ width: 4px; }}
QSplitter::handle:vertical {{ height: 4px; }}
QDockWidget {{ color: {c['text']}; font-weight: 700; }}
QDockWidget::title {{ background: {c['panel']}; padding: 8px 12px; border-bottom: 1px solid {c['border']}; }}
QDockWidget::close-button, QDockWidget::float-button {{
    background: {c['panel2']}; border-radius: 6px; padding: 2px;
}}
QDockWidget::close-button:hover, QDockWidget::float-button:hover {{ background: {c['sel']}; }}
QTreeView, QListView, QTreeWidget, QListWidget {{
    background: {c['panel']}; border: none; outline: none; padding: 4px;
}}
QTreeView::item, QTreeWidget::item {{ padding: 3px 4px; border-radius: 5px; }}
QTreeView::item:selected, QListView::item:selected, QListWidget::item:selected {{
    background: {c['sel']}; color: {c['text']};
}}
QTreeView::item:hover, QListWidget::item:hover {{ background: {c['panel2']}; }}
QTabWidget::pane {{ border: none; background: {c['bg']}; }}
QTabBar::tab {{
    background: {c['panel']}; color: {c['dim']}; padding: 8px 18px;
    /* same face for selected and plain tabs: the selected tab used to get a
       different family, whose taller ascent clipped the tops of its capitals */
    font-family: 'Segoe UI','Noto Sans',sans-serif;
    border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 2px;
    /* the same 2px under every tab, transparent when unselected: selecting a tab
       must not shift its label up into the frame (clipped capitals in light) */
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{ background: {c['editor_bg']}; color: {accent}; font-style: normal; border-bottom: 2px solid {accent}; }}
/* no bold on the selected tab: the bold face at the tab font size has a taller
   ascent than the tab's text box, which clipped the tops of its capitals.
   Selection is carried by the accent colour and the 2px underline. */
QTabBar::tab:hover:!selected {{ background: {c['panel2']}; }}
QPlainTextEdit, QTextEdit, QLineEdit, QSpinBox, QDoubleSpinBox {{
    color: {c['text']}; background: {c['editor_bg']}; border: 1px solid {c['border']}; border-radius: 8px;
    selection-background-color: {c['sel']}; padding: 4px;
}}
QLineEdit {{ padding: 7px 10px; }}
QSpinBox, QDoubleSpinBox {{ padding: 5px 8px; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus {{ border-color: {accent_dim}; }}
QPushButton {{
    background: {c['panel2']}; border: 1px solid {c['border']}; border-radius: 8px;
    padding: 7px 14px; font-weight: 600;
}}
QPushButton:hover {{ border-color: {accent}; color: {accent}; }}
QPushButton:disabled {{
    color: {disabled_text}; background: {c['panel']}; border: 1px solid {c['border']};
}}
QPushButton:pressed {{ background: {c['sel']}; }}
QPushButton#accent {{ background: {accent}; color: {on_accent}; border: none; }}
QPushButton#accent:hover {{ background: {accent_dim}; color: {on_accent}; }}
QPushButton#danger {{ background: {c['panel2']}; color: {error}; border: 1px solid {error}; }}
QPushButton#danger:hover {{ background: {error}; color: {on_accent}; border-color: {error}; }}
QPushButton#danger:focus {{ border: 2px solid {error}; }}
QComboBox {{ background: {c['panel2']}; border: 1px solid {c['border']}; border-radius: 7px; padding: 5px 10px; }}
QComboBox QAbstractItemView {{ background: {c['panel']}; border: 1px solid {c['border']}; selection-background-color: {c['sel']}; }}
QStatusBar {{ background: {c['panel']}; border-top: 1px solid {c['border']}; color: {c['dim']}; }}
QScrollBar:vertical {{ background: {c['panel2']}; width: 10px; margin: 0px; border: none; }}
QScrollBar::handle:vertical {{ background: {accent_dim}; border-radius: 5px; min-height: 34px; }}
QScrollBar::handle:vertical:hover {{ background: {accent}; }}
QScrollBar:horizontal {{ background: {c['panel2']}; height: 10px; margin: 0px; border: none; }}
QScrollBar::handle:horizontal {{ background: {accent_dim}; border-radius: 5px; min-width: 34px; }}
QScrollBar::handle:horizontal:hover {{ background: {accent}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QToolTip {{ background: {c['panel2']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 5px 8px; }}
/* row 383: floating surfaces (completion dropdown, palette popups) get elevation: a lighter
   fill than the pane and one pixel of border, so the edge is visible on any pane colour. */
QListWidget#zcFloating, QWidget#zcFloating {{ background: {c['panel2']}; border: 1px solid {c['border']}; border-radius: 6px; padding: 3px; }}
QDialog#zcFloatingDialog {{ background: {c['panel2']}; border: 1px solid {c['border']}; }}
QHeaderView::section {{ background: {c['panel']}; border: none; padding: 6px; color: {c['dim']}; font-weight: 700; }}
QTableWidget {{ background: {c['panel']}; gridline-color: {c['border']}; border: none; }}
QTableCornerButton::section {{ background: {c['panel']}; border: none; }}
QTableWidget QTableCornerButton::section {{ background: {c['panel']}; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QCheckBox, QRadioButton {{ spacing: 8px; }}
QGroupBox {{ border: 1px solid {c['border']}; border-radius: 8px; margin-top: 12px; padding-top: 10px; font-weight: 700; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 6px; color: {accent}; }}
QProgressBar {{ background: {c['panel2']}; border: 1px solid {c['border']}; border-radius: 6px; text-align: center; }}
QProgressBar::chunk {{ background: {accent}; border-radius: 5px; }}
#banner {{ background: {c['panel']}; color: {accent}; font-weight: 700; padding: 4px; border-top: 1px solid {c['border']}; }}
#brand {{ padding: 0 8px; }}
#hint {{ color: {c['dim']}; }}
#crumbs {{ background: {c['panel']}; color: {c['dim']}; padding: 4px 12px; border-bottom: 1px solid {c['border']}; }}
#crumbs b {{ color: {c['text']}; }}
#activityBar {{ background: {c['panel']}; border: none; border-right: 1px solid {c['border']}; }}
#activityBar QToolButton {{ padding: 10px; margin: 2px; }}
#activityBar QToolButton:checked {{ border-left: 2px solid {accent}; }}
#netCanvas {{ background: {c['editor_bg']}; border: none; }}
#netBar {{ background: {c['panel']}; border-top: 1px solid {c['border']}; }}
#netBarLbl {{ color: {c['dim']}; }}
#netConsole {{ background: {c['term_bg']}; color: {c['term_fg']}; font-family: monospace; border: 1px solid {c['border']}; }}
#subTabs QTabBar::tab {{ min-width: 44px; min-height: 22px; padding: 7px 8px; }}   /* row 399: the 100px floor + 32px padding made every sub-tab 134px, so a four-tab strip needed 536px and the last tab was cut at the edge (the guide measured 62 of 132 px of 'Saved'). 44 + 16 lets four tabs fit 264px and keeps whole names from 330px up. */
#editorTabs QTabBar::tab {{ padding: 7px 12px; }}
#welcomeCard {{ padding: 8px; border: 1px solid {c['border']}; border-radius: 8px; }}
#welcomeTip {{ padding: 10px; background: {c['panel2']}; border-radius: 8px; color: {accent}; }}
"""


def editor_colors(theme=DEFAULT_THEME):
    c = THEMES.get(theme, THEMES[DEFAULT_THEME])
    return dict(
        paper=c["editor_bg"], text=c["text"], gutter_bg=c["gutter"],
        margin_fg=c["dim"], caret=c["caret"], sel_bg=c["sel"],
        gutter=c["gutter"], border=c["border"], sel=c["sel"], panel=c["caret_line"],
        keyword=c["keyword"], string=c["string"], comment=c["comment"],
        number=c["number"], operator=c["operator"], cls=c["cls"], func=c["func"],
        indent_guide=c["indent_guide"], ghost=c["ghost"],
        accent=c["accent"], error="#E58289" if is_dark(theme) else "#C0392B",
    )


# ---- 16-colour terminal palette per theme ----
_DARK_ANSI = ["#5B6577", "#E06C75", "#7EC699", "#E5C07B", "#61AFEF", "#C678DD", "#56B6C2", "#ABB2BF",
              "#5C6370", "#F48A93", "#9AE6B4", "#F2D49B", "#8FB8FF", "#D8A0E8", "#8FE8E0", "#FFFFFF"]
_LIGHT_ANSI = ["#2B2B2B", "#B3261E", "#1B7F3B", "#8A6100", "#1F5FBF", "#8E3FB0", "#0F7C86", "#5A5A5A",
               "#6B6B6B", "#D13B32", "#2E9E52", "#A97800", "#3D7BE0", "#A95CC9", "#1F9AA6", "#111111"]


def ansi16(theme=None):
    """The theme's own ANSI16 (own list, else the shared dark/light list),
    with the user's per-theme overrides on top."""
    name = theme or _CURRENT
    c = THEMES.get(name, THEMES[DEFAULT_THEME])
    return list(c.get("ansi16") or (_DARK_ANSI if is_dark(name) else _LIGHT_ANSI))


# ---- per-theme colour overrides (persist; base palette is never lost) ----
import copy as _copy
_BASE = {}
OVERRIDE_TOKENS = ("text", "dim", "accent", "term_fg", "term_bg", "caret", "sel", "ghost")


def _qs():
    from PyQt5.QtCore import QSettings
    return QSettings("Zeyad", "Z Code")


def _remember_base(theme):
    if theme not in _BASE and theme in THEMES:
        _BASE[theme] = _copy.deepcopy(THEMES[theme])


def get_overrides(theme):
    st = _qs()
    out = {}
    for t in OVERRIDE_TOKENS:
        v = st.value("theme_override/%s/%s" % (theme, t), "")
        if v:
            out[t] = str(v)
    return out


def apply_overrides(theme=None):
    """Re-apply the saved overrides for one theme (or all) onto THEMES."""
    for name in ([theme] if theme else list(THEMES)):
        _remember_base(name)
        THEMES[name].clear()
        THEMES[name].update(_copy.deepcopy(_BASE[name]))
        THEMES[name].update(get_overrides(name))


def set_override(theme, token, color):
    _remember_base(theme)
    _qs().setValue("theme_override/%s/%s" % (theme, token), color)
    apply_overrides(theme)


def reset_overrides(theme, token=None):
    st = _qs()
    for t in ([token] if token else OVERRIDE_TOKENS):
        st.remove("theme_override/%s/%s" % (theme, t))
    apply_overrides(theme)


def base_color(theme, token):
    _remember_base(theme)
    return _BASE[theme][token]


def app_palette(theme=DEFAULT_THEME):
    """3.90.12: a QPalette built from the theme tokens. Widgets the stylesheet
    does not paint (tab scroll arrows, corner buttons, the strip behind them,
    native dialogs) otherwise take the SYSTEM palette: a light desktop put white
    blocks into dark themes and a dark desktop put black blocks into light ones."""
    from PyQt5.QtGui import QPalette, QColor
    c = THEMES.get(theme, THEMES[DEFAULT_THEME])
    p = QPalette()
    def q(k):
        return QColor(c[k])
    dim = q("dim")
    for grp in (QPalette.Active, QPalette.Inactive, QPalette.Disabled):
        off = grp == QPalette.Disabled
        p.setColor(grp, QPalette.Window, q("bg"))
        p.setColor(grp, QPalette.WindowText, dim if off else q("text"))
        p.setColor(grp, QPalette.Base, q("editor_bg"))
        p.setColor(grp, QPalette.AlternateBase, q("panel"))
        p.setColor(grp, QPalette.Text, dim if off else q("text"))
        p.setColor(grp, QPalette.Button, q("panel"))
        p.setColor(grp, QPalette.ButtonText, dim if off else q("text"))
        p.setColor(grp, QPalette.Highlight, q("sel"))
        p.setColor(grp, QPalette.HighlightedText, q("text"))
        p.setColor(grp, QPalette.ToolTipBase, q("panel2"))
        p.setColor(grp, QPalette.ToolTipText, q("text"))
        p.setColor(grp, QPalette.Link, q("accent"))
        p.setColor(grp, QPalette.Light, q("panel2"))
        p.setColor(grp, QPalette.Midlight, q("panel2"))
        p.setColor(grp, QPalette.Mid, q("border"))
        p.setColor(grp, QPalette.Dark, q("border"))
        p.setColor(grp, QPalette.Shadow, q("border"))
        try:
            p.setColor(grp, QPalette.PlaceholderText, dim)
        except Exception:
            pass
    return p


# --- R49: window-level stylesheet -------------------------------------------------
# Setting the sheet on QApplication repolishes every widget in the process, which cost
# ~2.5 s on the 5 600-widget main window. Setting it on the window repolishes the same
# tree but skips the application-wide pass (~0.4 s) and renders identical pixels.
_ROOT_QSS = ""


_BASE_STACK = "'Segoe UI','Noto Sans',sans-serif"
# One UI language at a time: in Arabic the first family has to be one that
# really has Arabic glyphs. If it is not, Qt measures the text with the Latin
# font and paints it with a fallback whose glyphs are taller and wider, so the
# tops of the letters get shaved and the last letter of a button is cut.
_AR_STACK = "'Noto Naskh Arabic','Noto Kufi Arabic','DejaVu Sans','Noto Sans',sans-serif"
_FONT_STACK = _BASE_STACK


def set_language_font(lang):
    """Pick the font stack for the UI language; the sheet is rebuilt from it."""
    global _FONT_STACK
    _FONT_STACK = _AR_STACK if lang == "ar" else _BASE_STACK
    return _FONT_STACK


def set_root_qss(widget, css=None):
    """Store the active sheet and apply it to one root widget.

    The font stack is swapped for the current UI language every time, so a
    live language switch repaints with the right font instead of a fallback.
    """
    global _ROOT_QSS, _BASE_QSS
    if css is not None:
        _BASE_QSS = css
    if _BASE_QSS:
        _ROOT_QSS = _BASE_QSS.replace(_BASE_STACK, _FONT_STACK)
    if widget is not None and _ROOT_QSS:
        widget.setStyleSheet(_ROOT_QSS)
    return _ROOT_QSS


def root_qss():
    """The sheet currently in force, or "" before the first theme is applied."""
    return _ROOT_QSS


def restyle_window(widget):
    """Give a top-level window (popped-out panel, parentless dialog) the active sheet."""
    if widget is not None and _ROOT_QSS and widget.styleSheet() != _ROOT_QSS:
        widget.setStyleSheet(_ROOT_QSS)

def dark_titlebar(widget):
    """Ask the window manager to draw a dark title bar for this window.

    The frame belongs to the window manager, so the app cannot colour it directly; the
    convention every GTK/xfwm4 session understands is the _GTK_THEME_VARIANT property. Set
    after the window is created, and re-set when it is shown again (a re-created X window
    loses its properties).
    """
    if widget is None:
        return False
    try:
        wid = int(widget.winId())
    except Exception:
        return False
    try:
        import subprocess
        r = subprocess.run(["xprop", "-id", str(wid), "-f", "_GTK_THEME_VARIANT", "8u",
                            "-set", "_GTK_THEME_VARIANT", "dark"],
                           capture_output=True, timeout=3)
        return r.returncode == 0
    except Exception:
        return False
