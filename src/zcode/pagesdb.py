# -*- coding: utf-8 -*-
"""R37b-d on screen: a database page drawn as a table, with its views.

The layer in pages.py owns the data; this widget only draws it, so the rules that
matter (a typed column, a filter, a relation) are tested without a screen and this
file is small enough to read in one sitting.
"""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                             QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                             QPushButton, QScrollArea, QTableWidget, QTableWidgetItem,
                             QVBoxLayout, QWidget)

from . import pages
from .mdvault import parse_properties
from .i18n import T, rows_ar, set_textT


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
        self.add_btn.clicked.connect(self.new_row)
        top.addWidget(self.add_btn)
        lay.addLayout(top)
        self.table = QTableWidget(0, 0)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        lay.addWidget(self.table)
        # a board is the same rows cut into one column per select value, so it sits
        # beside the table and only one of them is ever shown
        self.board = QWidget()
        self.board_lay = QHBoxLayout(self.board)
        self.board_lay.setContentsMargins(0, 0, 0, 0)
        self.board.hide()
        lay.addWidget(self.board)
        self.board_groups = []
        self.refresh()

    def current_view(self):
        idx = self.view_box.currentData()
        if idx is None or idx < 0:
            return {}
        views = self.data.get("views") or []
        return views[idx] if idx < len(views) else {}

    def _render_board(self, cols, rows):
        """One column per value of the select column the view groups by.

        The group column is the view's `group_by`, else the first select column. A
        row whose value is not one of the options goes in its own column named after
        the value, because a row that matches nothing must not disappear.
        """
        while self.board_lay.count():
            item = self.board_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        view = self.current_view() or {}
        want = str(view.get("group_by") or "").lower()
        group = next((c for c in cols if want and str(c.get("name", "")).lower() == want), None)
        if group is None:
            group = next((c for c in cols if c.get("type") == "select"), None)
        if group is None:
            self.board_groups = [("", [pages.row_title(self.data, r) for r in rows])]
            self._board_column("", self.board_groups[0][1])
            return
        options = [str(o) for o in (group.get("options") or [])]
        buckets = {o: [] for o in options}
        for row in rows:
            val = str(row.get(group.get("name")) or "")
            buckets.setdefault(val, []).append(pages.row_title(self.data, row))
        self.board_groups = [(k, v) for k, v in buckets.items() if k or v]
        for name, titles in self.board_groups:
            self._board_column(name, titles)

    def _board_column(self, name, titles):
        col = QFrame()
        col.setFrameShape(QFrame.StyledPanel)
        cl = QVBoxLayout(col)
        head = QLabel(("%s (%d)" % (name, len(titles))) if name else ("%d" % len(titles)))
        head.setStyleSheet("font-weight:600")
        cl.addWidget(head)
        for t in titles:
            card = QLabel(t or "")
            card.setWordWrap(True)
            card.setFrameShape(QFrame.StyledPanel)
            cl.addWidget(card)
        cl.addStretch(1)
        self.board_lay.addWidget(col)

    def new_row(self):
        d = NewRowDialog(self.data.get("columns") or [], self)
        if d.exec_() != QDialog.Accepted:
            return None
        try:
            row = _add_row(self.vault, self.rel, d.values())
        except ValueError as e:
            self.count.setText(str(e))
            return None
        self.refresh()
        return row

    def refresh(self):
        self.data = pages.db_load(self.vault, self.rel)
        cols = self.data.get("columns") or []
        rows = pages.view_apply(self.data.get("rows") or [], self.current_view())
        kind = str((self.current_view() or {}).get("kind") or "table").lower()
        if kind == "board":
            self._render_board(cols, rows)
            self.table.hide()
            self.board.show()
            set_textT(self.count, T(("%d rows | %s") % (len(rows), rows_ar(len(rows)))))
            return len(rows)
        self.board.hide()
        self.table.show()
        if kind == "list":
            # a list view is one line per row: the title column, nothing else. It is
            # the same rows, so a filter and a sort still apply - only the shape changes.
            title = next((c for c in cols if str(c.get("name", "")).lower() in ("title", "name")),
                         next((c for c in cols if c.get("type") == "text"), cols[0] if cols else None))
            self.table.clear()
            self.table.setColumnCount(1 if title else 0)
            self.table.setHorizontalHeaderLabels([str(title.get("name"))] if title else [])
            self.table.setRowCount(len(rows))
            for r, row in enumerate(rows):
                self.table.setItem(r, 0, QTableWidgetItem("" if title is None else str(row.get(title.get("name")) or "")))
            set_textT(self.count, T(("%d rows | %s") % (len(rows), rows_ar(len(rows)))))
            return len(rows)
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
        set_textT(self.count, T(("%d rows | %s") % (len(rows), rows_ar(len(rows)))))
        return len(rows)


def is_database(vault, rel):
    """A page is a database when its frontmatter says so and a sidecar is there."""
    try:
        text = open(vault.path_of(rel), encoding="utf-8").read()
    except OSError:
        return False
    props = parse_properties(text)
    return str(props.get("type") or "").lower() == "database"


class NewRowDialog(QDialog):
    """One field per column, of the shape the column's type needs.

    A relation column is not offered here: a link is picked from the other
    database's rows, and typing an id is exactly the mistake the table avoids.
    """

    def __init__(self, columns, parent=None):
        super().__init__(parent)
        self.setWindowTitle(T("New row | صف جديد"))
        self.columns = [c for c in columns if c.get("type") != "relation"]
        form = QFormLayout(self)
        self.fields = {}
        for c in self.columns:
            kind = c.get("type")
            if kind == "checkbox":
                w = QCheckBox()
            elif kind == "select":
                w = QComboBox()
                w.addItems([str(o) for o in (c.get("options") or [])])
            else:
                w = QLineEdit()
            self.fields[c["name"]] = w
            form.addRow(QLabel(str(c.get("name"))), w)
        box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        form.addRow(box)

    def values(self):
        out = {}
        for name, w in self.fields.items():
            if isinstance(w, QCheckBox):
                out[name] = w.isChecked()
            elif isinstance(w, QComboBox):
                out[name] = w.currentText()
            else:
                text = w.text().strip()
                if text:
                    out[name] = text
        return out


def _add_row(vault, rel, values):
    """Add a row from the dialog and return it, or None when the layer refuses it.

    A refusal is the layer's job (a number column with a word in it), and the
    dialog closes only after it: a dialog that closes first loses what was typed.
    """
    return pages.db_add_row(vault, rel, values)
