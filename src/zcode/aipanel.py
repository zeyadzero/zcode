"""AI assistant panel: chat with the user's own provider.

The API key lives in memory for the session and is written to this machine's
local settings (ai/api_key) only when the user presses Save. Provider, base
URL and model persist as ordinary preferences.
All network I/O runs on a worker thread; replies stream back via signals.
"""
import threading

from PyQt5.QtCore import QEvent, QObject, pyqtSignal, QSettings, Qt
from PyQt5.QtGui import QTextCursor
from PyQt5.QtWidgets import (QMessageBox, QCheckBox,
                             QComboBox,
                             QDialog,
                             QDialogButtonBox,
                             QFormLayout,
                             QHBoxLayout,
                             QLabel,
                             QLineEdit,
                             QPlainTextEdit,
                             QPushButton,
                             QSpinBox,
                             QVBoxLayout,
                             QWidget)

from . import ai
from .hint import need
from .i18n import T, set_textT
from . import confirm


def _model_count(n):
    """'2 models' with the Arabic count that matches the number."""
    if n == 1:
        return "1 model | موديل واحد"
    if n == 2:
        return "2 models | موديلان"
    if 3 <= n <= 10:
        return "%d models | عدد الموديلات: %d" % (n, n)
    return "%d models | عدد الموديلات: %d" % (n, n)


from .textdir import follow_content  # noqa: E402

class _Bridge(QObject):
    delta = pyqtSignal(str)
    done = pyqtSignal(str)
    error = pyqtSignal(str)


class _TestBridge(QObject):
    result = pyqtSignal(str, bool)


class AISettingsDialog(QDialog):
    """Provider, base URL, model and - when the user presses Save - the key persist."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._i18n_title = "AI Settings | إعدادات الذكاء"
        self.setWindowTitle(T(self._i18n_title))
        self._bridge = _TestBridge()
        self._bridge.result.connect(self._on_test)
        st = QSettings("Zeyad", "Z Code")
        lay = QVBoxLayout(self)
        form = QFormLayout()
        self.provider = QComboBox()
        for p in ai.PROVIDERS:
            self.provider.addItem(p, p)
        self.provider.setCurrentText(ai.get_provider(st))
        self.provider.currentIndexChanged.connect(self._fill_free_models)
        _l = QLabel(); set_textT(_l, "Provider | المزوّد"); form.addRow(_l, self.provider)
        self.base = QLineEdit(ai.get_base_url(st))
        _l = QLabel(); set_textT(_l, "Base URL | الرابط"); form.addRow(_l, self.base)
        mrow = QHBoxLayout()
        self.model = QComboBox()
        self.model.setEditable(True)
        # the picker lists the provider's free ids, with whatever is selected
        # kept even if it is not one of them
        _ids = ai.free_models() if ai.get_provider(st) == "openrouter" else []
        _cur = ai.get_model(st)
        if _cur and _cur not in _ids:
            _ids.append(_cur)
        self.model.addItems(_ids)
        self.model.setCurrentText(_cur)
        mrow.addWidget(self.model, 1)
        self.fetch_btn = QPushButton()
        set_textT(self.fetch_btn, "Fetch models | جلب الموديلات")
        self.fetch_btn.clicked.connect(self.fetch_models)
        mrow.addWidget(self.fetch_btn)
        _l = QLabel(); set_textT(_l, "Model | الموديل"); form.addRow(_l, mrow)
        self.budget = QSpinBox()
        self.budget.setRange(500, 200000)
        self.budget.setSingleStep(500)
        self.budget.setValue(ai.get_max_tokens(st))
        self.budget.setToolTip(T(
            "How much conversation to send. Older turns are left out when the "
            "chat grows past this. | مقدار المحادثة الذي يُرسل؛ تُستبعد أقدم الرسائل "
            "عندما تتجاوز المحادثة هذا الحد."))
        _l = QLabel(); set_textT(_l, "Conversation budget (tokens) | حد المحادثة (رمز)")
        form.addRow(_l, self.budget)
        self.attach = QCheckBox()
        set_textT(self.attach, "Attach the file I am editing | أرفق الملف الذي أحرره")
        self.attach.setChecked(ai.attach_enabled(st))
        self.attach.setToolTip(T(
            "Off by default. When it is on, every question also sends the file you "
            "are editing to your provider, and the chat says which file and how "
            "much of it. | مغلق افتراضيًا. عند تشغيله يُرسل مع كل سؤال الملف الذي "
            "تعدّله إلى المزوّد، ويذكر الشات اسم الملف وحجمه."))
        _l = QLabel(); set_textT(_l, "File context | سياق الملف"); form.addRow(_l, self.attach)
        self.key = QLineEdit()
        self.key.setEchoMode(QLineEdit.Password)
        self.key.setPlaceholderText(T(
            "Saved on this machine when you press Save | تُحفظ على الجهاز لما تضغط «حفظ»"))
        self.key_source = ""
        if ai.has_api_key():
            self.key.setText(ai.api_key())
        _l = QLabel(); set_textT(_l, "API key | مفتاح API")
        form.addRow(_l, self.key)
        lay.addLayout(form)
        trow = QHBoxLayout()
        self.test_btn = QPushButton()
        set_textT(self.test_btn, "Test connection | اختبار الاتصال")
        self.test_btn.clicked.connect(self.test_connection)
        trow.addWidget(self.test_btn)
        self.test_lbl = QLabel("")
        self.test_lbl.setObjectName("hint")
        self.test_lbl.setWordWrap(True)
        trow.addWidget(self.test_lbl, 1)
        lay.addLayout(trow)
        self.models_lbl = QLabel("")
        self.models_lbl.setObjectName("hint")
        lay.addWidget(self.models_lbl)
        note = QLabel(T(
            "Your own provider and your own key. Press Save and the key is kept "
            "encrypted, with its key held by this machine's keyring, so the next launch "
            "finds it; clear the field and press Save to remove it. On a machine with no "
            "keyring it is stored in the settings file as it is, and this line says so. "
            "It is never written into the code or a log. | المزوّد والمفتاح من اختيارك. "
            "اضغط «حفظ» فيتخزّن المفتاح مشفّرًا، ومفتاح التشفير في keyring الجهاز، "
            "وتجده في التشغيل التالي؛ ولو مسحت الخانة وضغطت «حفظ» يُمسح. على جهاز "
            "لا يوجد فيه keyring يُخزَّن في ملف الإعدادات كما هو، وهذا السطر يقول ذلك. "
            "ولا يُكتب في الكود ولا في أي سجل."))
        note.setWordWrap(True)
        note.setObjectName("hint")
        lay.addWidget(note)
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        # Qt ships these two in English only (no Qt translation is loaded), so the box is
        # given real pairs like every other button in the dialog
        # the wrappers must stay alive or the pair stored on them is lost with them
        self._bb_btns = [b for b in (bb.button(QDialogButtonBox.Save),
                                     bb.button(QDialogButtonBox.Cancel)) if b is not None]
        for _btn, _pair in zip(self._bb_btns, ("Save | حفظ", "Cancel | إلغاء")):
            set_textT(_btn, _pair)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    # -- actions -------------------------------------------------------
    def _values(self):
        return (self.provider.currentData(), self.base.text(),
                self.model.currentText(), self.key.text())

    def test_connection(self):
        provider, base, model, key = self._values()
        set_textT(self.test_lbl, "Testing… | جارٍ الاختبار…")
        self.test_btn.setEnabled(False)

        def work():
            try:
                reply = ai.test_connection(provider, base, model, key)
                self._bridge.result.emit(reply, True)
            except Exception as e:
                self._bridge.result.emit(str(e), False)
        threading.Thread(target=work, daemon=True).start()

    def _on_test(self, text, ok):
        self.test_btn.setEnabled(True)
        if ok:
            set_textT(self.test_lbl,
                      "Reached the provider. It replied: %s | "
                      "تم الوصول إلى المزوّد. ردّ بـ: %s" % (text, text))
        else:
            set_textT(self.test_lbl, text)

    def _fill_free_models(self, *_):
        """OpenRouter's free ids are known, so the picker offers them at once
        instead of an empty box until the user presses Fetch models."""
        if self.provider.currentData() != "openrouter":
            return
        cur = self.model.currentText().strip()
        self.model.clear()
        self.model.addItems(ai.free_models())
        self.model.setCurrentText(cur or ai.DEFAULTS["openrouter"][1])

    def fetch_models(self):
        provider, base, _model, key = self._values()
        try:
            ids = ai.list_models(provider, base, key)
        except Exception as e:
            set_textT(self.models_lbl, str(e))
            return
        if not ids:
            set_textT(self.models_lbl, T("The provider returned no models. | "
                                         "لم يُرجع المزوّد أي موديل."))
            return
        current = self.model.currentText()
        self.model.clear()
        self.model.addItems(ids)
        if current in ids:
            self.model.setCurrentText(current)
        set_textT(self.models_lbl, _model_count(len(ids)))

    def accept(self):
        st = QSettings("Zeyad", "Z Code")
        ai.set_provider(st, self.provider.currentData())
        ai.set_base_url(st, self.base.text())
        ai.set_model(st, self.model.currentText())
        st.setValue("ai/max_tokens", int(self.budget.value()))
        ai.set_attach(st, self.attach.isChecked())
        typed = self.key.text().strip()
        if typed:
            ai.save_api_key(st, typed)
        elif ai.saved_api_key(st):
            # the field was emptied on purpose: remove the stored key, naming
            # exactly what goes before anything is deleted
            if confirm.ask(
                    self, T("Remove the saved key | مسح المفتاح المحفوظ"),
                    T("The key saved on this machine will be deleted. Every other "
                      "setting stays as it is. | المفتاح المحفوظ على هذا الجهاز "
                      "سيُحذف. بقية الإعدادات ستبقى كما هي.")):
                ai.forget_api_key(st)
        st.sync()
        super().accept()


class AIPanel(QWidget):
    """Chat tab: conversation on top, input and actions below."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._bridge = _Bridge()
        self._bridge.delta.connect(self._on_delta)
        self._bridge.done.connect(self._on_done)
        self._bridge.error.connect(self._on_error)
        self._busy = False
        self.cancel = None
        self.messages = [{"role": "system", "content": ai.SYSTEM_PROMPT}]
        self.last_reply = ""
        self.insert_cb = None
        self.attach_cb = None
        self._need_prefix = True

        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.settings_btn = QPushButton("Settings | الإعدادات")
        self.settings_btn.clicked.connect(self.open_settings)
        top.addWidget(self.settings_btn)
        self.status = QLabel("")
        self.status.setWordWrap(True)   # row 389: the not-ready line set the page floor at 758 px
        self.status.setObjectName("hint")
        top.addWidget(self.status, 1)
        lay.addLayout(top)

        # No key yet? Teach instead of showing an empty box: what is supported,
        # where the key goes, a field to paste it and a test that reports the truth.
        self.notready = QWidget()
        nr = QVBoxLayout(self.notready)
        nr.setContentsMargins(0, 0, 0, 0)
        provs = ", ".join(ai.PROVIDERS)
        self.nr_info = QLabel(
            "No key yet. Providers: %s - any OpenAI-compatible base URL also works as custom. The key is read from this machine's local settings (ai/api_key) or ZC_AI_KEY; one typed here is used for this session; open Settings and press Save to keep it. | لا يوجد مفتاح بعد. المزوّدون: %s - وأي عنوان URL أساسي متوافق مع OpenAI يصلح كمزوّد مخصّص. المفتاح يُقرأ من إعدادات الجهاز المحلية (ai/api_key) أو من ZC_AI_KEY، وأي مفتاح تكتبه هنا يُستخدم لهذه الجلسة فقط؛ لحفظه افتح الإعدادات واضغط «حفظ»."
            % (provs, provs))
        self.nr_info.setWordWrap(True)
        self.nr_info.setObjectName("hint")
        nr.addWidget(self.nr_info)
        krow = QHBoxLayout()
        self.nr_key = QLineEdit()
        self.nr_key.setEchoMode(QLineEdit.Password)
        self.nr_key.setPlaceholderText("paste the API key | الصق المفتاح")
        krow.addWidget(self.nr_key, 1)
        self.nr_test = QPushButton("Test | اختبار")
        self.nr_test.clicked.connect(self._test_inline)
        krow.addWidget(self.nr_test)
        nr.addLayout(krow)
        self.nr_msg = QLabel("")
        self.nr_msg.setWordWrap(True)
        self.nr_msg.setObjectName("hint")
        nr.addWidget(self.nr_msg)
        self.nr_what = QLabel(
            "Once a key is set: ask about the open file, send the selection as context, keep the "
            "conversation across turns, copy a reply or insert it into the editor - and the chat "
            "says which file it sent. | "
            "أول ما المفتاح يتظبط: تسأل عن الملف المفتوح، تبعت التحديد كسياق، المحادثة تفضل "
            "مكمّلة بين الأدوار، تنسخ الرد أو تدرجه في المحرر - والمحادثة بتقول بعتت أنهي ملف.")
        self.nr_what.setWordWrap(True)
        self.nr_what.setObjectName("hint")
        nr.addWidget(self.nr_what)
        lay.addWidget(self.notready)

        self.history = QPlainTextEdit()
        self.history.setReadOnly(True)
        # row 73: a reply in Arabic is a page of prose, not code - it takes the
        # direction of each line instead of the left-to-right every text widget
        # is forced into (i18n._keeps_ltr)
        follow_content(self.history)
        lay.addWidget(self.history, 3)

        lay.addWidget(QLabel("Ask | اسأل"))
        self.input = QPlainTextEdit()
        self.input.setMaximumHeight(70)
        follow_content(self.input)
        self.input.setPlaceholderText("Ctrl+Enter sends | Ctrl+Enter للإرسال")
        self.input.installEventFilter(self)
        lay.addWidget(self.input)
        row = QHBoxLayout()
        self.send_btn = QPushButton("Send | إرسال")
        self.send_btn.clicked.connect(self.send)
        row.addWidget(self.send_btn)
        self.stop_btn = QPushButton("Stop | إيقاف")
        self.stop_btn.clicked.connect(self.stop)
        self.stop_btn.setEnabled(False)
        row.addWidget(self.stop_btn)
        self.clear_btn = QPushButton("Clear | مسح")
        self.clear_btn.clicked.connect(self.clear_chat)
        row.addWidget(self.clear_btn)
        self.copy_btn = QPushButton("Copy reply | نسخ الرد")
        self.copy_btn.clicked.connect(self.copy_reply)
        row.addWidget(self.copy_btn)
        self.insert_btn = QPushButton("Insert into editor | إدراج في المحرر")
        self.insert_btn.clicked.connect(self.insert_reply)
        row.addWidget(self.insert_btn)
        row.addStretch(1)
        lay.addLayout(row)
        self._restore_chat()
        self._refresh_status()

    def eventFilter(self, obj, ev):
        """Ctrl+Enter in the question box sends it; a plain Enter is a new line."""
        if obj is self.input and ev.type() == QEvent.KeyPress:
            if ev.key() in (Qt.Key_Return, Qt.Key_Enter) and (ev.modifiers() & Qt.ControlModifier):
                self.send()
                return True
        return super().eventFilter(obj, ev)

    # -- state ---------------------------------------------------------
    def _save_chat(self):
        ai.save_chat(self.messages, self.history.toPlainText())

    def _restore_chat(self):
        """Bring back the last conversation, so closing the app is not a loss."""
        data = ai.load_chat()
        if not data or len(data.get("messages") or []) < 2:
            return
        self.messages = data["messages"]
        self.history.setPlainText(data.get("transcript") or "")
        self.history.appendPlainText(
            T("(restored the conversation saved %s) | (استُرجعت المحادثة المحفوظة في %s)"
              % (data.get("saved", "?"), data.get("saved", "?"))))

    def _refresh_status(self):
        st = QSettings("Zeyad", "Z Code")
        if not ai.has_api_key():
            self.key_source = ai.load_key_from_settings(st)
            if ai.has_api_key() and hasattr(self, "key") and not self.key.text():
                self.key.setText(ai.api_key())
        prov = ai.get_provider(st)
        model = ai.get_model(st)
        ready = ai.has_api_key() and model and ai.get_base_url(st)
        if ready:
            tok = ai.estimate_tokens(self.messages)
            src = getattr(self, "key_source", "")
            if src in ("env", "settings"):
                set_textT(self.status,
                          "Ready: %s / %s · about %d tokens in this chat · key from local settings | جاهز: %s / %s · نحو %d رمز في المحادثة · المفتاح من الإعدادات المحلية"
                          % (prov, model, tok, prov, model, tok))
            else:
                set_textT(self.status,
                          "Ready: %s / %s · about %d tokens in this chat | جاهز: %s / %s · نحو %d رمز في المحادثة"
                          % (prov, model, tok, prov, model, tok))
        else:
            set_textT(self.status,
                      "Needs a key: put it in the ZC_AI_KEY environment variable or the ai/api_key entry in local settings, then press Test connection | يحتاج مفتاحًا: ضعه في متغير البيئة ZC_AI_KEY أو في ai/api_key بالإعدادات المحلية، ثم اضغط اختبار الاتصال")
        try:
            self.notready.setVisible(not ready)
        except Exception:
            pass

    def _test_inline(self):
        """Test the pasted key against the saved provider, off the UI thread."""
        key = self.nr_key.text().strip()
        if not key:
            set_textT(self.nr_msg, "paste a key first | الصق مفتاح أولًا")
            return
        st = QSettings("Zeyad", "Z Code")
        prov, base, model = ai.get_provider(st), ai.get_base_url(st), ai.get_model(st)
        bridge = getattr(self, "_nrb", None)
        if bridge is None:
            bridge = _TestBridge()
            bridge.result.connect(self._on_inline_test)
            self._nrb = bridge
        self._nr_pending = key
        self.nr_test.setEnabled(False)
        set_textT(self.nr_msg, "Testing… | جارٍ الاختبار…")

        def work():
            try:
                reply = ai.test_connection(prov, base, model, key)
                bridge.result.emit(reply, True)
            except Exception as e:
                bridge.result.emit(str(e), False)
        threading.Thread(target=work, daemon=True).start()

    def _on_inline_test(self, text, ok):
        self.nr_test.setEnabled(True)
        if ok:
            ai.set_api_key(getattr(self, "_nr_pending", ""))
            set_textT(self.nr_msg,
                      "Reached the provider. It replied: %s | تم الوصول إلى المزوّد. ردّ بـ: %s"
                      % (text, text))
            self._refresh_status()
        else:
            set_textT(self.nr_msg, text)

    def open_settings(self):
        if AISettingsDialog(self).exec_() == QDialog.Accepted:
            self._refresh_status()

    # -- talking -------------------------------------------------------
    def ask(self, prompt, context=""):
        """Send a prompt; the conversation keeps its earlier turns."""
        if self._busy:
            return False
        content = prompt
        if context:
            content = "%s\n\n```\n%s\n```" % (prompt, context)
        st = QSettings("Zeyad", "Z Code")
        if ai.attach_enabled(st) and self.attach_cb is not None:
            path, text = self.attach_cb()
            text = text or ""
            if text.strip():
                cut = text[:20000]
                more = ("" if len(text) <= 20000
                        else T(" (first 20000 only) | (أول 20000 حرف فقط)"))
                self.history.appendPlainText(
                    T("(attached %s - %d line(s), %d character(s)%s) | "
                      "(أُرفق %s - %d سطرًا، %d حرفًا%s)"
                      % (path, cut.count("\n") + 1, len(cut), more,
                         path, cut.count("\n") + 1, len(cut), more)))
                content = "%s\n\n```%s\n%s\n```" % (content, path, cut)
        self.messages.append({"role": "user", "content": content})
        self._asked = prompt
        self.history.appendPlainText(T("You: | أنت:") + " " + prompt)
        self._start()
        return True

    def send(self):
        text = self.input.toPlainText().strip()
        if not need(self, text, "Type a question first. | اكتب سؤالك أولًا."):
            return
        self.input.clear()
        self.ask(text)

    def _start(self):
        self._busy = True
        self.send_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.cancel = ai.Cancel()
        self._stopped = False
        self.last_reply = ""
        self._need_prefix = True
        st = QSettings("Zeyad", "Z Code")
        budget = ai.get_max_tokens(st)
        msgs, dropped = ai.fit_messages(self.messages, budget)
        if dropped:
            kept = ai.estimate_tokens(msgs)
            if kept > budget:
                note = ("(kept the newest turn only: it is about %d tokens, over the %d budget - sending it anyway) | "
                        "(أُبقيت أحدث رسالة فقط: حجمها نحو %d رمز، أي فوق الحد %d - وتُرسل على أي حال)"
                        % (kept, budget, kept, budget))
            else:
                note = ("(%d older message(s) left out to fit the model; about %d of %d tokens sent) | "
                        "(استُبعدت %d رسالة قديمة لتناسب حجم النموذج؛ أُرسل نحو %d من %d رمز)"
                        % (dropped, kept, budget, dropped, kept, budget))
            self.history.appendPlainText(T(note))
            set_textT(self.status,
                      "Left out %d older message(s) to fit the model. | استُبعدت %d رسالة قديمة لتناسب النموذج."
                      % (dropped, dropped))
        cancel = self.cancel

        def work():
            try:
                reply = ai.chat_stream(msgs, st, self._bridge.delta.emit,
                                       cancel=cancel)
                self._bridge.done.emit(reply)
            except Exception as e:
                self._bridge.error.emit(str(e))
        threading.Thread(target=work, daemon=True).start()

    def stop(self):
        if self.cancel is not None:
            self._stopped = True
            self.cancel.stopped = True
            set_textT(self.status, "Stopping… | جارٍ الإيقاف…")

    def _write(self, text):
        cur = self.history.textCursor()
        cur.movePosition(QTextCursor.End)
        if self._need_prefix:
            if self.history.toPlainText().strip():
                cur.insertText("\n")
            cur.insertText(T("AI: | الذكاء:") + " ")
            self._need_prefix = False
        cur.insertText(text)
        self.history.setTextCursor(cur)
        self.history.ensureCursorVisible()

    def _on_delta(self, chunk):
        self.last_reply += chunk
        self._write(chunk)

    def _on_done(self, reply):
        if reply and not self.last_reply:
            self.last_reply = reply
            self._write(reply)
        if self._stopped:
            self._write(T(" … (stopped) | … (أُوقف)"))
        self._write("\n")
        self._need_prefix = True
        self.messages.append({"role": "assistant", "content": self.last_reply})
        self._busy = False
        self.send_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self._save_chat()
        if self._stopped:
            set_textT(self.status, "Stopped. | أُوقف.")
        else:
            self._refresh_status()

    def _on_error(self, msg):
        self._busy = False
        self.send_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        if self.messages and self.messages[-1]["role"] == "user":
            self.messages.pop()          # so a retry does not send the question twice
        # what already arrived stays in the conversation, so the next turn's
        # context matches what is on screen
        if self.last_reply.strip():
            self.messages.append({"role": "assistant", "content": self.last_reply})
            self._write(T(" … (cut off by the error) | … (انقطع بسبب الخطأ)"))
        self.history.appendPlainText(T("Error: | خطأ:") + " " + T(msg))
        self._need_prefix = True
        if getattr(self, "_asked", ""):
            # the question goes back in the box, so one click sends it again
            self.input.setPlainText(self._asked)
            self.input.selectAll()
        self._refresh_status()

    # -- results -------------------------------------------------------
    def clear_chat(self):
        from .danger import ask
        if not ask(self, "clear conversation | مسح المحادثة",
                   "The conversation on screen is cleared and the saved chat is overwritten with it. "
                   "There is no undo. | "
                   "تُمسح المحادثة على الشاشة وتُكتب فوق المحفوظة، ولا رجوع بعدها."):
            return
        self.history.clear()
        self.messages = [{"role": "system", "content": ai.SYSTEM_PROMPT}]
        self.last_reply = ""
        self._need_prefix = True
        self._save_chat()
        set_textT(self.status, "Conversation cleared. | مُسحت المحادثة.")

    def copy_reply(self):
        if not self.last_reply:
            set_textT(self.status, "No reply yet. | لا يوجد رد بعد.")
            return
        from PyQt5.QtWidgets import QApplication
        QApplication.clipboard().setText(self.last_reply)
        set_textT(self.status, "Reply copied. | نُسخ الرد.")

    def insert_reply(self):
        if not self.last_reply:
            set_textT(self.status, "No reply to insert yet. | لا يوجد رد لإدراجه.")
            return
        if self.insert_cb is None or not self.insert_cb(self.last_reply):
            set_textT(self.status, "Open a file to insert into. | افتح ملفًا لإدراج الرد.")
            return
        set_textT(self.status, "Reply inserted at the cursor. | أُدرج الرد عند المؤشر.")
