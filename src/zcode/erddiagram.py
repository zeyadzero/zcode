"""ER diagram written as text (row 197, dbdiagram.io parity).

The canvas (erdcanvas.ErdScene) already draws a real ERD from a live SQL
connection. This page feeds the same canvas from erddsl.parse(), so a schema
can be typed or opened from a file and drawn with no server at all: boxes with
their columns, PK/FK markers, relationship lines, draggable boxes, pan and
zoom, and export to PNG / SVG.
"""
import os

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
                             QPlainTextEdit, QFileDialog, QSplitter)

from .erdcanvas import ErdScene, ErdView, _label_box_size
from .erddsl import parse, DslError, to_canvas_model
from .i18n import T, set_textT

EXAMPLE = """// مثال: متجر صغير - اكتب الجداول هنا أو افتح ملف
Table orgs {
  id integer [pk, increment]
  name varchar(120) [not null]
}

Table users {
  id integer [pk]
  email varchar(255) [not null, unique]
  org_id integer [ref: > orgs.id]
}

Table orders {
  id integer [pk]
  user_id integer [ref: > users.id]
  total numeric(10,2)
  status varchar(20)
}

Ref: orders.user_id > users.id
"""


class ErdDslPage(QWidget):
    """Text on the left, the drawn diagram on the right."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)

        bar = QHBoxLayout()
        self.draw_b = QPushButton("ارسم | draw")
        self.open_b = QPushButton("افتح | open")
        self.save_b = QPushButton("احفظ النص | save text")
        self.example_b = QPushButton("مثال | example")
        self.png_b = QPushButton("PNG")
        self.svg_b = QPushButton("SVG")
        self.fit_b = QPushButton("ملاءمة | fit")
        for w in (self.draw_b, self.open_b, self.save_b, self.example_b, self.png_b, self.svg_b, self.fit_b):
            bar.addWidget(w)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        bar.addWidget(self.status, 1)
        lay.addLayout(bar)

        self.text = QPlainTextEdit()
        self.text.setFont(QFont("DejaVu Sans Mono", 10))
        self.text.setPlaceholderText("Table name {\n  id integer [pk]\n  other_id integer [ref: > other.id]\n}")
        self.scene = ErdScene()
        self.scene.conn_key = "dsl"
        self.view = ErdView(self.scene)

        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.text)
        split.addWidget(self.view)
        split.setSizes([420, 700])
        lay.addWidget(split, 1)

        self.draw_b.clicked.connect(self.draw)
        self.open_b.clicked.connect(self.open_file)
        self.save_b.clicked.connect(self.save_text)
        self.example_b.clicked.connect(lambda: (self.text.setPlainText(EXAMPLE), self.draw()))
        self.png_b.clicked.connect(lambda: self._export("png"))
        self.svg_b.clicked.connect(lambda: self._export("svg"))
        self.fit_b.clicked.connect(self.fit)
        set_textT(self.status, "اكتب الجداول واضغط ارسم | write the tables and press draw")

    # ---------- drawing ----------
    def draw(self):
        raw = self.text.toPlainText()
        if not raw.strip():
            self.scene.clear()
            self.scene.boxes, self.scene.edges = {}, []
            set_textT(self.status, "لا يوجد نص بعد | nothing to draw yet")
            return False
        try:
            model = parse(raw)
        except DslError as e:
            self.scene.clear()
            self.scene.boxes, self.scene.edges = {}, []
            set_textT(self.status,
                      "غلط في السطر %d عمود %d: %s | error at line %d column %d: %s"
                      % (e.line, e.col, e.msg, e.line, e.col, e.msg))
            return False
        order, cols, fks, _fk_cols = to_canvas_model(model)
        # the table notes travel with the model to the boxes (row 197)
        self.scene._notes = model.get("notes", {})
        self.scene._enums = model.get("enums", {})
        self.scene._indexes = model.get("indexes", {})
        self.scene._all_tables = list(order)
        self.scene._columns = cols
        # erdcanvas draws (table, col, ref_table, ref_col); the relation glyph is ours
        self.scene._fks = [(t, c, rt, rc) for t, c, rt, rc, _rel in fks]
        # row 197: the pairs a join table stands for, so the scene can draw one N:N line
        from . import erddsl as _E
        try:
            self.scene.m2m_pairs = _E.many_to_many({"tables": model["tables"], "order": order,
                                                    "fks": fks})
        except Exception:
            self.scene.m2m_pairs = []
        self.scene.show_tables(order)
        # the layout travels in the text: // @pos lines put each box where it was
        _pos = model.get("positions") or {}
        for _t, (_x, _y) in _pos.items():
            _b = self.scene.boxes.get(_t)
            if _b is not None:
                _b.setPos(_x, _y)
        if _pos:
            self.scene.update_edges()
        self.scene.show_groups(model.get("groups") or {})
        self.fit()
        n_cols = sum(len(c) for c in cols.values())
        set_textT(self.status,
                  "الجداول: %d · الأعمدة: %d · العلاقات: %d | %d tables · %d columns · %d relations"
                  % (len(order), n_cols, len(fks), len(order), n_cols, len(fks)))
        return True

    FIT_FLOOR = 0.62          # below this a box is an unreadable sliver

    def fit(self):
        if not self.scene.boxes:
            return
        self.view.refresh_theme()
        self.view.resetTransform()
        rect = self.scene._target_rect()
        if rect.width() <= 0 or rect.height() <= 0:
            return
        vp = self.view.viewport()
        s = min((vp.width() - 10) / rect.width(), (vp.height() - 10) / rect.height())
        if s < self.FIT_FLOOR:
            # too wide for the pane: stand the tables in one column instead of shrinking them
            self.column_layout()
            rect = self.scene._target_rect()
            s = min((vp.width() - 10) / rect.width(), (vp.height() - 10) / rect.height())
            s = max(s, self.FIT_FLOOR)
        s = min(s, 2.0)
        self.view.scale(s, s)
        # open at the top of the diagram: centring a tall column cut off the first table's header
        self.view.centerOn(rect.left() + (vp.width() / 2.0) / s,
                           rect.top() + (vp.height() / 2.0) / s)

    def column_layout(self):
        y = 40
        for name in self.scene._all_tables:
            box = self.scene.boxes.get(name)
            if box is None:
                continue
            box.setPos(40, y)
            # Row 441: a 26 px gap left the relationship label no room beside its line, so the
            # label covered the line. The gap now carries the label's height as well.
            _lw, _lh = _label_box_size("x -> y", self.scene.font())
            y += box.h + max(26, int(_lh) + 26)
        self.scene.update_edges()

    # ---------- files ----------
    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open schema text", "",
                                              "Text (*.txt *.dbml *.sql);;All files (*)")
        if not path:
            return
        try:
            with open(path, encoding="utf-8") as fh:
                self.text.setPlainText(fh.read())
        except OSError as e:
            set_textT(self.status, "تعذّر فتح الملف: %s | cannot open the file: %s" % (e, e))
            return
        if self.draw():
            set_textT(self.status, "تم فتحه ورسمه من: %s | opened and drawn from: %s" % (path, path))

    def text_with_layout(self):
        """The editor's text plus where the boxes are now, as // @pos lines.

        The layout used to live only in QSettings per connection, so the same
        schema opened somewhere else drew itself in a default grid. Writing the
        positions into the text makes the file the whole diagram: text, notes and
        layout together. Old @pos lines are dropped first, so saving twice does
        not stack them.
        """
        import re as _re
        raw = self.text.toPlainText()
        keep = [ln for ln in raw.splitlines() if not _re.match(r"\s*//\s*@pos\s", ln)]
        while keep and not keep[-1].strip():
            keep.pop()
        pos = []
        for name in sorted(self.scene.boxes):
            b = self.scene.boxes[name]
            pos.append("// @pos %s %d %d" % (name, round(b.pos().x()), round(b.pos().y())))
        if not pos:
            return "\n".join(keep) + "\n"
        return "\n".join(keep) + "\n\n" + "\n".join(pos) + "\n"

    def save_text(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save schema text", "schema.dbml",
                                              "Text (*.txt *.dbml);;All files (*)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.text_with_layout())
        except OSError as e:
            set_textT(self.status, "تعذّر الحفظ: %s | cannot save: %s" % (e, e))
            return
        from .savefeedback import saved
        saved(self, path, status=self.status)

    def _export(self, kind):
        if not self.scene.boxes:
            set_textT(self.status, "لا يوجد رسم للتصدير | nothing drawn to export")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export " + kind.upper(), "er-diagram." + kind,
                                              "*." + kind)
        if not path:
            return
        try:
            getattr(self.scene, "export_" + kind)(path)
            from .savefeedback import saved
            saved(self, path, status=self.status)
        except Exception as e:
            set_textT(self.status, "خطأ في التصدير: %s | export error: %s" % (e, e))
