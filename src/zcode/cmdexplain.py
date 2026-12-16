# -*- coding: utf-8 -*-
"""Command explainer: type a shell command, read what each part does, from this
machine's own man page or --help. Nothing is hardcoded and nothing is guessed -
a flag that is not on the page is listed as not found (see manflags.py)."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QPushButton, QTextBrowser,
                             QVBoxLayout, QWidget)

from . import manflags
from .i18n import T, set_textT


class CmdExplainPanel(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        row = QHBoxLayout()
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("tar -czf out.tgz /tmp | grep -v foo")
        self.edit.returnPressed.connect(self.explain_now)
        row.addWidget(self.edit, 1)
        self.btn = QPushButton("Explain | اشرح")
        self.btn.clicked.connect(lambda: self.explain_now())
        row.addWidget(self.btn)
        lay.addLayout(row)
        self.out = QTextBrowser()
        self.out.setOpenExternalLinks(False)
        lay.addWidget(self.out, 1)
        self.note = QLabel()
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self._say("Type a command and press Enter. Every line comes from this machine's own man page or --help. | "
                  "اكتب أمر واضغط Enter. كل سطر جاي من man page الجهاز نفسه أو من --help.")

    def _say(self, pair):
        set_textT(self.note, pair)

    def explain_now(self):
        text = self.edit.text().strip()
        if not text:
            self._say("Type a command first. | اكتب أمر الأول.")
            return
        try:
            recs = manflags.explain(text)
        except Exception as ex:                       # never leave a blank pane with no reason
            self._say(T("could not read this command: %s | تعذّر قراءة الأمر: %s" % (ex, ex)))
            self.out.setPlainText("")
            return
        if not recs:
            self._say("Nothing to explain in that line. | لا يوجد ما يمكن شرحه في هذا السطر.")
            self.out.setPlainText("")
            return
        lines, missing = [], 0
        for i, r in enumerate(recs, 1):
            head = "%d) %s" % (i, r["cmd"])
            lines.append(head)
            if r["source"]:
                lines.append("    %s %s" % (T("المصدر | source:"), r["source"]))
            for f in r["flags"]:
                extra = ("  [%s]" % f["cluster"]) if f.get("cluster") else ""
                lines.append("    %s%s  %s  (line %d)" % (f["flag"], extra, f["text"], f["line"]))
            for a in r["args"]:
                lines.append("    %s %s" % (T("وسيط | arg:"), a))
            if r.get("missing_cmd"):
                missing += 1          # the note already says the name is not a command here
            elif r["not_found"]:
                missing += len(r["not_found"])
                lines.append("    %s %s" % (T("غير موجود في صفحة الدليل على هذا الجهاز | not found on this machine's page:"), ", ".join(r["not_found"])))
            if r.get("note"):
                lines.append("    %s %s" % (T("ملاحظة | note:"), r["note"]))
            lines.append("")
        self.out.setPlainText("\n".join(lines).rstrip())
        if missing:
            self._say(T("%d part(s) were not found on this machine's own page and are listed as not found, not explained. | لم يُشرح %d جزء لأنه غير موجود في صفحة الجهاز، وكُتب «غير موجود» بدل شرحه." % (missing, missing)))
        else:
            self._say(T("Every part was found in this machine's own documentation. | كل جزء موجود في توثيق الجهاز نفسه."))
