# Z Code themes: every palette key the QSS and the editor need.
ACCENT = "#E8B33C"
ACCENT_DIM = "#9A7420"

# Each theme: app chrome colors + editor colors in one dict.
# Keys: bg panel panel2 border text dim sel editor_bg gutter caret accent accent_dim
#       keyword string comment number operator cls func
#       term_bg term_fg
THEMES = {
    "Z Dark": dict(
        bg="#0B1020", panel="#111A2E", panel2="#16213A", border="#23304F",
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
        bg="#272822", panel="#1E1F1C", panel2="#2D2E27", border="#3E3D32",
        text="#F8F8F2", dim="#909080", sel="#49483E", editor_bg="#272822",
        gutter="#1E1F1C", caret="#F8F8F0", accent="#A6E22E", accent_dim="#6E9020",
        keyword="#FA4F8D", string="#E6DB74", comment="#939081", number="#AE81FF",
        operator="#FA4F8D", cls="#66D9EF", func="#A6E22E",
        caret_line="#3E3D32", indent_guide="#3A3B30",
        term_bg="#1E1F1C", term_fg="#F8F8F2", ghost="#75715E",
    ),
    "Z Light": dict(
        bg="#F5F0E4", panel="#FBF7EC", panel2="#EFE7D2", border="#D8CCAC",
        text="#1A2340", dim="#626875", sel="#E4D6A8", editor_bg="#FFFDF6",
        gutter="#EFE9D6", caret="#1A2340", accent="#8A6414", accent_dim="#B08D3C",
        keyword="#8A6414", string="#2E7D46", comment="#6D7483", number="#8B44AC",
        operator="#2B6EA6", cls="#0E7C74", func="#3A5FCD",
        caret_line="#EFE7CE", indent_guide="#D8CCAC",
        term_bg="#FFFDF6", term_fg="#1A2340", ghost="#9AA4BE",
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
        bg="#2E3440", panel="#3B4252", panel2="#434C5E", border="#4C566A",
        text="#D8DEE9", dim="#A7AEBE", sel="#434C5E", editor_bg="#2E3440",
        gutter="#3B4252", caret="#D8DEE9", accent="#88C0D0", accent_dim="#5E8B97",
        keyword="#81A1C1", string="#A3BE8C", comment="#939FB4", number="#B793B1",
        operator="#81A1C1", cls="#8FBCBB", func="#88C0D0",
        caret_line="#3B4252", indent_guide="#434C5E",
        term_bg="#2E3440", term_fg="#D8DEE9", ghost="#7B8798",
    ),
    "Solarized Dark": dict(
        bg="#002B36", panel="#073642", panel2="#0A4351", border="#184B5A",
        text="#A1ADAD", dim="#8E9E9F", sel="#164450", editor_bg="#002B36",
        gutter="#073642", caret="#FDF6E3", accent="#BD961C", accent_dim="#7A5E10",
        keyword="#859900", string="#2AA198", comment="#7C9499", number="#DE66A0",
        operator="#859900", cls="#B58900", func="#3A96D6",
        caret_line="#073642", indent_guide="#184B5A",
        term_bg="#002B36", term_fg="#93A1A1", ghost="#657B83",
    ),
    "Solarized Light": dict(
        bg="#FDF6E3", panel="#EEE8D5", panel2="#E3DCC3", border="#D3CDB4",
        text="#4F6268", dim="#566970", sel="#E8DFC0", editor_bg="#FDF6E3",
        gutter="#EEE8D5", caret="#073642", accent="#816200", accent_dim="#8A6A12",
        keyword="#677600", string="#207B74", comment="#637175", number="#C7337A",
        operator="#677600", cls="#8C6A00", func="#2074AF",
        caret_line="#EEE8D5", indent_guide="#D3CDB4",
        term_bg="#FDF6E3", term_fg="#586E75", ghost="#93A1A1",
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
        bg="#FFFFFF", panel="#F6F8FA", panel2="#EAEEF2", border="#D0D7DE",
        text="#1F2328", dim="#59636E", sel="#B6E3FF", editor_bg="#FFFFFF",
        gutter="#F6F8FA", caret="#1F2328", accent="#0969DA", accent_dim="#4D7FC0",
        keyword="#CF222E", string="#0A3069", comment="#59636E", number="#0550AE",
        operator="#CF222E", cls="#953800", func="#6639BA",
        caret_line="#F6F8FA", indent_guide="#D8DEE4",
        term_bg="#FFFFFF", term_fg="#1F2328", ghost="#8C959F",
    ),
}

DARK_THEMES = ("Z Dark", "Dracula", "Monokai", "High Contrast", "One Dark", "Nord", "Solarized Dark", "GitHub Dark")
DEFAULT_THEME = "Z Dark"

# legacy mode names from 2.0/2.1 settings
LEGACY = {"dark": "Z Dark", "light": "Z Light"}


def is_dark(theme):
    return theme in DARK_THEMES


_CURRENT = DEFAULT_THEME

def set_current(theme):
    global _CURRENT
    _CURRENT = theme

def current():
    return _CURRENT

def ui(theme=None):
    return THEMES.get(theme or _CURRENT, THEMES[DEFAULT_THEME])

def qss(theme=DEFAULT_THEME):
    c = THEMES.get(theme, THEMES[DEFAULT_THEME])
    accent = c["accent"]
    accent_dim = c["accent_dim"]
    on_accent = "#10131C" if is_dark(theme) or theme == "High Contrast" else "#FFFDF6"
    return f"""
QMainWindow, QDialog {{ background: {c['bg']}; }}
QWidget {{ color: {c['text']}; font-family: 'Segoe UI','Noto Sans',sans-serif; font-size: 13px; }}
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
    border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 2px;
}}
QTabBar::tab:selected {{ background: {c['editor_bg']}; color: {accent}; font-weight: 700; font-style: normal; font-family: 'Segoe UI','Noto Sans',sans-serif; border-bottom: 2px solid {accent}; }}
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
QPushButton:pressed {{ background: {c['sel']}; }}
QPushButton#accent {{ background: {accent}; color: {on_accent}; border: none; }}
QPushButton#accent:hover {{ background: {accent_dim}; color: {on_accent}; }}
QComboBox {{ background: {c['panel2']}; border: 1px solid {c['border']}; border-radius: 7px; padding: 5px 10px; }}
QComboBox QAbstractItemView {{ background: {c['panel']}; border: 1px solid {c['border']}; selection-background-color: {c['sel']}; }}
QStatusBar {{ background: {c['panel']}; border-top: 1px solid {c['border']}; color: {c['dim']}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 5px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {accent_dim}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {c['border']}; border-radius: 5px; min-width: 30px; }}
QScrollBar::handle:horizontal:hover {{ background: {accent_dim}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QToolTip {{ background: {c['panel2']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 5px 8px; }}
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
#subTabs QTabBar::tab {{ min-width: 100px; padding: 6px 16px; }}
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
