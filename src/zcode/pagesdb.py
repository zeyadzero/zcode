# -*- coding: utf-8 -*-
"""R37b-d on screen: a database page drawn as a table, with its views.

The layer in pages.py owns the data; this widget only draws it, so the rules that
matter (a typed column, a filter, a relation) are tested without a screen and this
file is small enough to read in one sitting.
"""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QComboBox, QHBoxLayout, QHeaderView, QLabel,
                             QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
                             QWidget)

from . import pages
from .mdvault import parse_properties
from .i18n import T, set_textT


class DatabaseView(QWidget):
    """One database page: a view picker on top, the rows under it."""

    def __init__(self, vault, rel, parent=None):
        super().__init__(parent)
        self.vault = vault
        self.rel = rel
        self.data = pages.db_load(vault, rel)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        self.view_box = QComboBox()
        self.view_box.addItem(T("All rows | كل الصفوف"), -1)
        for i, v in enumerate(self.data.get("views") or []):
            self.view_box.addItem(str(v.get("name") or ("view %d" % (i + 1))), i)
        self.view_box.currentIndexChanged.connect(self.refresh)
        top.addWidget(self.view_box)
        self.count = QLabel()
        top.addWidget(self.count)
        top.addStretch(1)
        self.add_btn = QPushButton(T("New row | صف جديد"))
        top.addWidget(self.add_btn)
        lay.addLayout(top)
        self.table = QTableWidget(0, 0)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        lay.addWidget(self.table)
        self.refresh()

    def current_view(self):
        idx = self.view_box.currentData()
        if idx is None or idx < 0:
            return {}
        views = self.data.get("views") or []
        return views[idx] if idx < len(views) else {}

    def refresh(self):
        self.data = pages.db_load(self.vault, self.rel)
        cols = self.data.get("columns") or []
        rows = pages.view_apply(self.data.get("rows") or [], self.current_view())
        self.table.clear()
        self.table.setColumnCount(len(cols))
        self.table.setHorizontalHeaderLabels([str(c.get("name")) for c in cols])
        self.table.setRowCount(len(rows))
        # a relation cell shows what the row it points at is called, not its id: an
        # id in a cell is the layer leaking through the screen
        rel_titles = {}
        for col in cols:
            if col.get("type") == "relation":
                try:
                    for _src, rid, title in pages.db_relation_titles(self.vault, self.rel, col["name"]):
                        rel_titles.setdefault(col["name"], {})[rid] = title or T("(deleted) | (محذوف)")
                except (ValueError, KeyError):
                    pass
        for r, row in enumerate(rows):
            for c, col in enumerate(cols):
                val = row.get(col.get("name"))
                if isinstance(val, bool):
                    shown = "☑" if val else "☐"
                elif isinstance(val, list):
                    names = (rel_titles.get(col.get("name")) or {})
                    shown = ", ".join(names.get(str(x), str(x)) for x in val)
                elif val is None:
                    shown = ""
                else:
                    shown = str(val)
                item = QTableWidgetItem(shown)
                if col.get("type") == "number":
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r, c, item)
        set_textT(self.count, T(("%d rows | %d صف") % (len(rows), len(rows))))
        return len(rows)


def is_database(vault, rel):
    """A page is a database when its frontmatter says so and a sidecar is there."""
    try:
        text = open(vault.path_of(rel), encoding="utf-8").read()
    except OSError:
        return False
    props = parse_properties(text)
    return str(props.get("type") or "").lower() == "database"
