# -*- coding: utf-8 -*-
"""The tab for row 201: a path or URL, the architecture it actually parsed, and
the list of what it could not resolve. Qt lives here, the scanning lives in
repoarch.py so it can be tested on its own."""
import os

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
                             QLineEdit, QFileDialog, QPlainTextEdit, QSplitter)

from .erdcanvas import BOX_W, ErdScene, ErdView
from .repoarch import scan_target
from .i18n import T, files_ar, set_textT


from .textdir import follow_content  # noqa: E402

class RepoArchPage(QWidget):
    """Draw a repo's modules, files and the imports between them."""

    FIT_FLOOR = 0.55

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        row = QHBoxLayout()
        self.path_e = QLineEdit()
        self.path_e.setPlaceholderText("مسار مجلد أو رابط ريبو عام | a folder path or a public repo URL")
        row.addWidget(self.path_e, 1)
        # row 201: the folders to skip were a constant in the code. The owner can
        # add his own here, comma separated, on top of the defaults.
        self.skip_e = QLineEdit()
        self.skip_e.setPlaceholderText("استثناءات إضافية: extern, third_party | extra folders to skip")
        self.skip_e.setToolTip(T("مجلدات تتشال من القراءة، مفصولة بفاصلة | folders to skip, comma separated"))
        row.addWidget(self.skip_e)
        self.browse_b = QPushButton("افتح مجلد | browse")
        self.draw_b = QPushButton("ارسم | draw")
        self.draw_b.setObjectName("accent")
        self.png_b = QPushButton("PNG")
        self.svg_b = QPushButton("SVG")
        self.fit_b = QPushButton("ملاءمة | fit")
        # row 201: isolate one module and what it talks to, and a way back
        self.layers_b = QPushButton("طبقات | layers")
        self.layers_b.setCheckable(True)
        self.save_b = QPushButton("احفظ التخطيط | save layout")
        self.iso_b = QPushButton("اعزل المحدد | isolate")
        self.all_b = QPushButton("الكل | show all")
        for w in (self.browse_b, self.draw_b, self.png_b, self.svg_b, self.fit_b,
                  self.iso_b, self.all_b, self.save_b, self.layers_b):
            row.addWidget(w)
        lay.addLayout(row)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setObjectName("hint")
        lay.addWidget(self.status)

        self.scene = ErdScene()
        self.scene.conn_key = "repoarch"
        self.view = ErdView(self.scene)
        self.missed = QPlainTextEdit()
        self.missed.setReadOnly(True)
        self.missed.setMinimumWidth(240)
        self.missed.setPlaceholderText("ما لم يُستطع حلّه | what could not be resolved")
        follow_content(self.missed, prose=True)   # row 73: a sentence about what was missed
        split = QSplitter(Qt.Horizontal)
        split.addWidget(self.view)
        split.addWidget(self.missed)
        split.setSizes([760, 300])
        lay.addWidget(split, 1)

        self.browse_b.clicked.connect(self.browse)
        self.draw_b.clicked.connect(self.draw)
        self.png_b.clicked.connect(lambda: self._export("png"))
        self.svg_b.clicked.connect(lambda: self._export("svg"))
        self.fit_b.clicked.connect(self.fit)
        self.iso_b.clicked.connect(self.isolate_selected)
        self.save_b.clicked.connect(self.save_layout)
        self.layers_b.toggled.connect(self.show_layers)
        self.all_b.clicked.connect(self.show_all)
        self.path_e.returnPressed.connect(self.draw)
        set_textT(self.status, "اكتب مسار مجلد أو رابط ريبو واضغط ارسم | type a folder path or a repo URL and press draw")

    # row 201: the layer view. Colours come from the words in the module path, by
    # the rule in repoarch.LAYER_WORDS, and the line says which rule was used.
    LAYER_COLORS = {"presentation": "#2f6fbf", "domain": "#2f8f5f", "data": "#a8542f"}

    def show_layers(self, on):
        from .repoarch import layer_of
        from PyQt5.QtGui import QColor
        counts = {}
        for name, box in self.scene.boxes.items():
            lay = layer_of(name) if on else None
            box.layer_color = QColor(self.LAYER_COLORS[lay]) if lay in self.LAYER_COLORS else None
            if lay:
                counts[lay] = counts.get(lay, 0) + 1
            box.update()
        if not on:
            set_textT(self.status, "الطبقات مقفولة | layers off")
            return False
        said = " · ".join("%s %d" % (k, v) for k, v in sorted(counts.items()))
        set_textT(self.status, "طبقات من أسماء المجلدات: %s · غير مصنّف %d | layers from folder names: %s"
                  % (said or "لا يوجد", len(self.scene.boxes) - sum(counts.values()), said or "none"))
        return True

    def save_layout(self):
        """Keep where the boxes are, for this repo and no other."""
        if not self.scene.boxes:
            set_textT(self.status, "لا يوجد رسم للحفظ | nothing drawn to save")
            return False
        self.scene.save_layout()
        set_textT(self.status, "تم حفظ التخطيط لهذا الريبو | layout saved for this repo")
        return True

    def isolate_selected(self):
        """Draw one module and the modules it is linked to, or say nothing is picked."""
        picked = [t for t, b in self.scene.boxes.items() if b.isSelected()]
        if not picked:
            set_textT(self.status, "اختار موديول من الرسم الأول | pick a module on the map first")
            return False
        self.scene.isolate(picked)
        set_textT(self.status, "معزول: %s | isolated: %s" % (" · ".join(picked), " · ".join(picked)))
        self.fit()
        return True

    def show_all(self):
        if not getattr(self.scene, "_all_tables", None):
            return False
        self.scene.show_all()
        set_textT(self.status, "رجع الكل | everything is back")
        self.fit()
        return True

    def browse(self):
        d = QFileDialog.getExistingDirectory(self, T("افتح مجلد الريبو | open the repo folder"))
        if d:
            self.path_e.setText(d)
            self.draw()

    def draw(self):
        target = self.path_e.text().strip()
        if not target:
            set_textT(self.status, "لا يوجد مسار ولا رابط | no path and no URL")
            return False
        set_textT(self.status, "بقرا الريبو… | reading the repo…")
        from PyQt5.QtWidgets import QApplication
        QApplication.processEvents()
        try:
            extra = [x.strip() for x in self.skip_e.text().split(",") if x.strip()]
            model = scan_target(target, exclude=extra)
        except Exception as e:
            self.scene.clear()
            self.scene.boxes, self.scene.edges = {}, []
            set_textT(self.status, "مقدرتش أقرا الريبو: %s | could not read the repo: %s" % (e, e))
            return False
        # row 201: the layout is kept per repo, not under one shared key
        import os as _os
        self.scene.conn_key = "repoarch:" + (_os.path.abspath(target) if _os.path.isdir(target)
                                            else target)
        order = [name for name, _cols in model["modules"]]
        self.scene._all_tables = list(order)
        self.scene._columns = {name: cols for name, cols in model["modules"]}
        self.scene._fks = [(a, af, b, bf) for a, af, b, bf in model["edges"]
                           if a in order and b in order]
        self.scene.show_tables(order)
        self.fit()
        self._fill_missed(model)
        set_textT(self.status, self._status_text(model))
        return True

    @staticmethod
    def _n(n, word):
        return "%d %s" % (n, word if n == 1 else word + "s")

    def _status_text(self, m):
        np_txt = ", ".join("%s %d" % (k, v) for k, v in sorted(m["not_parsed"].items()))
        extra_ar = (" · ملفات غير مقروءة: %s" % np_txt) if np_txt else ""
        extra_en = (" · not parsed: %s" % np_txt) if np_txt else ""
        cap_ar = (" · اتقرا %s وسيب %d" % (files_ar(m["files"]), m["skipped"])) if m["skipped"] else ""
        cap_en = (" · %d files read, %d left out" % (m["files"], m["skipped"])) if m["skipped"] else ""
        # row 201: entry points are the modules nothing imports, said on the line
        ent = m.get("entry") or []
        ent_ar = (" · نقاط الدخول: %s" % " · ".join(ent[:4])) if ent else ""
        ent_en = (" · entry points: %s" % " · ".join(ent[:4])) if ent else ""
        return ("%s: %d موديول · %s · %d علاقة بين موديولات · %d استيراد جوّه الموديول · %d غير محلول%s%s%s | "
                "%s: %d modules · %d files · %d cross-module imports · %d inside a module · %d unresolved%s%s%s"
                % (m["source"], len(m["modules"]), files_ar(m["files"]), len(m["edges"]), m["intra"],
                   len(m["unresolved"]), extra_ar, cap_ar, ent_ar,
                   m["source"], len(m["modules"]), m["files"], len(m["edges"]), m["intra"],
                   len(m["unresolved"]), extra_en, cap_en, ent_en))

    def _fill_missed(self, m):
        lines = ["%s: %s" % (rel, why) for rel, why in m["unresolved"][:60]]
        if len(m["unresolved"]) > 60:
            lines.append("… +%d more" % (len(m["unresolved"]) - 60))
        if not lines:
            lines.append(T("لا يوجد شيء غير محلول | nothing left unresolved"))
        self.missed.setPlainText("\n".join(lines))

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
            self.column_layout()
            rect = self.scene._target_rect()
            s = min((vp.width() - 10) / rect.width(), (vp.height() - 10) / rect.height())
            s = max(s, self.FIT_FLOOR)
        s = min(s, 1.6)
        self.view.scale(s, s)
        self.view.centerOn(rect.left() + (vp.width() / 2.0) / s,
                           rect.top() + (vp.height() / 2.0) / s)

    def column_layout(self):
        """A square-ish grid: one column hid every edge behind the boxes below it."""
        names = [n for n in self.scene._all_tables if n in self.scene.boxes]
        if not names:
            return
        import math
        cols = max(1, int(math.ceil(math.sqrt(len(names)))))
        tallest = max(self.scene.boxes[n].h for n in names)
        for i, name in enumerate(names):
            box = self.scene.boxes[name]
            box.setPos(40 + (i % cols) * (BOX_W + 90), 40 + (i // cols) * (tallest + 50))
        self.scene.update_edges()

    def _export(self, kind):
        if not self.scene.boxes:
            set_textT(self.status, "لا يوجد رسم للتصدير | nothing drawn to export")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export " + kind.upper(),
                                              "repo-architecture." + kind, "*." + kind)
        if not path:
            return
        try:
            getattr(self.scene, "export_" + kind)(path)
            from .savefeedback import saved
            saved(self, path, status=self.status)
        except Exception as e:
            set_textT(self.status, "خطأ في التصدير: %s | export error: %s" % (e, e))
