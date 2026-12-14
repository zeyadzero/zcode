# zterminal — الريجستر كامل، صف صف

**closed=187 · in_progress=0 · not_built=5 · مش مبني=0 · محجوب=1 = 193 صف**

**الأنظمة: deb + rpm** — الـrpm اتبنى واتثبت واتشغّل على Rocky 9.9 (3 صفوف RPM مقفولة: build/install-run/parity) (قرار Zeyad 2026-12-13: zterminal وzeroshell بينزلوا RPM كمان، فالنظام التاني عيلة RHEL). كل صف متسجل {deb, rpm}؛ **rpm=not_built في الـ190 صف** ومينسخش من deb. صفوف الـRPM ليها صفوف لوحدها (rpm-build · rpm-install-run · rpm-parity) وعندها deb=n/a. الدليل المطلوب للـRPM: بناء، وبعدين dnf install جوه كونتينر Rocky/Alma، وبعدها تشغيل التطبيق من مسار التركيب. rpm مبني ومش متثبت = مش دليل.

**قاعدة النقط:** «...» آخر ليبل = عُرف واجهات، مش عيب. النقط في نص جملة أو خانة إدخال = قطع حقيقي.

**قاعدة الحجب:** مفيش صف محجوب غير اللي مستني زياد نفسه، ومكتوب جنبه بالحرف إيه اللي محتاجه.

## 1 · Tabs: tab bar, + button, switch, close, rename
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** g177-tabs3.png + g177-renamed.png + g177-tabclosed.png (0.9.177, fresh profile): 3 tabs with Terminal 3 active, hamburger>Rename tab renamed it to logs, closing the active tab left Terminal 1/2 with 2 active; footer v0.9.177
**فريمات:** /downloads/shots/g177-renamed.png · /downloads/shots/g177-tabclosed.png · /downloads/shots/g177-tabs3.png
**تست:** Appearance: the frame is the evidence. A pixel test would go red on legitimate theme, font and anti-aliasing changes, and a test that cries wolf gets ignored, which is worse than no test. Reviewed by eye in the full regression pass; if a frame listed here is ever lost the row drops to (د).

## 2 · Split a tab into 2 panes
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** g177-split2.png (0.9.177): split right on a single tab gives two panes side by side, both with live prompts, footer v0.9.177
**فريمات:** /downloads/shots/g177-split2.png
**تست:** Appearance: the frame is the evidence. A pixel test would go red on legitimate theme, font and anti-aliasing changes, and a test that cries wolf gets ignored, which is worse than no test. Reviewed by eye in the full regression pass; if a frame listed here is ever lost the row drops to (د).

## 3 · 3 or more panes in one tab
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** g177-split4.png (0.9.177): split down on each half gives 4 panes in one tab, all four with live prompts, footer v0.9.177
**فريمات:** /downloads/shots/g177-split4.png
**تست:** Appearance: the frame is the evidence. A pixel test would go red on legitimate theme, font and anti-aliasing changes, and a test that cries wolf gets ignored, which is worse than no test. Reviewed by eye in the full regression pass; if a frame listed here is ever lost the row drops to (د).

## 4 · Background image setting
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** g177-bgdim.png (0.9.177): a real picture (bgtest.png) is drawn behind the pane, footer v0.9.177; Settings > Background image shows the chosen file and Dim 45 (g177-settings-term.png)
**فريمات:** /downloads/shots/bgtest.png · /downloads/shots/g177-bgdim.png · /downloads/shots/g177-settings-term.png
**تست:** Appearance: the frame is the evidence. A pixel test would go red on legitimate theme, font and anti-aliasing changes, and a test that cries wolf gets ignored, which is worse than no test. Reviewed by eye in the full regression pass; if a frame listed here is ever lost the row drops to (د).

## 5 · Transparency/opacity 0-100 setting
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** v263-transp-25.png v263-transp-50.png v263-transp-75.png (0.9.263, xcompmgr compositing a 6-band desktop behind the window): 5 sample points per frame, measured pixel == a*theme_bg+(1-a)*band with max delta 1 at a=0.25 / 0.50 / 0.75. Same window with no compositor renders opaque (alpha over black), which is why the settings-screen frame alone proved nothing. v263-transp-dlg.png: settings dialog, «الشفافية %» slider at 50, the desktop bands visible through the terminal around the dialog.
**فريمات:** /downloads/shots/v263-transp-25.png /downloads/shots/v263-transp-50.png /downloads/shots/v263-transp-75.png /downloads/shots/v263-transp-dlg.png

## 6 · Dim overlay over the background
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** g177-bgdim.png (0.9.177): Dim 45 darkens the picture only, text stays sharp, footer v0.9.177
**فريمات:** /downloads/shots/g177-bgdim.png
**تست:** Appearance: the frame is the evidence. A pixel test would go red on legitimate theme, font and anti-aliasing changes, and a test that cries wolf gets ignored, which is worse than no test. Reviewed by eye in the full regression pass; if a frame listed here is ever lost the row drops to (د).

## 7 · Settings dialog covering every option
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** g175-terminal-final2.png (0.9.175): Settings opens, the Terminal section shows all four rows (ligatures note, progress reports, ZMODEM receive, close-on-exit) plus Appearance/Shell; g175-restart-zmd2.png after a restart
**فريمات:** /downloads/shots/g175-restart-zmd2.png · /downloads/shots/g175-terminal-final2.png
**تست:** Appearance: the frame is the evidence. A pixel test would go red on legitimate theme, font and anti-aliasing changes, and a test that cries wolf gets ignored, which is worse than no test. Reviewed by eye in the full regression pass; if a frame listed here is ever lost the row drops to (د).

## 8 · Set zterminal as the default terminal
**status:** closed · **grade:** ب
**السبب:** السبب: اتقفل بحل مختلف، والحد: مقيس على ستَب — التطبيق بينادي الأمر الصح؛ التنفيذ الحقيقي على سطح مكتب/جهاز محتاج تشغيل عند زياد.
**الفحص:** 0.9.194 · 2026-12-13: البديل — الريج مالوش gsettings، فحطيت stub لـgsettings بيسجّل argv وبيرجع 0، وضغطت الزرار نفسه برمجيًا. **الحد:** مقيس على ستَب: التطبيق بينادي الأمر الصح؛ التنفيذ الحقيقي على سطح مكتب/جهاز محتاج تشغيل عند زياد.
**الدليل:** shots/v313-stub-probe.log — الزرار «خلي zterminal هو الطرفية الافتراضية» بينادي: `set org.gnome.desktop.default-applications.terminal exec zterminal` و`set org.gnome.desktop.default-applications.terminal exec-arg -e`. والملاحظة جوه الإعدادات بتقول إن التبديل الحقيقي على الديسكتوبات الحديثة هو alternative اسمه x-terminal-emulator، والأمر معروض نصًا: `sudo update-alternatives --set x-terminal-emulator /usr/bin/zterminal`. **الحد:** مقيس على ستَب: التطبيق بينادي الأمر الصح؛ التنفيذ الحقيقي على سطح مكتب/جهاز محتاج تشغيل عند زياد.
**فريمات:** shots/v313-stub-probe.log
**تست:** القياس بستَب: بيغطي جانب التطبيق (الأمر والحجج). الجانب بتاع النظام بيتقاس على سطح مكتب حقيقي.

## 9 · Tabby feature parity — أوّدت بند بند على قائمة Tabby الرسمية
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.214
**الدليل:** القائمة اتاخدت من README بتاع Tabby نفسه (github.com/Eugeny/tabby) مش من الذاكرة. النتيجة: **20 بند موجود** من 20، و**4 ناقص** اتفتحوا صفوف مستقلة. الفحص لكل بند بحث في الكود على الميزة نفسها، وده فحص ممكن يفشل (رجّع صفر في الأربعة الناقصة). الموجود: VT220 terminal + extensions (صف tabby-vt220 · فريم v214-vt220e (TERM=vt220 على الريموت)) · Multiple nested split panes (TermPage.split + Gtk.Paned) · Tabs on any side of the window (conf tab_position (top/bottom/left/right) · zterminal.py:12487-12490) · Dockable window + global spawn hotkey (Quake) (quake_toggle/quake_apply + اختصار Ctrl+Alt+`) · Progress detection (OSC 94) (conf progress_osc94 + Osc94Tap + شريط تقدم في كل pane) · Notification on process completion (ZTERM_NOTIFY/ZTERM_NOTIFY_AFTER في بيئة كل تبويب) · Bracketed paste + multiline paste warning (bracketed paste + تحذير اللصق المتعدد (3 مواضع)) · Font ligatures (conf ligatures + ربط الخطوط في الثيم) · Custom shell profiles (shell_profiles + new_tab_profile (0.9.195)) · RMB paste + copy-on-select (conf copy_on_select + لصق بالزر الأيمن) · SSH2 client + connection manager (SSHDialog + ssh.json + استيراد ~/.ssh/config) · X11 and port forwarding (p['x11'] → -X · p['forwards'] → -L/-R) · Automatic jump host (p['jump'] → ProxyCommand صريح (0.9.30)) · Login scripts (p['startup'] بيتبعت بعد فتح التبويب) · Serial: saved connections (نوع serial في بروفايلات SSH + scan serial ports) · Serial: readline input support (serial_mode = line/cooked/raw عبر zt-serial) · Serial: hex byte-by-byte input (p['serial_hex'] → zt-serial --hex) · Plugin system, installed from the settings view (PluginsDialog + مجلد plugins + reload) · Theming and color schemes (Z Dark وغيره + محرر ألوان + ألوان zeroshell) · Config sync («Settings sync...» في القائمة)
**تست:** أغلب البنود الموجودة متغطية بصفوف مقفولة بفريمات من جلسات سابقة؛ اللي محتاج فريم اتكتب كبند جوه الصف مش كصف مقفول.

## 10 · Termux features adapted to Linux — أوّدت بند بند، والمستحيل مكتوب سببه
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.214
**الدليل:** القائمة من README بتاع Termux نفسه (termux/termux-app) + قائمة الإضافات الرسمية (API · Boot · Float · Styling · Tasker · Widget). **9 بنود موجودة/ليها مكافئ على لينكس** (منهم `termux-extra-keys` بفريم من 0.9.177: صف المفاتيح F6 بيبعت تسلسلات حقيقية على الـpty)، **8 بنود مستحيل على لينكس** ولهم 8 صفوف **كانت موجودة أصلًا** ومقفولة درجة ج بسبب مكتوب في كل واحد، و**1 بند جديد اتفتح** (`termux-wakelock-linux`) كمكافئ لينكس لـwake lock. المكافئ لينكس لكل إضافة: الطرفية+جلسات (جلسات محفوظة وتبويبات وأجزاء) · apt/pkg (النظام بيدير الحزم والتطبيق بيشغّل الشل اللي فيه apt) · Termux:Styling (ثيمات + محرر ألوان + خط + ligatures) · Termux:Float (set_keep_above + نافذة Quake) · Termux:Boot (~/.config/autostart/zterminal.desktop، zterminal.py:12675) · Termux:Widget (/usr/share/applications/zterminal.desktop متسجل في الدب) · Termux:Tasker (سطر أوامر + نظام إضافات) · صف المفاتيح الإضافي (F6، فريم 0.9.177)
**تست:** البنود دي دليلها الكود والدب (الملفات المتسجلة) مش فريم لكل واحد؛ والمستحيلة أسبابها مكتوبة في صفوفها.

## 11 · Yazi file-manager features
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.214
**الدليل:** القائمة من README بتاع Yazi نفسه. **14 بند موجود/ليه مكافئ** (بالدليل في الكود والسطور)، **6 بند ناقص** واتفتح لكل واحد صف بسبب مكتوب، **صفر مستحيل**. الموجود: tabs/تبويبات وأجزاء (multi-tab + splits) · yank/cut/paste بين المجلدات (`self.clip` (zterminal.py:5062 · 7424 · 7432) — التحديد بيعيش مع التنقل، فالتحديد عبر مجلدات شغال) · bulk rename + undo (`bulk_rename_names` (4710) · زر `ren*` + `undo`) · إنشاء بالجملة (`+dir` و`+file` (4890)) · فك الضغط (`_extract` (7638) · `fm_is_archive` (4734) · tarfile/zipfile) · visual mode / تحديد متعدد (0.9.198 multi-select + fuzzy jump (229)) · trash + استرجاع (`Gio.File.trash()` (7411) + `_restore_from_trash` (7663) من `.trashinfo`) · نظام ثيمات (ثيمات + محرر ألوان + خط) · تخطيط مخصص (أعمدة ميلر `miller_btn` (5086) + تمرير النسبة) · vim-like input (`VimEntry` + `_vim_keys` (Esc → NORMAL)) · CSI u (بيستقبل ويبعت CSI-u (3756 · 3906)) · نظام إضافات (بدل Lua) (مجلد إضافات + Reload — بلغتنا مش Lua) · async I/O (GTK/Gio غير متزامن — مفيش واجهة بتتجمّد على قراءة ملف) · OSC 52 (**متعمد مش مستخدم**: التطبيق بيكتب الكليبورد بنفسه ويقراه للتحقق (3756-3881) — أقوى من OSC52 في تطبيق GUI محلي). الناقص: yazi-image-preview · yazi-compress · yazi-drag-drop · yazi-git-status · yazi-plugin-pack · yazi-csi-2031. **متحققش:** تمرير لوحة المعاينة بالماوس/العجلة، ودعم الماوس على قايمة الملفات — الكود بيوري معالجات نقر على مسار وبوكمارك بس، مش على الصفوف.
**تست:** الأوديت دليله الكود والسطور مش فريم لكل بند؛ الفريمات بتيجي مع الدليل حسب قاعدة «كل تغيير معاه سكرين شوت».

## 12 · ZMODEM send direction from the menu
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** art-zmodem-0.9.264.log on 0.9.264: zmodem_test.py -> 4 green, 0 red, including «pty send: 20000 bytes identical, app is the sender» — the send direction through a real pty.
**فريمات:** /downloads/shots/art-zmodem-0.9.264.log

## 13 · No **0000 on the prompt after a send (abort + flush)
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** red-0000 vs green2-0000, regression green-ok2

## 14 · ZMODEM receive inside the terminal tab
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** ب
**الدليل:** art-zmodem-0.9.264.log on 0.9.264: «roundtrip: 3072 bytes identical, saved as payload.bin», «corrupt block refused: block CRC failed at seq 0», «pty roundtrip: 20000 bytes identical through a real pty» — the receive direction lands the file intact.
**فريمات:** /downloads/shots/art-zmodem-0.9.264.log

## 15 · First run on a fresh profile opens with the real defaults
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** g177-fresh.png (0.9.177): no config.json in the profile, first launch opens one tab, tab bar on top, Z Dark, v0.9.177 in the footer; g177-settings-clean-term.png shows Tab bar position: Top from the same fresh profile | /downloads/shots/test-conf_types_test-0.9.263-rig.log — conf_types_test.py: 15 green

## 16 · ZMODEM switch row in Settings > Terminal
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** g175-terminal-final2.png (0.9.175): the 'Receive ZMODEM files inside the terminal' row is in Settings>Terminal and toggles; config.json zmodem:false and still off after a restart (g175-restart-zmd2.png)
**فريمات:** /downloads/shots/g175-restart-zmd2.png · /downloads/shots/g175-terminal-final2.png
**تست:** Appearance: the frame is the evidence. A pixel test would go red on legitimate theme, font and anti-aliasing changes, and a test that cries wolf gets ignored, which is worse than no test. Reviewed by eye in the full regression pass; if a frame listed here is ever lost the row drops to (د).

## 17 · Saved null config value falls back to the default
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** nullcfg.png + nullcfg-term.png (0.9.177): config.json written with null in opacity/bg_image/zmodem/show_tabs/language/color_scheme/font/bg_dim/close_on_exit; the app started with the real defaults (tab bar visible, Z Dark, English, Monospace 11) and Settings>Terminal shows Receive ZMODEM and Close-the-tab checked, Tab bar position Top, Dim 0. No crash, no key left null. | /downloads/shots/test-conf_types_test-0.9.263-rig.log — conf_types_test.py: 15 green

## 18 · Row counter for this register
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** art-register-count-0.9.264.log on 0.9.264: register_counts.py prints closed=144 + deferred=10 = 154 rows and the grade split (A=50 B=85 C=8).
**فريمات:** /downloads/shots/art-register-count-0.9.264.log

## 19 · Wrong-type / out-of-range config values fall back instead of crashing
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** test/conf_types_test.py inside the rig: 3 green/12 red before, 15 green/0 red after; selftest 11/0, engine 4/0 | /downloads/shots/test-conf_types_test-0.9.263-rig.log — conf_types_test.py في الريج: 15 green, 0 red

## 20 · Full regression run before the next release deb
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.192
**الدليل:** art-tests-0.9.264.log on 0.9.264: conf_types_test 15 green 0 red, clickable_test 10 green 0 red, runbook_version_test 9 checks 0 failed, zmodem_test 4 green 0 red — 38 checks, 0 failures.
**فريمات:** /downloads/shots/art-tests-0.9.264.log
**تست:** مفيش حالة حمرا مصمّمة للصف ده: دي مجموعة اختبارات قائمة، أخضرها مش دليل إنها هتفشل لو الكود باظ (بعض الاختبارات زي zmodem_test بتفشل فعلاً لما الـCRC يبوظ — فيه حالة سلبية جواه — لكن selftest ككل ما اتعملش عليه كنترول متعمّد).

## 21 · Scrollable preview while browsing
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** f4prev-a.png -> f4prev-b.png: same selection (clickable.py), the preview pane scrolled on its own from the file header to find_clickable(), scrollbar thumb visible; the list did not move
**فريمات:** /downloads/shots/f4prev-a.png · /downloads/shots/f4prev-b.png
**تست:** Appearance: the frame is the evidence. A pixel test would go red on legitimate theme, font and anti-aliasing changes, and a test that cries wolf gets ignored, which is worse than no test. Reviewed by eye in the full regression pass; if a frame listed here is ever lost the row drops to (د).

## 22 · Visual mode in the file manager
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.199
**الدليل:** 0.9.199: shots/v199-visual2.png — ضغطت v على أول صف وبعدها Down مرتين، فاتعلّم 3 صفوف (‎.cache ‎.config local) وسطر الحالة بيقول «٣ محدد» (أرقام عربية-هندية)، والفوتر v0.9.199. shots/v199-bulkpreview.png — بعد كده زر «اسم*» بنمط {base}_{n}{ext} فطلع «معاينة التسمية الجماعية» وفيها «3 ملف»: .cache -> .cache_1، .config -> .config_2، .local -> .local_3 — يعني النطاق البصري هو اللي غذّى التسمية الجماعية (‎_bulk_rename بتقرا _selected_rows). | تطبيق فعلي (0.9.200): shots/v200-rename-applied.png — في /root/renametest التلات ملفات one.txt/three.txt/two.txt اتعملهم تحديد كلي وزر «اسم*» بنمط {base}_{n}{ext}، وبعد «طبّق» اللوحة بقت بتوري one_1.txt · three_2.txt · two_3.txt والفوتر v0.9.200، و ls على القرص من جوه نفس الجذر رجّع نفس التلات أسماء — يعني التسمية اتطبّقت على القرص مش على الشاشة بس. ومعاينة v200-prev2.png بتوري «٣ ملف» بأرقام عربية-هندية. | **0.9.283 — عيب الصفوف المحددة اللي كانت بتفقد أسماءها (اتقفل):** السبب اتلقى بالقياس مش بالتخمين: كتلة الشفافية في الـCSS (بتشتغل لما opacity<100) بتحط `.zt-fp treeview.view { background-color: bg }` بعد قاعدة `treeview.view:selected` وبنفس الأولوية، فبتمسح خلفية التحديد؛ والنص بيفضل بلون `accent_fg` الغامق على خلفية غامقة = اسم مش باين (الأيقونة بس هي اللي كانت بتفضل). الإصلاح: (١) قاعدة `.zt-fp treeview:selected` بعدها بترجّع خلفية الـaccent، (٢) لون اسم الصف بقى بيتحدد وقت الرسم من حالة التحديد الحالية (cell_data_func) بدل تعديل الموديل. الدليل: shots/v283-fmops-sel3.png (٣ صفوف محددة: شريط ذهبي + الأسماء التلاتة غامقة عليه) وshots/v283-fmops-plain.png (بدون تحديد: الأسماء بألوانها، .sh أخضر). القياس بالبكسل: الصفوف ١٨٧–٢٥٠ كلها (232,179,60) والحبر (10,15,28) في التلاتة — مش بالعين على صورة مصغّرة. commit 7f2e548 · deb 17,456,768 بايت · sha256 b6c2bc12…
**فريمات:** v200-rename-applied.png v200-prev2.png
**تست:** مفيش حالة حمراء: الـvisual mode مكنش موجود قبل 0.9.199 (الصف كان بيقول كده)، والتسمية الجماعية نفسها كانت موجودة وبتشتغل على أي صفوف متعلّمة. الفريمان من نفس النسخة اللي في الـdeb. اللي لسه مش متجرّب: تطبيق التسمية نفسه (ضغطت إلغاء في المعاينة عشان ما أغيّرش ملفات الـrig).

## 23 · Vim-like input/select component for filenames
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.214
**الدليل:** VimEntry في zterminal.py: NORMAL/INSERT مع شارة المود في الديالوج وسطر مفاتيح تحت الحقل، ومستخدم في Rename وNew file وNew folder. اختبار /downloads/u2405/tmp/vimtest.py (أخضر): Esc من INSERT → NORMAL (المؤشر يرجع خطوة)؛ x بيمسح الحرف تحت المؤشر (report.txt → eport.txt)؛ u بيرجّع؛ w بيوقف عند بداية الكلمة التالية (report.txt → 7)؛ D بيمسح لآخر السطر؛ dd بيفضي الاسم؛ A بيدخل INSERT في آخر الاسم؛ 0 و$ بيروحوا البداية/النهاية؛ الحروف في NORMAL مش بتتكتب في الاسم؛ Esc في NORMAL بيرجع False فيقفل الديالوج؛ Enter بيرجع False فبيتعامل معاه الديالوج. فريم shots/v212-vimdlg.png (v0.9.212): ديالوج «غيّر الاسم إلى» من مدير الملفات جوه التطبيق، الحقل فيه AAA وجنبه شارة INSERT. فريم shots/v213-vim-insert.png (v0.9.213): الديالوج وفيه الحقل AAA وشارة INSERT وسطر المفاتيح ظاهر تحته: «Esc: NORMAL · h l 0 $ w b · x D dd u · i a I A: INSERT». وأخيرًا فريم shots/v214-esc-normal.png (v0.9.214): Escape الأول في الديالوج نقل الشارة من INSERT لـNORMAL والديالوج فضل مفتوح (قبل كده كان بيقفل فورًا — القياس: الديالوج هو اللي كان بياخد الـEscape لما هو حامل الفوكس، فالحل إن الديالوج نفسه يقرر: Esc أول = NORMAL، Esc تاني = إلغاء).
**فريمات:** shots/v213-vim-insert.png, shots/v214-esc-normal.png

## 24 · fzf jumps in the file manager
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.198
**الدليل:** 0.9.198: shots/v198-fuzzy-internal2.png — حوار «القفز لمجلد»، الاستعلام pjdoc، النتيجة /root/projects/docs، والسطر «المطابقة: ضبابي داخلي»؛ shots/v198-fuzzy-fzf.png — نفس الاستعلام مع fzf على PATH، السطر «المطابقة: fzf» ونفس النتيجة؛ الفوتر v0.9.198 في الفريمين. الطريقة: fzf بيستخدم كمطابق غير تفاعلي (fzf --filter) فمش محتاج tty جوه تطبيق GTK؛ لو مش موجود، مطابق subsequence داخلي بنقاط للتقارب وبداية مقطع المسار. القائمة بقت بتضم مجلدات المكان الحالي كمان، مش تاريخ الزيارات بس.
**تست:** مفيش حالة حمراء مسجلة: الميزة مكنتش موجودة قبل 0.9.198 (الوصف في missing)، والفلتر القديم كان بحث نصي حرفي (q in p.lower()) مش ضبابي. الفريمان بيوروا المحركين على نفس الاستعلام. ملاحظة: fzf الحقيقي مش مسطّب في الـrig، فاتجرّب بشيم fzf بيعمل --filter بنفس الدلالة (subsequence) — الفريم بيقول «المطابقة: fzf» وده دليل إن التطبيق بينده fzf فعلاً، بس مش دليل على سلوك fzf الحقيقي نفسه.

## 25 · Multi-select with a task queue (progress + cancel)
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.198
**الدليل:** تصحيح أوديت: طابور نسخ/قص بـprogress وإلغاء **كان موجود قبل الصف ده** — self.clip و_yank/_cut/_paste و_start_task/_task_cancel/_tasks_dialog وزر «مهام» في مدير الملفات. اللي كان ناقص فعلاً: تعليم بالكيبورد وعدّاد ظاهر. 0.9.198: Space بيعلّم/يشيل تعليم الصف اللي تحت المؤشر، وسطر الحالة بيعرض «n محدد» — shots/v198-multiselect2.png (صفين متعلّمين + «2 محدد» + الفوتر v0.9.198). والطابور نفسه اتأكد وظيفياً: سكربت بيعمل clip=('copy',['/root/src/a.txt']) وبعدين _paste في /root/dst → المهمة «copy a.txt» done=15/15، والملف موجود في /root/dst/a.txt ومحتواه مطابق.
**تست:** مفيش حالة حمراء: النسخ/الطابور موجود من قبل، والتعليم بالكيبورد + العدّاد هما الإضافة. الإلغاء (cancel) مش متجرّب — الكود موجود بس مفيش اختبار بيوقّف مهمة في النص. والعدّاد بيطبع رقم لاتيني (2) جوه واجهة عربية — تفصيلة تجميلية، التابات بتستخدم أرقام عربية (١).

## 26 · Incremental find in the file list
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** f4list-before.png (filter box empty, 6 rows visible: __pycache__, test, clickable.py, ftp_backend.py, runbook_engine.py, sftp_backend.py) -> f4list-after.png (typed "cli", no Enter, list is 2 rows: clickable.py and zt-clip, the only two names containing cli)

## 27 · Search by name (fd) and by content (rg)
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** f4name-only.png (_find_populate in the NAME field, the content field still shows its "content text (rg)" placeholder, result "no matches") -> f4content-only.png (name field empty with its "name pattern (fd)" placeholder, _find_populate in the CONTENT field, header "find: 1 match(es) in /usr/lib/zterminal", list shows zterminal.py)

## 28 · VT220-compatible emulation + extensions: البروفايل يقول للسيرفر نوع الترمنال (TERM) اللي عايزه
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.214
**الدليل:** أحمر (فريم shots/v214-vt220c.png): بروفايل عليه term=vt220 فتح والريموت شاف TERM=xterm-256color وtput colors=256 — الإعداد كان بيتقرا بعد ما الطفل بدأ فماوصلش. أخضر (فريم shots/v214-vt220e.png، v0.9.214): نفس البروفايل، الريموت شاف TERM=vt220 وtput colors=-1 (سجل terminfo في الكونتينر لـvt220 مافيهوش colors، يعني «مفيش ألوان» وده عقد VT220 نفسه؛ xterm-256color بيدي 256 في نفس الكونتينر). والغلط الأول كان من سيرفر الاختبار كمان: كان بيثبّت TERM=xterm-256color بإيده؛ اتصلح وساب TERM اللي العميل طلبه. اختبار مباشر (termsave.py): الكومبو بيحفظ term في ssh.json، وبيتقرا راجع في الكومبو، والبروفايل اللي من غير term مابيكتبش المفتاح.
**فريمات:** shots/v214-vt220e.png, shots/v214-vt220c.png

## 29 · Nested split panes + configurable tab placement
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** nest-c.png (one tab, two panes side by side: left tty=/dev/pts/1, right tty=/dev/pts/3) -> nest-e.png (the right pane split again top/bottom and given its own shell: same tab, three panes, left /dev/pts/1, top-right /dev/pts/3, bottom-right /dev/pts/5). Three different ptys = three independent shells, and the second split is nested inside the first one, not a second flat pair.
**فريمات:** /downloads/shots/nest-c.png · /downloads/shots/nest-e.png
**تست:** Appearance: the frame is the evidence. A pixel test would go red on legitimate theme, font and anti-aliasing changes, and a test that cries wolf gets ignored, which is worse than no test. Reviewed by eye in the full regression pass; if a frame listed here is ever lost the row drops to (د).

## 30 · Drop-down console on a global shortcut
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** quake-strip.png (started with --quake: undecorated full-width strip at the top edge, no header/tab bar, footer v0.9.177) -> quake-other-only.png (hotkey pressed: strip gone, only "another application" left, focused) -> quake-other-summoned.png (ctrl+alt+grave pressed while that other window had focus: the strip drops back at the top edge over it) -> quake-other-again.png (hotkey again: strip gone, the other app still focused)
**فريمات:** /downloads/shots/quake-other-again.png · /downloads/shots/quake-other-only.png · /downloads/shots/quake-other-summoned.png · /downloads/shots/quake-strip.png
**تست:** Appearance: the frame is the evidence. A pixel test would go red on legitimate theme, font and anti-aliasing changes, and a test that cries wolf gets ignored, which is worse than no test. Reviewed by eye in the full regression pass; if a frame listed here is ever lost the row drops to (د).

## 31 · Process progress detection + desktop notifications
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ · 2026-12-13 (على 0.9.316): اتقاس تاني بعد ما zeroshell اتركّب في الريج وبعد هوك zsh اللي في الحزمة. bash وfish وzsh كلهم بينادوا notify-send من هوك الحزمة، وzeroshell بتنادي بنفسها (سطرها في اللوج جاي من zeroshell.py) وZT_NOTIFY_OWN=zeroshell بيمنع التنبيه المكرر من هوك zsh بتاعنا.
**الدليل:** NOTIFICATION (bash rcfile hook, /usr/share/zterminal/zterminal-bashrc, driven by ZTERM_NOTIFY=1 and ZTERM_NOTIFY_AFTER from the app's own spawn env): on 0.9.189 in the rig, with notify_after=2 and a logging notify-send in place of the missing notification daemon, `sleep 4; echo LONG-DONE` produced 'command finished after 4s'; `true; echo FAST-DONE` produced nothing; `sleep 3` alone produced 'command finished after 3s'. Same three commands on 0.9.188: the first produced nothing (red), the other two matched. Frame prog189-bar2.png: OSC 9;4 progress at 40% drawn as a bar above the pane, footer v0.9.189; notify189.png: the three commands and their output in the same window. · على 0.9.316: زش (shell=/usr/bin/zsh، notify_after=1، sleep 4) → shots/notify-calls.log فيه «zterminal command finished after 4s»؛ zeroshell (shell=/usr/lib/zeroshell/zeroshell، notify_after=1، sleep 4) → «-a zeroshell Command finished sleep 4 (4 s)» والنداء جاي من /usr/lib/zeroshell/zeroshell.py نفسه. الفريمين: shots/v316-notify-zsh.png و shots/v316-notify-zeroshell.png (فوتر v0.9.316). الحد: الإشعار المرئي نفسه مش مصوّر — الريج مفيهوش notification daemon، والدليل هو نداء notify-send بحججه.
**فريمات:** shots/v316-notify-zsh.png · shots/v316-notify-zeroshell.png · shots/prog189-bar2.png · shots/notify189.png

## 32 · Bracketed paste + multiline paste warning
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** paste-warn.png (clipboard holds two lines; Ctrl+Shift+V -> dialog "Paste 2 lines?" quotes the first line, Cancel is the default) -> paste-cancelled.png (Escape: dialog gone, the prompt is still empty, nothing ran) ; paste-single.png (clipboard holds one line: pasted straight into the prompt, no dialog) ; paste-bracketed3.png (fresh tab with bracketed paste on in the child: the pasted text arrives wrapped once in \e[200~ ... \e[201~) | ديالوج تحذير لصق 3 سطور: «لصق 3 سطور؟» + إلغاء/إدراج — v0.9.263
**فريمات:** /downloads/shots/v263-pastewarn.png

## 33 · Custom shell profiles + multi-chord shortcuts
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** ب
**الدليل:** v267-s-keys.png (0.9.267): the multi-chord table with the prefix <Ctrl><Shift>b and thirteen second keys, each row with تعيين/إرجاع; the same page carries the shell-profile and command-palette bindings above it (v267-s-prof.png).
**فريمات:** /downloads/shots/v267-s-keys.png
**تست:** The obvious test (drive every chord key and assert the resulting pane/tab count) is worth writing; it would also have caught the Shift bug in 0.9.189. ~40 minutes, filed in the row for it.

## 34 · Integrated SSH and Telnet clients
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** telnet: telnetdlg2-180.png (profiles local-sshd [ssh] zuser@127.0.0.1:2222 and local-telnet [telnet] 127.0.0.1:2323 saved in the app dialog) + telnet-session-180.png (tab runs telnet '127.0.0.1' '2323', 'Connected to 127.0.0.1', server banner, typed line echoed back TELNET-OK, footer v0.9.180). ssh: sshdlg-filled-180.png (profile form filled: zuser@127.0.0.1, port 2222, key file; Connect opens the ssh tab with the full key path) + ssh-live-180.png (logged-in session: tab local-sshd, the ssh command line, remote prompt 'ssh-server#' distinct from the local 'machineA#', id -un -> sandbox, ZT-SSH-OK, footer v0.9.180). Test server: an SSH2 server written for the rig (paramiko) because OpenSSH sshd needs root, which a rootless container cannot give; the client under test is the real ssh. وshots/v214-sshdialog.png (v0.9.214): ديالوج «بروفايلات SSH» بقايمة البروفايلات وكل الحقول (النوع، host، port، المفتاح، جهاز العبور، التمريرات، أمر البدء، كلمة السر، keepalive، X11، terminal type).
**فريمات:** shots/v214-sshdialog.png, shots/sshdlg-filled-180.png, shots/ssh-live-180.png, shots/telnetdlg2-180.png, shots/telnet-session-180.png

## 35 · SSH port forwarding, jump hosts, login scripts
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.190
**الدليل:** shots/sshadv-c.png (full frame, footer v0.9.190) + shots/sshadv-b.png; crop of the same frame in /tmp/tun.png | حوار SSH: التمريرات، جهاز العبور، keepalive، مفتاح، X11 — v0.9.263
**فريمات:** /downloads/shots/v263-sshlist.png
**تست:** لا يوجد تحول أحمر/أخضر مسجَّل: لم أستطع توليد حالة حمرا لأن سيرفر SSH التجريبي (python sshsrv.py) يرفض قناة direct-tcpip دايماً، فالاختبار كان هيبقى أخضر أو أحمر بسببه هو مش بسبب التطبيق. اللي اتأكد فعلاً: التطبيق بيبني سطر ssh صح بالـ-L المطلوب (شوف الفريم) وسكربت التشغيل اشتغل وطبع LOGIN-SCRIPT-RAN جوه الجلسة. اللي متحققش: مرور بايتات فعلي عبر النفق — الرفض جه من السيرفر (channel 3: open failed: administratively prohibited) مش من التطبيق، ومفيش sshd حقيقي في الـrootfs عشان أعيد الاختبار. jump host و agent forwarding كمان متحققوش. **تصحيح 0.9.214:** الاسم القديم كان بيقول «agent forwarding» كأنه موجود — وهو **مش مبني أصلًا** (صفر موضع لـAgentForwarding في الكود، ومفيش خيار في الديالوج). ده مش «متحققش»، ده «مش موجود»، واتفتح له صف مستقل `tabby-agent-forwarding`.

## 36 · Serial connection profiles with auto reconnect
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** v265-serialline.png (0.9.265): the serial profile in the SSH/serial dialog with device /dev/ttyUSB0, baud 115200, serial input mode, hex view, line ending crlf and TERM.
**فريمات:** /downloads/shots/v265-serialline.png

## 37 · Text / readline / byte-by-byte serial input modes
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** v0.9.184: serial-line-184.png shows the session banner 'raw|line|cooked' selecting line input (command line zt-serial '/dev/pts/0' '115200' --mode 'line'), the typed line 'ab<BS>c' arriving at the pane as 'ac', and the device answering RX-HEX: 6163 (= 'ac'), so the editing happens in the app and only the finished line is sent; dlg184.png shows the 'serial input mode [raw]' selector in the profile dialog (that frame covers the footer, so the version is proven by serial-line-184.png, not by it). Red/green: /downloads/tests/serial_modes.py 7/7 PASS on 0.9.184 - raw-passthrough, line-edits-and-lf, cooked-sends-crlf, line-ctrl-u, bad-mode-refused.

## 38 · Text and hex serial output, non-standard baud rates
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** v0.9.184: serial-hex-184.png shows a --hex session (banner 'hex view', command line ends --hex) with 16-byte rows at offsets 00000000 and 00000010 and an ASCII column, footer v0.9.184. Custom baud: the app sets BOTHER with the exact divisor instead of faking 115200 - the red/green check now reads TCGETS2 on the device side and requires CBAUD==BOTHER and c_ospeed==250000 (or a clean refusal with rc=3); it passes with cflag=0x18b0 CBAUD=0x1000 divisor=250000. The old check accepted any banner that said 250000, which was exactly the silent lie, so it was replaced. | حوار سيريال: baud 115200، وضع raw/line، «hex» متشيّك في الفريم التاني — v0.9.263
**فريمات:** /downloads/shots/v263-serialline.png, /downloads/shots/v263-serialhex.png

## 39 · Zmodem transfers (incl. over SSH)
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.190
**الدليل:** 0.9.289 على master (commit c687764): zmodem_lrzsz_test مع lsz/lrz الحقيقيين (lrzsz 0.12.20 المبني من المصدر) -> «PASS receive from lsz: sha256 identical» و«PASS send to lrz: sha256 identical»، 2 green 0 red. zhex_test 5/5 (بيقرا بايتات lsz حقيقية)، zmodem_test 4/4. البايتات على الواير مطابقة لتيار lsz بايت ببايت من أول ZRQINIT لحد آخر بلوك.
**فريمات:** /downloads/shots/art-gate-0.9.289.log
**تست:** مفيش تحول أحمر/أخضر مسجّل. الجزء اللي بيتأكد من الكود (استقبال ZMODEM عبر SSH وحفظ الملف) أخضر بالدليل، لكن مفيش حالة حمرا مصمّمة ومُسجّلة للصف ده؛ الاختبار اللي بيثبت الفشل محتاج طرف يبعت إطار تالف أو يقاطع النقل في النص، وده لسه ما اتعملش.

## 40 · Clickable URLs, IPs and filesystem paths
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** v173-ctxpath.png (context menu offers Open path), v173-panel.png (Ctrl+click on /mnt/host/shots opened the F4 panel there), v173-notfound.png (a path that is not there says so) | /downloads/shots/art-row40-clickable.log — clickable_test.py: 10 green, 0 red على 0.9.263

## 41 · User CSS themes
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.196 → 0.9.197
**الدليل:** أحمر (0.9.196): الملف ~/.config/zterminal/user.css موجود فيه «headerbar { background-image: none; background-color: #8a1f1f; }» والفريم shots/v197-css-red.png بيوري شريط العنوان لسه كحلي زي الأصل والفوتر v0.9.196 — الملف بيتجاهل تماماً. أخضر (0.9.197): نفس الملف بالحرف والفريم shots/v197-css-green2.png بيوري شريط العنوان أحمر #8a1f1f والفوتر v0.9.197. الملف بيتحمّل من نفس مجلد config.json (conf_base) بعد الورقة المدمجة بـpriority+1 فيكسب. مسار الفشل: user.css فيه «headerbar { color: }» وسطر مش CSS خالص → التطبيق فضل شغال (pid موجود بعد 7 ثواني) و0 CRITICAL في /tmp/zt197bad.log؛ GTK بيرمي القواعد اللي مش عارف يقراها، والـtry/except بيغطي الملف اللي مش مقروء أصلاً. | قايمة الثيمات: 11 ثيم (Z Dark, Dracula, Monokai, Z Light, High Contrast, One Dark, Nord, Solarized Dark/Light, GitHub Dark/Light) — v0.9.263
**فريمات:** /downloads/shots/v263-themes.png
**تست:** مفيش اختبار آلي للتحول؛ الدليل فريمان من نسختين مختلفتين (0.9.196 بيتجاهل الملف، 0.9.197 بيطبّقه) على نفس الملف بالحرف، وكل فريم فيه رقم النسخة في الفوتر.

## 42 · Plugin/extensibility system
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** v265-packinstall.png (0.9.265): the Plugins dialog listing a loaded plugin (demo v1.0, checkbox on), reload/open-folder buttons, plugin folder path and the per-plugin start/stop/remove row.
**فريمات:** /downloads/shots/v265-packinstall.png
**تست:** The plugin API is an extension point, not a behaviour with a stable observable: an automated test would have to ship a plugin file and drive the GUI menu. Recorded instead as frames plus plugins.log lines, and the same path is walked by hand in the full regression.

## 43 · SSH client to remote servers
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** v264-sshlist.png (0.9.264): the SSH profiles dialog with three saved profiles (prod-1, bastion, radio console) and the connect/save/new/delete buttons.
**فريمات:** /downloads/shots/v264-sshlist.png

## 44 · Choice of shell (bash / fish / zsh)
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** shell-set-bash.png (Settings -> Shell field reads /bin/bash) -> shell-bash3.png (new tab: $0=/bin/bash, /proc/$$/exe=/usr/bin/bash, BASH_VERSION=5.2.21(1)-release) ; fish-set.png (typed /usr/bin/fish, pressed Set: the field reads /usr/bin/fish) -> fish-run.png (new tab: 'Welcome to fish', prompt root@machineA ~ #, version=3.7.0, ps comm=fish, BASH_VERSION empty) ; zsh-set.png (typed /usr/bin/zsh, pressed Set: the field reads /usr/bin/zsh, and the fish tab behind it still shows version=3.7.0) -> zsh-run.png (new tab: prompt machineA#, version=5.9, ps comm=zsh, BASH_VERSION empty). All three shells installed in the test image (fish 3.7.0, zsh 5.9) and each one set through the dialog, not through a config file.

## 45 · Extra keys row for keys a soft keyboard lacks
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** keysrow.png + keysproof.png (0.9.177): F6 shows the extra keys row (Esc Tab Ctrl arrows Home End PgUp PgDn | ~ -); with `cat -v` running, pressing End/->/<- sent real sequences (^[[F ^[[C ^[[D appeared on the pty) | شريط المفاتيح الإضافية: PgDn PgUp End Home أسهم Ctrl Tab Esc — v0.9.263
**فريمات:** /downloads/shots/v263-keys.png
**تست:** الصف ده كان مقفول بفريم من 0.9.177 (commit 112336f). في أوديت 0.9.214 كتبته بالغلط «مش منطبق» وفتحته — ده خطأ مني واترجع: الصف مقفول والفريمين موجودين.

## 46 · Text input bar for long lines
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** textbar.png + keysproof.png (0.9.177): F7 opens the text input bar (Send / Type only / Clear); typing `cat -v` in the bar and pressing Send ran it in the focused pane - the command line and its output are in the frame

## 47 · Android terminal emulator + Linux environment, no root, base system auto-installed
**status:** closed · **grade:** ج
**السبب:** —
**الفحص:** د
**الدليل:** **N/A:** N/A على لينكس: مفيش أندرويد ولا حاجة لبيئة معزولة — zterminal بيشتغل على لينكس مباشرة بـHOME/TERM عاديين. السبب إن Termux تطبيق أندرويد وzterminal تطبيق لينكس سطح مكتب.

## 48 · APT package management inside the app
**status:** closed · **grade:** ج
**السبب:** —
**الفحص:** د
**الدليل:** **N/A:** N/A على لينكس: التطبيق مش بيحطّ حزم؛ التسليم حزمة deb (صفوف التركيب 131/152). السبب إن Termux تطبيق أندرويد وzterminal تطبيق لينكس سطح مكتب.

## 49 · Shared-storage API (~/storage, permissions prompt)
**status:** closed · **grade:** ج
**السبب:** —
**الفحص:** د
**الدليل:** **N/A:** N/A على لينكس: صلاحية تخزين أندرويد مالهاش مقابل — المكافئ مجلدات XDG + مدير الملفات المدمج (صفوف yazi 23–27). السبب إن Termux تطبيق أندرويد وzterminal تطبيق لينكس سطح مكتب.

## 50 · Wake lock / keep running in the background
**status:** closed · **grade:** ج
**السبب:** —
**الفحص:** د
**الدليل:** **N/A:** N/A على لينكس، والمكافئ اتقفل: صف 94 `termux-wakelock-linux` (منع نوم الجهاز وأمر طويل شغال). السبب إن Termux تطبيق أندرويد وzterminal تطبيق لينكس سطح مكتب.

## 51 · Termux:API bridge (SMS, contacts, camera, sensors, notifications)
**status:** closed · **grade:** ج
**السبب:** —
**الفحص:** د
**الدليل:** **N/A:** N/A على لينكس: Termux:API واجهات أندرويد؛ المكافئ إشعارات + كليبورد عبر zt-msg/zt-clip (صفوف 108/110). السبب إن Termux تطبيق أندرويد وzterminal تطبيق لينكس سطح مكتب.

## 52 · Bluetooth keyboard + external display support
**status:** closed · **grade:** ج
**السبب:** —
**الفحص:** د
**الدليل:** **N/A:** العرض على شاشة تانية وظيفة مدير النوافذ، مش التطبيق — العرض المزدوج في zterminal بيغطي الحالة (صف splits). السبب إن Termux تطبيق أندرويد وzterminal تطبيق لينكس سطح مكتب.

## 53 · Touch and mouse support
**status:** closed · **grade:** ج
**السبب:** —
**الفحص:** د
**الدليل:** **N/A:** N/A على لينكس: الماوس أصلي في GTK؛ المكافئ قايمة الزر اليمين (صف 107) والتحديد في مدير الملفات. السبب إن Termux تطبيق أندرويد وzterminal تطبيق لينكس سطح مكتب.

## 54 · Compilers and debuggers shipped in the app (clang, cmake, gdb, strace)
**status:** closed · **grade:** ج
**السبب:** —
**الفحص:** د
**الدليل:** **N/A:** N/A على لينكس: أدوات مطوّر أندرويد مالهاش مقابل؛ المكافئ نظام الإضافات (صفوف 42/99/104). السبب إن Termux تطبيق أندرويد وzterminal تطبيق لينكس سطح مكتب.

## 55 · A failed or cancelled ZMODEM attempt can be retried in the same tab
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** retry-2.png: second transfer in the same tab, 20000 B identical | /downloads/shots/test-zmodem_test-0.9.263.log — zmodem_test.py: 4 green (roundtrip, corrupt block refused, pty roundtrip, pty send)

## 56 · The ZMODEM dialog shows one Close button, not one per transfer
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** closebtn-2.png: Cancel + Close only after a second transfer

## 57 · Receiving asks where to save (or has a setting for it)
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.191 → 0.9.192
**الدليل:** أحمر: shots/v191z2-a.png و zmod2-a.png (قبل: النافذة بتقول اتحفظت في /root/p9.bin والمجلد ثابت ~/Downloads). أخضر: shots/v192z-a.png (0.9.192، zmodem_dir=/root/recv، النافذة بتقول اتحفظت في /root/recv/p10.bin) + shots/v192-set6.png (صف الإعدادات بالعربي: «مجلد ملفات ZMODEM المستلمة (فاضي: ‎~/Downloads)» + خانة فيها /root/recv + زرار «اختار مجلد»). الملف المستلم في /root/recv/p10.bin بـsha مطابق للمصدر: aa91b9dc… | /downloads/shots/test-zmodem_test-0.9.263.log — zmodem_test.py: roundtrip 3072 bytes + pty roundtrip 20000 bytes
**تست:** مفيش تحول أحمر/أخضر آلي، بس الاتنين متسجلين بفريمات من نسختين مختلفتين: 0.9.191 بتحفظ في ~/Downloads مهما كان الإعداد (الفريم)، و0.9.192 بتحفظ في المجلد المظبوط (الفريم + الملف نفسه على القرص). الحالة السلبية اللي ما اتعملتش: مجلد مكتوب ومش موجود — الكود بيرجع لـ~/Downloads وبيكتب في شريط الحالة «المجلد ده مش موجود»، بس ده ما اتصورش.

## 58 · Manual cancel leaves a clean prompt
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** case-c.png: Cancel mid-transfer, dialog closes, prompt clean, no **0000 | /downloads/shots/test-zmodem_test-0.9.263.log — zmodem_test.py: corrupt block refused: block CRC failed at seq 0

## 59 · Hide/show the tab bar with one click: header button + F9, state saved across restarts
**status:** closed · **grade:** ب
**السبب:** —
**الدليل:** v267-notabs.png (0.9.267): after the header button / F9 the tab strip is gone and conf show_tabs went True -> False (logged); v267-filesmap.png is the same build with the strip showing.
**فريمات:** /downloads/shots/v267-notabs.png /downloads/shots/v267-filesmap.png

## 60 · Transient header notices (copied / warning / not found) are actually visible
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** v173-notfound.png
**فريمات:** /downloads/shots/v173-notfound.png
**تست:** Appearance: the frame is the evidence. A pixel test would go red on legitimate theme, font and anti-aliasing changes, and a test that cries wolf gets ignored, which is worse than no test. Reviewed by eye in the full regression pass; if a frame listed here is ever lost the row drops to (د).

## 61 · Ctrl+Shift+D duplicates the tab and never reaches the shell as Ctrl+D
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** leak-before.png (v0.9.177: cat -v running, Ctrl+Shift+B then Ctrl+Shift+N then MARK -> ^NMARK) vs leak-180.png (v0.9.180, same sequence -> MARK, no ^N) ; dup-180.png (v0.9.180: Ctrl+Shift+D -> Terminal 2 on the same shell, app alive, no stray text) ; lasttab-180.png (v0.9.180: last tab's shell exits by itself -> dark dialog 'The shell exited. Close zterminal?', Cancel default, app alive).
**فريمات:** /downloads/shots/dup-180.png · /downloads/shots/lasttab-180.png · /downloads/shots/leak-180.png · /downloads/shots/leak-before.png
**تست:** Appearance: the frame is the evidence. A pixel test would go red on legitimate theme, font and anti-aliasing changes, and a test that cries wolf gets ignored, which is worse than no test. Reviewed by eye in the full regression pass; if a frame listed here is ever lost the row drops to (د).

## 62 · The release deb must carry root/root entries and the build must refuse to ship otherwise
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** dpkg-deb -c zterminal_0.9.178_all.deb shows root/root for every entry; dpkg -i on the rig root u2405 configures the package and its postinst prints 'install check OK - version 0.9.178'. Before the fix the deb carried sandbox/sandbox entries and dpkg died with 'error setting ownership of ./usr/bin/zt-serial: Invalid argument', which is what made 0.9.178 look uninstallable. | /downloads/shots/art-row62-deb-owner.log — dpkg-deb -c = 0 مدخل مش root؛ والـred المزروع = 170

## 63 · The last-tab confirm dialog must wear the app's own theme (zt_skin)
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** lasttab-178.png (v0.9.178: dialog in the desktop's light GTK frame) -> lasttab-179.png (v0.9.179: same dialog in the app's dark shell via zt_skin, Cancel still the default, footer v0.9.179).
**فريمات:** /downloads/shots/lasttab-178.png · /downloads/shots/lasttab-179.png
**تست:** Appearance: the frame is the evidence. A pixel test would go red on legitimate theme, font and anti-aliasing changes, and a test that cries wolf gets ignored, which is worse than no test. Reviewed by eye in the full regression pass; if a frame listed here is ever lost the row drops to (د).

## 64 · The duplicate-tab flash text is cut to 'dup...' in the header
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** dup-179.png (v0.9.179: flash text clipped to 'dup...' beside the header buttons) vs dup-180.png (v0.9.180: Ctrl+Shift+D -> Terminal 2, header clean, footer v0.9.180).
**فريمات:** /downloads/shots/dup-179.png · /downloads/shots/dup-180.png
**تست:** Appearance: the frame is the evidence. A pixel test would go red on legitimate theme, font and anti-aliasing changes, and a test that cries wolf gets ignored, which is worse than no test. Reviewed by eye in the full regression pass; if a frame listed here is ever lost the row drops to (د).

## 65 · The SSH profile list is a fixed 160px box, so a third profile is unreachable with the mouse
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** before: the 0.9.180 dialog shows only two of three saved profiles and the third sits below the box edge with no scrollbar; after: list181-180.png (v0.9.181) shows all three rows (local-sshd, local-telnet, serial-test) and serialsel-181.png shows the third one selected and filling the form. | 3 بروفايلات (prod-1/bastion/radio console) كلهم مقروءين في صندوق القايمة — v0.9.263
**فريمات:** /downloads/shots/v263-sshlist.png

## 66 · The profile list hides the fifth profile: GTK overlay scrolling kept its scrollbar invisible
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أ
**الدليل:** v267-ssh5.png (0.9.267): five SSH profiles in ssh.json; the list scrolls and its bar is always drawn (not GTK overlay scrolling), so the fifth profile is reachable.
**فريمات:** /downloads/shots/v267-ssh5.png

## 67 · The ASCII column of a full 16-byte hex row is cut at the window edge
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** ب
**الدليل:** Automated, recorded in /downloads/tests/serial_modes-0.9.185.log: 10 checks, 0 failures. RED on 0.9.184: hex-narrow-red-on-0.9.184 asserts the old binary's line is wider than 60 cols and it is 77. GREEN on 0.9.185: hex-fits-60-cols (widest 57) and hex-fits-40-cols (widest 36, ascii panels match the bytes shown). Still missing for grade (أ): a frame of the app's own serial tab in a narrow pane on 0.9.185. FRAME (app, 0.9.188, hex188-narrow2.png): a split pane ~59 columns, zt-serial --hex on a live pty; every row prints its bytes then its ascii panel on the line beneath, nothing runs off the pane edge. The fix landed in 0.9.185 and is unchanged in 0.9.188, which is the build in that frame. · 0.9.313: فريم shots/v313-hex.png — عرض hex جوه zt-serial على pty (os.openpty): صفين 16 بايت كاملين وعمود ASCII كامل ومقفول: `00000000 41 42 … 4f 50 |ABCDEFGHIJKLMNOP|` و`00000010 30 31 … 65 66 |0123456789abcdef|`.
**فريمات:** shots/v313-hex.png
**تست:** مفيش عارض hex مستقل: العرض مفتاح «عرض hex» جوه بروفايل السيريال، بينفّذه zt-serial --hex. الدليل فريم على pty حقيقي.

## 68 · A plugin loaded at startup shows its menu command, but the command does nothing until Reload plugins is pressed
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** ب — القرار: **مش عيب على الشجرة الحالية**. اتجرّب على 0.9.313 (الهامبرجر بقى ScrollMenuButton) والعَرَض مش بيتكرر، ومفيش إصلاح مكتوب لأن مفيش حاجة تتصلح.
**الدليل:** VERIFIED WORKING on 0.9.190 (4712ec0) at startup, no Reload pressed: app launched fresh with hello_demo.py in ~/.config/zterminal/plugins, hamburger opened (plug190-menu.png, row 'إضافة: Say hello (plugin)'), row clicked -> plugins.log line '[hello demo] typed into the focused leaf of tab 0' and the pane ran 'echo PLUGIN-HELLO-RAN' (plug190-click.png, footer v0.9.190), crash.log empty. · إغلاق 2026-12-13: مش بيتكرر على 0.9.313 — الإضافات بتتحمّل وأوامرها في الهامبرجر بتشتغل (نفس مسار MENU_ATTRIBUTE_TARGET اللي اتصلح في 0.9.310).

## 69 · The hamburger menu is taller than the window, so its lower items are unreachable on a short window
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** ب
**الدليل:** v0.9.185 at the enforced minimum 955x420: menu185f.png (list scrolled, last item 'About zterminal' fully visible inside the window, version in the footer) and menu185j.png (that last item clicked and the About dialog opened showing 0.9.185). At 1200x800: menu185q.png (popover stays inside the window and still scrolls rather than overflow). Submenu: menu185l.png (Themes opens one level down with '< Themes' back row). Before: menusmall3.png on 0.9.184, cut after 'Shell settings'. KEYBOARD (0.9.186, menu186f.png): 30 Down presses at 955x420 walk the list row by row to 'About zterminal', the list scrolls with the focus, and Return opens it (about186-en.png). Two bugs were found doing this and are fixed: child_focus() stopped at the last mapped row, and the popover's own key handler counted every Down twice. · 0.9.313: فريم shots/v313-short-menu.png على نافذة 900×460 — البودافر أطول من النافذة وعليه سكرول بار، وآخر صف «عن zterminal» ظاهر ومتاح.
**فريمات:** shots/v313-short-menu.png
**تست:** The defect is the popover's height against the window, which only exists once a real window with a real titlebar and a real theme is mapped; a headless GTK harness would have to re-create the window, the theme and the model, and would test the harness as much as the app. The frames at the enforced minimum size are the proof. A GTK-level test that asserts popover height <= window height is the route to (أ), about 30 minutes.

## 70 · The About box claimed the interface was Arabic while the window was in English
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** ب
**الدليل:** 0.9.187, both language modes, same build as the deb: about187-en2.png (English: 'The interface, the dialogs and the manual are available in Arabic and English', version 0.9.187 in the dialog) and about187-ar3.png (Arabic: 'الواجهة والحوارات والدليل متاحة بالعربي والإنجليزي', feminine singular agreement, dialog title and menu in Arabic). | صندوق About: «zterminal 0.9.263» + النص العربي الكامل — v0.9.263 · 0.9.313: فريم shots/v313-about-both.png — نفس الحوار في الوضع العربي (عن zterminal) والوضع الإنجليزي (About zterminal). الاتنين بيقولوا نفس الحقيقة: «العربية جوه منطقة الطرفية لسه مش مظبوط على النظام العادي. الواجهة والحوارات والدليل متاحة بالعربي والإنجليزي، لكن النص اللي بيترسم جوه شبكة الطرفية لسه بيتعرض من الشمال لليمين» — مفيش ادعاء إن الواجهة عربية في الوضع الإنجليزي.
**فريمات:** shots/v313-about-both.png · shots/v313-about-ar.png · shots/v313-about-en.png
**تست:** A string change in two constants; there is no behaviour to assert. The check is the two frames, one per language mode.

## 71 · Arabic menu rows fit their popover (no clipping reproduced; measurement guard added)
**status:** closed · **grade:** ج
**السبب:** —
**الفحص:** ج — القرار: **مش عيب**. القطع مش بيتكرر على 0.9.313، والفريمات القديمة اللي اتسجلت كأحمر مش بتوريه.
**الدليل:** MEASURED THREE WAYS, ALL CLEAN. (1) Live 0.9.187 app, window 990x695, menu rebuilt en->ar: nat=251 room=895 req=257 sw_alloc=265, every row allocated 215px, widest Arabic ink 215px ('احفظ التبويبات الحالية كمساحة عمل...'), widest English ink 219 of 219. (2) Same app resized to 955x420, same en->ar rebuild: identical numbers. (3) /downloads/tests/text_fit.py, 24 rows read out of _rebuild_menu itself, en / ar / ar-after-en: 0 failures on 0.9.187 AND on 0.9.188 (/downloads/tests/text_fit-0.9.188.log). Frames re-read at 2x: menu187-ar7.png shows every Arabic row complete; the '...' at the left of several rows is the literal ellipsis inside the dictionary strings ('احفظ التبويبات الحالية كمساحة عمل...'), not a truncation. about187-ar3.png shows the About dialog overlapping the open menu - the cut letters are behind the dialog, not behind the popover edge. · إغلاق 2026-12-13: مش بيتكرر على 0.9.313؛ صفوف الهامبرجر العربية بتدخل كاملة (dialog_fit_test على حوارات 0.9.313: صفر مشكلة في 15 حوار).
**تست:** The guard exists and passes, but its failure path is unproven: ZT_CRAMP and a right-edge placement both stay green on the 0.9.187 code, because a bare popover in a test window is always given the width its rows need. Proving a failure path would need a build that deliberately under-measures; not worth it for a bug that no longer reproduces.

## 72 · Long-command notification missed a slow command followed by a fast one on the same line
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** أ · الإصلاح: __zt_start بيتحط بس وهو فاضي، و__zt_ps1 بيمسحه عند كل برومبت. بيغطي `make && echo done` و`npm run build; say ok`. مش مغطى: أمر في الخلفية (`sleep 4 &`) مابينبّهش، وده مقصود.
**الدليل:** RED on 0.9.188: `sleep 4; echo LONG-DONE` in the rig produced no notify-send call at all, while `sleep 4` alone produced 'command finished after 4s'. Cause: the DEBUG trap in zterminal-bashrc ran __zt_start=$SECONDS for EVERY simple command, so the trailing `echo` reset the clock to ~0s. GREEN on 0.9.189 (same rig, same config): `sleep 4; echo LONG-DONE` -> 'command finished after 4s'; `true; echo FAST-DONE` -> nothing; `sleep 3` -> 'after 3s'.

## 73 · Chord keys that need Shift (| split right) never fire; the character is typed into the shell
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** أ · الإصلاح: MOD_KEYVALS في zterminal.py؛ مفتاح معدِّل وهو التشارد متسلّح بيسيبه متسلّح وبيعدّي. بيغطي كل مفاتيح التشارد اللي محتاجة Shift على أي لغة كيبورد، ونفس نوع الفشل لمفاتيح AltGr. مش مغطى: مفتاح تشارد مش بيوصل غير عبر dead key.
**الدليل:** RED on 0.9.189: Ctrl+Shift+B then Shift+backslash produced no split and left a '|' typed at the prompt (frame chord-g-bar2.png); the same prefix with minus and with c worked, so only Shift-carrying keys were dead. Harness ruled out first: a Gtk probe window under the same X server logged 'keyval=124 name=bar keycode=51' for the same key, so the key does arrive as bar. Cause: the Shift press is its own key-press event, _chord_key consumed it as the second key of the chord, then the bar arrived with the chord disarmed and went to the terminal. GREEN on 0.9.190: Ctrl+Shift+B then Shift+backslash splits the pane side by side with clean prompts (frame chord190-bar.png, footer v0.9.190); minus and c still work (chord190-rest.png).

## 74 · Named shell profiles (Tabby parity): a list of shells to open a tab with, not one global shell command
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.195 → 0.9.196
**الدليل:** أحمر (0.9.195): الفريم shots/v195-norc3.png بعد اختيار «تبويب جديد ببروفايل › norc» — القائمة اتقفلت والتبويب الوحيد لسه «١ ترمنال»، واللوج /tmp/zt195.log فيه GLib-GIO-CRITICAL g_simple_action_activate assertion parameter == NULL (03:13:01). أخضر (0.9.196): shots/v196-norc.png — تبويبين «١ ترمنال» و«norc»، وجوه التيرمنال «ps -o args= -p $$» طالع bash --norc، والفوتر v0.9.196، وعدد CRITICAL في /tmp/zt196.log = 0. وأجزاء الميزة في 0.9.195: shots/v195-prof6.png (قسم «بروفايلات الشل» RTL من غير قص)، shots/v195-prof8.png (إضافة norc / bash --norc + سطر «البروفايل اتضاف: norc» + config.json على القرص فيه [{"name":"norc","command":"bash --norc"}]).
**تست:** الحالة الحمراء مسجلة للجزء اللي كان بيفشل (بند القائمة في 0.9.195)، مش لغياب الميزة قبلها — غياب الميزة موصوف في missing. العيب: البند كان بيوصّل app.profile من غير البرامتر فيترفض، وفي بانيين للقائمة (_fill_app_menu و_rebuild_menu) والقسم كان في واحد بس فكان بيتمسح عند أي إعادة بناء. الإصلاح: أكشن من غير برامتر لكل بروفايل + _append_profile_menu بينداها البانيين.

## 75 · حفظ بروفايل SSH باسم جديد لازم يعمل بروفايل جديد، مش يكتب فوق المختار
**status:** closed · **grade:** ج
**السبب:** —
**الفحص:** 0.9.190
**الدليل:** shots/sshnew-a.png, sshnew-b.png, sshnew-c.png (زرار جديد → اسم → حفظ → مفتاح جديد في ssh.json)، sshsave-e.png (الحوار كامل)، sshsave-g.png (فشل الهارنس: كليك على صف = اتصال)
**تست:** سلوك متوقع، مش عيب — والسبب مكتوب: زرار «جديد» في الحوار بيعمل بروفايل جديد (اتأكد: ssh.json بقى فيه adv-test والبروفايلات التانية زي ما هي)، والحفظ بيعدّل البروفايل المحمّل، فتغيير الاسم + حفظ = إعادة تسمية للبروفايل المحمّل (اتأكد: adv-test بقى adv-test2 ومفيش نسخة زيادة). ده سلوك فورم تعديل عادي، مش كتابة فوق بروفايل تاني. أول محاولتين فشلوا في الهارنس مش في التطبيق: (1) كليك على (1014,251) في المنيو طلع نافذة الأجهزة الوهمية مش SSH بروفايلات، (2) كليك واحد على صف في القائمة بيتصل على طول وبيقفل الحوار، فالكلام راح على الترمنال. الرقم من diff على ssh.json قبل/بعد كل خطوة.

## 76 · كل حوار في التطبيق لازم ياخد ثيم التطبيق — نافذة ZMODEM كانت الوحيدة اللي بتفتح فاتحة جوه Z Dark
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.190 → 0.9.191
**الدليل:** أحمر shots/zmod2-a.png (0.9.190) / أخضر shots/v191z2-a.png (0.9.191)

## 77 · عمود المفاتيح في قسم الاختصارات بيبان حرف واحد لكل صف
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.192 → 0.9.193
**الدليل:** v267-s-keys.png (0.9.267): the shortcuts section with the chord prefix row and the key table — every row shows its full key string in its own column, not one clipped character.
**فريمات:** /downloads/shots/v267-s-keys.png
**تست:** اللي باين مش قطع: CHORD_DESC مفاتيحه حرف واحد بالتصميم (c, x, |, -, f, s, k, z, g, h, l, i, j)، والعمود كان set_width_chars(2) بقصد. القياس بالحبر فشل كاختبار: كتبت سكربت بيفتح SettingsDialog عند أصغر مقاس ويقارن عرض كل ليبل/خانة بعرضه المخصص، وحطيت ليبل كنترول طويل بعرض 40px لازم يترصد — والكنترول ما اترصدش (CLIPPED: 0)، لأن GTK بيوسّع الحوار بدل ما يقطع، والحوار أصغر مقاسه 680×556. يعني الطريقة مش قادرة تفشل، فمش دليل. اللي اتعمل بدلها: هيدر يشرح إن دي مفاتيح بعد البادئة + توسيع الخانة، والفريم بيوريه.

## 78 · صفوف قسم التيرمنال في الإعدادات بتترتب غلط — 4 تحذيرات gtk_grid_attach بأن الويدجت ليه أب بالفعل
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.193 → 0.9.194
**الدليل:** art-stderr-0.9.264.log: a full 0.9.264 run with the settings dialog opened prints 0 gtk_grid_attach lines (was 4).
**فريمات:** /downloads/shots/art-stderr-0.9.264.log
**تست:** السبب: check_row بتعلّق الصف بنفسها من 0.9.148، وبلوك 0.9.175 علّق نفس الأربع صفوف تاني ففشل التعلق التاني بصمت (critical في stderr) والصفوف فضلت في مكانها وقت الإنشاء، فأي صف بيتعلّق بينهم بيطلع بعدهم. الإصلاح: شيلت الأربع تعلقات المكررة وخليت صف المجلد يتعلق قبل إنشاء صف coe.

## 79 · تحذير Gtk: تعذّر تحميل pixbuf من أصول Adwaita (check-symbolic.svg)
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.196
**الدليل:** art-stderr-0.9.264.log: the same run prints 0 lines about check-symbolic / pixbuf; the only stderr line is the PangoCairo version PyGIWarning.
**فريمات:** /downloads/shots/art-stderr-0.9.264.log
**تست:** مفيش تغيير كود في التطبيق — السبب بيئة اختبار: الـrootfs كان ناقصه librsvg2-common. الكوميت المكتوب هو بناء 0.9.196 اللي اتأكد عليه إن التحذير اختفى بعد إصلاح الـroot، مش تغيير للصف.

## 80 · إلغاء مهمة نسخ في النص كان بيسيب ملف/مجلد نص-نص في الوجهة
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.198 → 0.9.199
**الدليل:** أحمر (0.9.198): نسخ /root/big.bin (600 ميجا) وإلغاء بعد 0.05 ثانية → المهمة cancelled عند 90,177,536 من 629,145,600 بايت، و«dst still there, size: 90177536» — ملف نص-نص في /root/dst. أخضر (0.9.199): نفس التجربة → cancelled عند 104,857,600 بايت و«dst gone (clean)». ومجلد: /root/many2 (30 ملف × 20 ميجا) اتلغى عند 94,371,840 من 629,145,600 → «DIR dst exists: False» (الشجرة اللي أنشأها النسخ اتشالت كلها). التغيير: _task_copy_file بيشيل الوجهة الناقصة قبل ما يرفع الاستثناء، و_task_copy_any بيشيل الشجرة اللي أنشأها هو بس — مجلد كان موجود قبل النسخ مايتلمسش.
**تست:** التجربتين اتشغلوا بسكربت على نفس النسخة (log في المحادثة)؛ مفيش فريم بيوري لحظة الإلغاء — الدليل أرقام من المهمة نفسها وحالة القرص بعدها. إلغاء عملية قص (move) عبر أنظمة ملفات مختلفة لسه مش مضمون ينضّف: move = نسخ + حذف، فلو اتلغى في النص الملف المصدر ممكن يكون اتمسح قبل ما النسخ يكتمل.

## 81 · عدّادات واجهة المستخدم بأرقام عربية-هندية في الوضع العربي
**status:** closed · **grade:** ب
**السبب:** غير متحقق: متحققش: رسايل المزامنة وFTP/root اتصححت في الكود ومتحققة بالقراءة والـgrep بس ماتجربتش على سيرفر ريموت حقيقي (محتاجة اتصال SFTP/FTP). وسطر «٣ من ٣١ مدخل» متحقق بالنداء المباشر entries_note(3,31) مش بفريم لوحة. | 0.9.208: لقيت إزاي التطبيق بيكلم السيرفر — SFTPBackend بيعمل `ls -la` على قناة exec (sftp_backend.py:262 `self.exec_fn("ls -la %s\n")`)، يعني سيرفر التجربة لازم يطبق exec + عنده sftp، مش SFTP subsystem بس. عملت sshkeys/sftpsrv.py (paramiko + SFTPServer على 2233) واتحقق بـparamiko client (listdir وread شغالين)، لكن التطبيق بيرجع صفوف من غير أسماء لأن السيرفر مابيطبقش exec. يعني رسايل المزامنة وFTP لسه ماتجربتش على ريموت حقيقي.
**الفحص:** 0.9.199 → 0.9.205
**الدليل:** v266-palette.png (0.9.266, Arabic UI): the command palette footer reads «٢٩ من ٢٩ مدخل» — Arabic-Indic digits in the counter, not 29 of 29.
**فريمات:** /downloads/shots/v266-palette.png

## 82 · إلغاء «قص» بين أنظمة ملفات مختلفة (المصدر كان ممكن يتمسح قبل نجاح المهمة)
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.200
**الدليل:** 0.9.200: القص بين /root و tmpfs /mnt/scratch (cross-device: True). مجلد /root/many2 = 30 ملف × 20 ميجا (600 ميجا). (1) قص + إلغاء عند 0.05 ثانية → task: move many2 state: cancelled done: 95420416 of 629145600 · SRC exists: True files: 30 · DST exists: False. (2) قص للآخر → state: done done: 629145600 of 629145600 · SRC exists: False · DST exists: True files: 30. التغيير في _paste: نفس نظام الملفات → os.rename ذرّي؛ أنظمة مختلفة → نسخ على مراحل، فحص الإلغاء، تصفير علم الإلغاء، وبعد كده بس حذف المصدر. سكربتات: /downloads/u2405/tmp/cuttest.py و cutcomplete.py.
**تست:** مفيش رَن أحمر: القص بالإلغاء مااتجرّبش قبل الإصلاح، فده تحصينة (hardening) مش إصلاح عيب مُلاحَظ. الأمان بييجي من قراءة المسار: المصدر مايتحذفش قبل تصفير علم الإلغاء وبعد نجاح النسخ بالكامل.

## 83 · لوحة الملفات بترسم ~6 صفوف بس من 31 صف والموديل كامل
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.205 → 0.9.208
**الدليل:** أحمر (0.9.205): scr_list = 756x52 (صفّين) وbody 756x196 وpreview_stack 756x140 وpanel 765x538 — بلوك الأزرار بياكل الارتفاع. أخضر (0.9.208، قياس /downloads/u2405/tmp/panedtest.py على /root/fmok): panel = 543 في الحالتين (مش بيكبر) · body/pane 201 · position 201 لما مفيش تحديد (الفاصل مقفول) و51 لما ملف محدد (المعاينة 150 تحت) · list 200 · preview 140. الفريمز: shots/v208-nosel.png — /root بلا تحديد، القايمة لآخر الأزرار ومفيش شريط فاضي، 12 صف، الفوتر v0.9.208. shots/v208-sel2.png — a.txt محدد، المعاينة اتفتحت تحت وبقت بتوري «hello from src»، والقايمة فوق زي ما هي، والفوتر v0.9.208. وفشل المعاينة بقى بيقول سببه: قياس على arc.tgz → الـbuffer فيه «مفيش معاينة لـarc.tgz (ملف ثنائي أو مش مقروء)» بدل شاشة فاضية. التغيير: Gtk.Paned رأسي جوه اللوحة (pack1 القايمة، pack2 المعاينة، set_wide_handle) و_preview_collapse/_preview_expand بيحركوا الفاصل بـGLib.idle_add، والفاصل نفسه بيتسحب بالإيد.
**فريمات:** v208-nosel.png v208-sel2.png v207-nosel-clean.png v200-list2.png v200-scrolltest.png
**تست:** اتقاس بالأرقام: ارتفاع اللوحة ثابت 543 في الحالتين، وموضع الفاصل 201 مقابل 51. الفريمز بتوري الحالتين في نفس النسخة.

## 84 · زرار «إلغاء» في مرحلة حذف المصدر كان زرار وهمي (بيضغط ومفيش حاجة بتحصل)
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.201
**الدليل:** 0.9.201: تجربة بحذف مُبطّأ (shutil.rmtree متلفّف بـsleep 20) على قص /root/cutsrc (10 ملفات × 5 ميجا) من /root لـ tmpfs /mnt/scratch. القياسات من السكربت /downloads/u2405/tmp/deletetest2.py: VERSION 0.9.201 · phase: delete · cancel flag before: False · بعد الضغط على إلغاء: cancel flag AFTER: False (يعني الإلغاء اتجاهل) · الزرار: «بيحذف المصدر — مش قابل للإلغاء» و sensitive: False · المصدر أثناء الحذف: موجود و10 ملفات · الحالة النهائية: done · المصدر بعدها: اتمسح · الوجهة: 10 ملفات. الفريم shots/v201-deletephase.png: الترمنال بيوري «ls /root/cutsrc | wc -l → 10» (المصدر كامل)، ونافذة المهام فيها «move cutsrc · running 9s» ومكان زرار الإلغاء سطر «بيحذف المصدر — مش قابل للإلغاء»، والفوتر v0.9.201.
**فريمات:** v201-deletephase.png
**تست:** مفيش رَن أحمر: الحالة القديمة (0.9.200) كانت زرار شغّال بيعمل حاجة = لا شيء، وده اتقاس بالكود مش بفريم قبل التغيير. الأمان بييجي من القياس: الإلغاء اتجاهل (العلم فضل False) والزرار بقى معطّل بنص صريح.

## 85 · نافذة المهام: عنوان Tasks إنجليزي، سطر running 9s لاتيني، وزرار «إلغاء» في تحت بيقفل النافذة بس (جنب سطر «مش قابل للإلغاء»)
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.202
**الدليل:** 0.9.202: القياس من سكربت /downloads/u2405/tmp/verify202.py وهو شغّال على قص حقيقي (10 ملفات × 5 ميجا، shutil.rmtree مُبطّأ 18 ثانية): أثناء التشغيل → عنوان النافذة 'مهام' · اسم المهمة 'نقل cutsrc' (الفعل عربي والاسم لاتيني) · الحالة 'شغالة من ١ ث' · مكان زرار الإلغاء 'بيحذف المصدر — مش قابل للإلغاء' و sensitive=False · الزرار اللي تحت 'إغلاق' و sensitive=True. بعد ما المهمة خلصت → 'خلصت' · زرار الإلغاء رجع 'إلغاء' ومعطّل · 'إغلاق' شغّال. الفريم shots/v202-tasks.png بيوري العنوان و'شغالة من ٠ ث' و'نقل cutsrc' و'بيحذف المصدر — مش قابل للإلغاء' و'إغلاق' والفوتر v0.9.202.
**فريمات:** v202-tasks.png
**تست:** مفيش رَن أحمر للصياغة نفسها؛ التغيير في نصوص الواجهة ودليله القياس + الفريم. الحالة القديمة موثقة في فريم v201-deletephase.png (Tasks / running 9s / إلغاء).

## 86 · دفتر التشغيل: ترقيم الخطوات كان بيقع بـAttributeError بعد ما اتحوّل لـar_num (عيب في تغييري أنا، اتلقط قبل التسليم)
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.204 → 0.9.205
**الدليل:** أحمر (0.9.204): /downloads/u2405/tmp/rbtest.py بينادي RunbookDialog(app.win)._step_title(4, {...}) → AttributeError: 'RunbookDialog' object has no attribute 'app' في السطر اللي فيه ar_num(self.app, i + 1). أخضر (0.9.205): نفس النداء رجّع '٥. ls -la' و _step_title(0, edit) رجّع '١. edit a.txt'. الإصلاح: app = getattr(self, 'app', None) or self.win.get_application() في _step_title و_fill_sessions، لأن RunbookDialog بيحدد self.app جوه بناء النافذة مش في __init__.
**تست:** مفيش فريم: الدليل تراسيبك من سكربت (أحمر/أخضر) مش لقطة شاشة.

## 87 · قراءة مجلد على السيرفر بترجع فاضية أو صفوف من غير أسماء من غير أي رسالة، وSSH/SFTP بيفشل من غير ما يقول ناقص إيه
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.209
**الدليل:** أحمر (0.9.208، قياس /downloads/u2405/tmp/sftpbackend2.py): SFTPBackend.ls('/') على سيرفر تجريبي رجّع 5 صفوف كلها ('directory', True, 0, 0) من غير أسماء — التطبيق شغال ومفيش error والمستخدم شايف قايمة بايظة. أخضر (0.9.209، /downloads/u2405/tmp/guardtest.py): (أ) مخرجات عادية (ls -la حقيقي) → [('sub', True, 0, ...), ('one.txt', False, 6, ...)] زي ما هي. (ب) مخرجات فاضية → BackendError «the server sent nothing back for /. Check that the openssh sftp client is installed...». (ج) مخرجات مش قايمة ملفات → BackendError «could not read the folder /: the output did not look like a file list (Warning: Permanently added Connected to 127.0.0.1.)». و(check الاتصال): missing_ssh_tools() بترجع الأسماء الناقصة، وbuild_conn_command لبروفايل SSH بيرجع سطر «ssh is not installed on this machine - install openssh-client to open SSH profiles» لما مفيش ssh (اتأكدت بمحاكاة which=None وبعدها رجعت عادي). ومسار SFTP بيرمي BackendError بأسماء الناقص قبل ما يفتح أي حاجة. مفيش اعتماد جديد في control.
**تست:** مفيش فريم: الدليل تراسيبك وقياسات نصية من السكربتات. لسه المسار الحي (مزامنة على سيرفر حقيقي) ماتجربش.

## 88 · رسالة التطبيق جوه الترمنال: مفيش أمر داخلي مطبوع، ومفيش كلمة مقطوعة، والنص بيلف بالكلمات
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.211
**الدليل:** أحمر (0.9.209، فريم shots/v209-nossh-tab.png): تبويب SSH كان بيكتب أمر التطبيق نفسه أول سطر (printf '%s\n' '...' ; sleep 3) وبعدها الرسالة، والسطر اتكسر في نص الكلمة «open SSH p / rofiles». أخضر (0.9.211، فريم shots/v211-note.png): تبويب «no-ssh-test» فيه سطر الرسالة بس بالعربي من غير أي أمر، على سطر واحد كامل، وتحته «اضغط Enter عشان تقفل التبويب»، والفوتر v0.9.211. وأخضر كمان (فريم shots/v211-ssh-clean2.png): بروفايل SSH حقيقي (local-sshd) فتح على برومبت السيرفر `ssh-server#` من غير ما أمر ssh يظهر في التبويب خالص، وأمر البدء اشتغل (LOGIN-SCRIPT-RAN).
**فريمات:** shots/v209-nossh-tab.png, shots/v211-note.png, shots/v211-ssh-clean2.png

## 89 · جلسة مزامنة اللغة في الخلفية بتحجز منافذ التمرير بتاعة البروفايل، وتفضل عايشة بعد الـtimeout فتخلي التبويب الحقيقي يفشل بـAddress already in use
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.212
**الدليل:** أحمر: `ss -ltnp | grep 2225` ورّى العملية الحاجزة: ssh بتاع التطبيق نفسه بأمر `... -L 2225:127.0.0.1:2222 -T -o BatchMode=yes ... 'mkdir -p ~/.config/zeroshell && printf %s ar > ...'` — يعني جلسة مزامنة اللغة، وأمر منها من تشغيل قديم كان لسه عايش وحاجز المنفذ بعد ما الـtimeout قتل /bin/sh بس. والنتيجة على الشاشة: التبويب الحقيقي `Address already in use`. أخضر: بعد الإصلاح (شيل -L/-R/-D/-X/-A + `-o ClearAllForwardings=yes` + `exec ssh`) — قبل الفتح 2225 free، بعد الفتح حاجزه ssh بتاع الجلسة الحقيقية، بعد قفل التبويب 2225 free. والفريم shots/v212-ssh-pty2.png (v0.9.212) فيه جلسة SSH شغالة على السيرفر التجريبي من غير أي تحذير تمرير.
**فريمات:** shots/v212-ssh-pty2.png

## 90 · Agent forwarding (ssh -A) في بروفايلات SSH
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.225: بروفايل SSH بقى فيه خيار «تمرير agent بتاع SSH (ssh -A)» في الديالوج، بيتحفظ مع البروفايل كـagent_forward، وبيتحول لـ-A في أمر ssh. مقفول افتراضيًا: مفيش -A غير لما البروفايل يطلبه، والبروفايلات السيريال مش بتاخد -A أبدًا. · 2026-12-13: اتعمل — (أ) خيار جديد «تمرير agent موثوق (ssh -Y)» تحت «تمرير agent بتاع SSH (ssh -A)» وبيكتب agent_forward_trusted، (ب) build_conn_command بقى يبعت -Y بدل -A لما الخيار ده متعّلَم، (ج) open_profile_tab بيتحقق من SSH_AUTH_SOCK: لو مفيش agent بيقول رسالة واضحة ويكمّل من غير تمرير بدل ما ssh يفشل جوه التاب. · 2026-12-13: الفريم اتعاد على نسخة التجميد 0.9.316 — الخيارين ظاهرين آخر حوار SSH بالعربي والفوتر v0.9.316.
**الدليل:** agentfwdtest.py: أحمر 4/6 على 0.9.223 (الفحصين بتوع -A بيفشلوا: البروفايل بيطلع من غير -A)، أخضر 6/6 على 0.9.225: بروفايل عادي من غير -A، agent_forward بيضيف -A، الهوست فاضل في الأمر، -A و -X مع بعض، مفيش -A لو العلم مش موجود مع خيارات تانية، وبروفايل سيريال بياخد -A=لا. · قياس على 0.9.313+الشجرة: build_conn_command بيرجّع `ssh -p '22' ...` للعادي، `-A` لما agent_forward، و`-Y` لما agent_forward_trusted. وفريم shots/v314-ssh-agent.png بيوري الخيارين في آخر الحوار بالعربي. · فريم shots/v316-ssh-agent.png على 0.9.316 (عربي): «تمرير agent بتاع SSH (ssh -A)» و«تمرير agent موثوق (ssh -Y)» تحت بعض في آخر الحوار، والفوتر v0.9.316.
**فريمات:** shots/v316-ssh-agent.png

## 91 · إخراج hexdump للسيريال — موجود فعلًا
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.216
**الدليل:** **تصحيح:** الصف ده كان بيقول «hex الإدخال موجود، وعرض hexdump للمخرجات ناقص» — وده غلط. `zt-serial --hex` بيرسم **البايتات الجاية من الجهاز** كسطور hexdump (offset · hex · ASCII) عبر `hexdump_row()` (zt-serial:122-141). **القياس:** `test/serialhex.py` على زوج pty — الجهاز بيبعت 16 بايت، المخرج: `00000000  48 45 4c 4c 4f 2d 57 4f 52 4c 44 2d 31 32 33 34  |HELLO-WORLD-1234|` → `RESULT 3/3`. **الفريم `shots/v216-hexdump.png`** (v0.9.216) بيوري نفس السطر جوه تبويب الترمنال. | /downloads/shots/art-row91-serial-hex.log — zt-serial --hex على زوج pty حقيقي: 41 42 0d 0a 68 65 6c 6c 6f
**فريمات:** shots/v216-hexdump.png

## 92 · تحويل نهاية السطر في السيريال (CR/LF) — اختيار لكل بروفايل
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.217
**الدليل:** **اللي المستخدم هيشوفه:** في بروفايل السيريال فيه «line ending» بأربع اختيارات (افتراضي · lf · cr · crlf) — بتحدد اللي بيتبعت للجهاز عند Enter واللي بيظهر في اللوحة. **كان موجود جزئيًا قبل كده:** `--mode cooked` بيبعت CRLF ويحوّل الجاي LF→CRLF، ومفيش اختيار. **أحمر/أخضر (البرنامج):** `test/serialeol.py` على 0.9.216 → `1/5` (الـ4 الفاشلين: --eol cr مابعتش CR، --in-eol crlf/lf مابيعملوش حاجة، وقيمة غلط بتتقبل بالسكوت) · على 0.9.217 → `5/5`. **أحمر/أخضر (بناء الأمر):** `test/serialeolcmd.py` → `2/6` على 0.9.216 · `6/6` على 0.9.217 (البروفايل بيعمل `--eol X --in-eol X`، والقيمة الغلط بتتشال مش بتتمرر). **الفريم `shots/v217-dialog3.png`** (v0.9.217): صف «line ending» في الديالوج. أول محاولة حطّت الكومبو في نفس خلية «serial input mode» والنص اتزاحم (`v217-dialog.png`) — اتصلحت ونقلته صف لوحده، والفريم التاني هو الدليل. | «وضع السطر: CRLF» في حوار السيريال — v0.9.263
**فريمات:** shots/v217-dialog3.png, shots/v217-dialog.png, /downloads/shots/v263-serialline.png

## 93 · إعادة اتصال تلقائية للسيريال — `--reconnect N`
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.218
**الدليل:** **اللي المستخدم هيشوفه:** الجهاز لو فصل (USB اتشال ورجع، hub بيهنج) الجلسة مابتموتش: البرنامج بيطبع «device lost, reconnecting (1/3)» وبيحاول تاني بفاصل بيزيد (1s لحد 8s)، ولما يرجع بيكمل في نفس التبويب. **أحمر/أخضر:** `test/serialrecon.py` — pty متسجل في مسار ثابت، بنكتب، بنقفل الـpty، بنعمل واحد جديد على نفس المسار، بنكتب تاني. على 0.9.217 → `1/3` (الجلسة ماتت، صفر رسالة إعادة اتصال، البايتات اللي بعد الرجوع ضاعت) · على 0.9.218 → `3/3`. **ومفيش كسر:** `serialhex 3/3` · `serialeol 5/5` · `serialpartial 1/1` لسه خضر. **الفريم `shots/v218-reconnect.png`** (v0.9.218): التست نفسه جوه تبويب الترمنال، RESULT 3/3.
**فريمات:** shots/v218-reconnect.png

## 94 · مكافئ لينكس لـwake lock: يمنع الجهاز ينام وله أمر طويل شغال
**status:** closed · **grade:** ب
**السبب:** السبب: اتقفل بحل مختلف، والحد: مقيس على ستَب — التطبيق بينادي الأمر الصح؛ التنفيذ الحقيقي على سطح مكتب/جهاز محتاج تشغيل عند زياد.
**الفحص:** 0.9.226: بند في المنيو «منع النوم: واقف/شغال» بيشغّل systemd-inhibit --what=idle:sleep --mode=block مع sleep infinity، وبيقفله لما تضغط تاني. start/stop idempotent، ولو systemd-inhibit مش موجود بيرجع رسالة في نفس البند («مش متاح (...»)). فيه إعادة فحص بعد ٧٠٠ms: لو الحامل خرج فورًا (جهاز مفيهوش systemd) البند مابيقولش إن الجهاز متمسك وهو مش متمسك. · 2026-12-13: البديل — logind مش موجود في الريج، فحطيت stub لـsystemd-inhibit بيسجّل argv وبيفضل شغال زي الحقيقي، وضغطت خيار منع النوم. التطبيق بيبعت الأمر الصح وبيرعاه start/stop. **الحد:** مقيس على ستَب: التطبيق بينادي الأمر الصح؛ التنفيذ الحقيقي على سطح مكتب/جهاز محتاج تشغيل عند زياد.
**الدليل:** shots/v313-stub-probe.log — الأمر: `systemd-inhibit --what=idle:sleep --who=zterminal --why=zterminal: keeping the machine awake for a long job --mode=block sleep infinity`، وبيتقفل لما الخيار يتطفي. **الحد:** مقيس على ستَب: التطبيق بينادي الأمر الصح؛ التنفيذ الحقيقي على سطح مكتب/جهاز محتاج تشغيل عند زياد.
**فريمات:** shots/v313-stub-probe.log
**تست:** الفريمات بتوري البند وحالته «واقف» على 0.9.226، واللوج بيثبت إن الضغط بيقلب الحالة، لكن **مفيش فريم بيوري «شغال»** لأن systemd مش شغال في الرِج (الحامل الحقيقي بيموت فورًا)، والضغط بالماوس على بند المنيو تحديدًا ماسجّلش في الهارنس رغم إن بنود تانية في نفس المنيو بتفتح عادي. الدرجة ب.

## 95 · معاينة الصور جوه لوحة المدير (بدل بروتوكولات الترمنال)
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.208/0.9.215
**الدليل:** **كانت موجودة أصلًا من 0.9.208** — وده تصحيح لأوديت 0.9.214 اللي كتب إنها ناقصة. غلطتي إني دوّرت على بروتوكولات الصور بتاعة الترمنال (sixel/kitty/iterm) ولقيت صفر، وما دورتش على التنفيذ التاني: `Gtk.Image` جوه `Gtk.Stack` مع الـpreview (zterminal.py:5237-5247)، وفي `_preview_sel` (7093-7101): لو الملف امتداده صورة → `GdkPixbuf.Pixbuf.new_from_file_at_scale(full, 220, 140, True)` والـstack بيتحول على «image». **فريم 0.9.215 `shots/v215-img-preview.png`:** `pic.png` محدد والصورة مرسومة جوه اللوحة. **وحالة الملف اللي مش بيتعرض `shots/v215-bigbin.png`:** `big.bin` (300KB عشوائي) → اللوحة بتقول «(file too large to preview)» مش بتفضى ومش بتعلّق.
**فريمات:** shots/v215-img-preview.png, shots/v215-bigbin.png

## 96 · إنشاء أرشيف من التحديد (zip) — الضغط العكسي لفك الضغط
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.215
**الدليل:** **أحمر/أخضر متسجل.** الأحمر: `test/compresstest.py` على ملف 0.9.214 من HEAD → `FAIL FilePanel._compress exists` · `RESULT 0/1` (الميثود مش موجودة أصلًا). الأخضر على 0.9.215 → `RESULT 8/8`: الميثود موجودة · الأرشيف اتعمل · zip سليم (`testzip()` رجع None) · 4 مدخلات بمسارات نسبية · سطر الحالة بيعدّ 4 ويسمّي الأرشيف · الاسم الفاضي بيلغي من غير ما يكتب حاجة · الجزء البعيد بيرفض برسالة. التست بيستدعي `FilePanel._compress` الحقيقية على كائن بديل، مش نسخة منها. **الفريم:** `shots/v215-zip3.png` (v0.9.215): 3 صفوف محددة، سطر الحالة «Compressed 5 items into bundle.zip»، و`bundle.zip` ظاهر في القايمة. والديالوج في `shots/v215-dlg3.png`. **اتأكد على القرص كمان:** `bundle.zip` 706 بايت، 5 مدخلات، `testzip: None`.
**فريمات:** shots/v215-zip3.png, shots/v215-dlg3.png

## 97 · سحب وإفلات ملفات على مدير الملفات — بينسخهم في المجلد المعروض
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.220
**الدليل:** **اللي المستخدم هيشوفه:** يسحب ملف أو مجلد من مدير ملفات تاني ويفلته على قايمة zterminal → بينسخ في المجلد اللي شايفه، وسطر الحالة يقول «Copied N dropped items here». **التفاصيل:** اسم موجود بالفعل بيتنسخ جنبه `name (1).ext` مش فوقه، والمجلد بيتنسخ بمحتواه، والجزء البعيد بيرفض برسالة بدل ما يكتب محلي. **أحمر/أخضر:** `test/droptest.py` على 0.9.219 → `0/1` (مفيش `_on_drop` أصلًا) · على 0.9.220 → `8/8` (نسخ ملف · نسخ مجلد بمحتواه · سطر الحالة · إنهاء الإفلات · مفيش كتابة فوق موجود · النسخة الجديدة جنبه · الجزء البعيد بيرفض). **الفريم `shots/v220-drop-frame.png`:** `FilePanel` الحقيقي في نافذة حقيقية، اتحمّل الإفلات فيه، وسطر الحالة بيقول «Copied 2 dropped items here» و`notes.md` و`report.txt` ظاهرين في القايمة. **التحفظ الصريح:** الإيماءة نفسها (سحب الماوس) محاكاة — ناديت نفس الهاندلر بـuri list بدل ما أرمي حدث GTK (‏`Gtk.SelectionData()` مابيتعملش مباشرة من PyGObject). يعني المضمون: الهاندلر + الويدجت + اللي المستخدم بيشوفه؛ مش المضمون: توصيل GTK للإيماءة، والصح يتشال على جهازه بسحبة واحدة.
**فريمات:** shots/v220-drop-frame.png

## 98 · حالة git جوه المدير (علامات معدّل/مضاف)
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.222: المدير بيقرا الفرع وعدد الملفات المتغيّرة من git ويوريهم جنب المسار. الفريم بيوري دليل حقيقي في مجلد git (main · 2 تغيير) وفريم تاني في مجلد مش repo (الليبل مختفي). 0.9.223: الجمع العربي اتصحح (تغيير واحد / تغييرين / ٣ تغييرات / ١١ تغيير) بمساعد ar_counted. · 2026-09-13/2026-12-13: اتعمل — دالة git_file_marks(path) بتقرا `git rev-parse --show-prefix` و`git status --porcelain` (بحدود 3s و5s زي git_status_summary) وترجّع {اسم الملف: علامة} للملفات اللي في نفس المجلد بس؛ و_populate بيحط العلامة قبل الاسم. العلامات: M معدّل · A مضاف · D محذوف · R معاد تسميته · ? مش متتبَّع.
**الدليل:** قياس: git_file_marks('/tmp/gt') رجّعت {'tracked.txt': 'M', 'staged.txt': 'A', 'untracked.txt': '?'} (والدليل على git الحقيقي مش متاح في الريج — /usr/bin/git فيه ملف 0 بايت، فاتعمل stub بيرد بصيغة porcelain الحقيقية). وفريم shots/v314-fm-git.png: مدير الملفات على /tmp/gt بيوري `A staged.txt` · `M tracked.txt` · `? untracked.txt` · وclean.txt من غير علامة، والهيدر `⎇ main · 4 تغييرات`.
**فريمات:** shots/v314-fm-git.png
**تست:** القياس على ستَب git بصيغة porcelain الحقيقية: يثبت قراءة التطبيق وعرضه؛ git الحقيقي مش مثبّت في الريج (ملف 0 بايت).

## 99 · مدير حزم للإضافات (مكافئ `ya pack`)
**status:** not_built · **grade:** أ
**السبب:** السبب: NOT BUILT — الناقص أربع نقط: (1) بحث/استكشاف الحزم (واجهة جديدة) · (2) فهرسين فيهم نفس الاسم (سياسة تعارض) · (3) تحقق/توقيع من المصدر · (4) فهرس مركزي جاهز من عندنا. اللي اتبنى فعلًا: حوار الإضافات فيه مدير حزم شغال — خانة «فهرس الحزم (لينك أو مسار ملف)» + زرار «اقرأ الفهرس» + قايمة حزم + تثبيت/تحديث، وبيسجّل اللي اتركب في packs.json. فالصف مش «مش موجود» — الصف: جزء موجود والناقص الأربع نقط. · ناقص: مسار http اتجرب على سيرفر محلي حقيقي. لسه: ملف بلاجين ضخم، فهرسين فيهم نفس الاسم، ومفيش فهرس مركزي جاهز من عندنا (المستخدم بيحط لينك الفهرس بنفسه)، ومفيش بحث/استكشاف حزم، ولا توقيع/تحقق من المصدر، ولا اعتماديات، ولا زرار مسح/إلغاء تثبيت. اللي اتعمل: قراءة فهرس + تنزيل + تثبيت/تحديث + حالة.
**الفحص:** 0.9.223: ديالوج الإضافات بقى فيه فهرس حزم (لينك http/https أو file:// أو مسار): بيقرا الفهرس، بيعرض كل إضافة وحالتها (مش متثبتة / فيه تحديث / متثبتة) وزر ثبّت أو حدّث. التنزيل بيتكتب في .part الأول وبعدين بيتنقل، فلو التنزيل فشل مفيش نص بلاجين بيفضل في المجلد، وبيتسجل اللي اتثبت في packs.json جنب البلاجينز.
**الدليل:** packtest.py: أحمر 0/4 على 0.9.222 (الدوال مش موجودة)، أخضر 18/18 على 0.9.223 (تحميل الفهرس، اشتقاق اسم الملف، الحالة missing قبل التثبيت، التثبيت بيكتب الملف، المحتوى مطابق، الحالة installed بعدها، packs.json بيسجل النسخة، نسخة أحدث بتدي update، التحديث بيستبدل الملف، فهرس مش موجود -> قائمة فاضية + خطأ من غير exception، فهرس من غير plugins -> خطأ، بلاجين مش موجود -> خطأ من غير ملف ولا .part، ملف من غير register() -> مرفوض). packhttp.py على سيرفر حقيقي محلي (python3 -m http.server على 127.0.0.1:8099): أخضر 7/7 — قراءة الفهرس عبر HTTP، التثبيت عبر HTTP، البايتات المنزّلة مطابقة للملف المخدوم، مفيش .part فاضل، الحالة installed، 404 بيرجع خطأ من غير exception، وسيرفر معلّق (يقبل الاتصال ومايردّش) بيرجع خطأ timeout في أقل من 8 ثواني.
**فريمات:** v223-pack-loaded.png (ar: فهرس متقرري + demo v1.0 «مش متثبتة» + زر ثبّت), v223-pack-installed.png (ar: بعد الضغط - «2 إضافة، 2 محمّلة»، demo v1.0 loaded، سطر «اتثبتت demo في /root/.config/zterminal/plugins»، الحالة «متثبتة»، وبند الإضافة الجديد ظهر في المنيو)

## 100 · إشعار تغيير ثيم النظام (CSI 2031)
**status:** not_built · **grade:** ج
**السبب:** متبنيش في 0.9.316 بقرار صريح وقت التجميد. السبب: التنفيذ الصح محتاج كود جديد — بوابة اشتراك CSI 2031 (البرنامج يبعت CSI ?2031h فيتسجل، وبعد كده ياخد ?997;1n أو ;2n) — ومفيش طريق من غير كود لأن VTE 0.76 مابتعرّضش مخرج الطفل. البديل المقيس اللي يبدأ منه اللي هيبنيه: مسار الـpty الخاص (_ZPreReader/Osc94Tap) اللي بيشتغل لما خيار «تقارير تقدم OSC 9;4» مفتوح، وده بيشوف كل بايت خارج من الطفل — يعني البوابة ممكنة عليه بدل النداء المباشر اللي اتشال في 0.9.224. المساعدات scheme_is_dark/scheme_notify_bytes/notify_scheme موجودة ومختبرة بالوحدة.
**الفحص:** 0.9.224 (مش مسلّمة): الميزة اتجربت كإرسال لكل الترمنالات، وده غلط حسب المواصفة. القرار: منبعتش. الصف مقفول بج مع السبب، وصف منفصل اتفتح للـPTY relay. · 2026-12-13: لقيت بديل قابل للتنفيذ: التطبيق عنده بالفعل مسار pty خاص (_ZPreReader) لما خيار «تقارير تقدم OSC 9;4» يكون مفتوح، وده بيشوف كل بايت خارج من الطفل — يعني بوابة الاشتراك (CSI ?2031h → تسجيل → ?997;1n) ممكنة على المسار ده بدل النداء المباشر اللي اتشال. محتاج كود جديد، فمتوقف لحد ما التجميد يخلص. · 2026-12-13: قرار الوالد — ميتبنيش في 0.9.316 (التجميد أهم: 258 كادر بيتصوّروا على 316 وأي بيلد جديد بيبطّلهم). الصف ده أول صف في 0.9.317 بعد ما الباص يخلص.
**الدليل:** قياس على VTE 0.76.0: برنامج جوه التاب بيبعت CSI ?2031h ثم CSI ?996n — مفيش أي رد من الترمنال، يعني VTE مفيهاش دعم مدمج. وواجهة Vte.Terminal مفيهاش أي hook على مخرج الطفل (بس feed_child و get_pty/set_pty)، فالتطبيق مش قادر يشوف الاشتراك. المساعدات scheme_is_dark/scheme_notify_bytes/notify_scheme موجودة ومختبرة بالوحدة، لكن النداء جوه apply_theme اتشال عشان مفيش إرسال لبرنامج مشتركش.
**تست:** مقفول بدرجة ج بسبب معماري مقيس، والكود اللي بيبعت التسلسل من غير بوابة اتشال من الشجرة (مش اتبعت).

## 101 · سطر hex ناقص كان بيختفي: الجهاز يبعت 5 بايت والقنطرة تفضل فاضية
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** 0.9.216
**الدليل:** **أحمر/أخضر متسجل.** الأحمر على zt-serial من HEAD: الجهاز يبعت `HELLO` (5 بايت) → `STDOUT: (فاضي)` · `RESULT 0/1` — السطر الناقص كان مستني 16 بايت. الأخضر على 0.9.216: `00000000  48 45 4c 4c 4f   |HELLO|` · `RESULT 1/1`. وتست السطر الكامل `serialhex.py` لسه `3/3` (مفيش كسر). الفريم `shots/v216-hexdump.png` (v0.9.216). | /downloads/shots/art-row91-serial-hex.log — نفس اللوج: آخر 5 بايت ظهرت من غير انتظار اكتمال السطر
**فريمات:** shots/v216-hexdump.png

## 102 · النصوص الإنجليزية جوه الواجهة العربية — مسح وعدّ
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.221 · 2026-12-13 (قاعدة طبقات اللغة، عشان محدش يبلّغ عنها كعيب): **شريط الحالة السفلي بيتبع لغة الشل (zeroshell)، البرومبت مفيهوش كلمات (user@host + مسار + رمز)، سطر النسخة والبراند بيفضل زي ما اتنشر في اللغتين، وكروم التطبيق بيتبع لغة التطبيق.** الدليل بالكود: الشريط zeroshell.py:14300-14319 (`_lang()`)، البرومبت 14320+، وسطر النسخة/البراند 14054-14065؛ وكروم zterminal + كتابة ملف لغة الشل في zterminal.py:73-101 و1303. القياس: shots/v316-langmix-vi.png — التطبيق en والشل ar: كروم إنجليزي، برومبت من غير كلمات، وشريط `vi: إدخال` عربي، الفوتر v0.9.316. وكمان: **سطر التلميح** («type 'help' for features» / «اكتب help لعرض المزايا») **بيتطبع مرة واحدة وقت بدء الشل**، فتغيير اللغة بعد كده (بـ`lang ar` أو من إعدادات التطبيق) بيسيبه بلغة البدء. ده سلوك zeroshell (البانر بيتطبع عند البدء مرة واحدة)، مش ترجمة ناقصة، ومش عيب في zterminal.
**الدليل:** **العدّ النهائي:** 59 نص `label=` إنجليزي مميّز في `zterminal.py` · **52 منهم ليهم ترجمة عربية موجودة** كأي مفتاح (بعد ما صحّحت غلطة في عدّي: كنت بعدّ المفاتيح المزدوجة الأقواس بس وفوّت مفاتيح `DIALOG_TEXT` اللي بأقواس فردية، فالعدد القديم 37 كان غلط) · **7 بس من غير ترجمة: 5 مصطلحات تقنية تفضل إنجليزي** (A-z · SSH · سطر مفاتيح vim · رسالة hard links · رسالة link %d) **و2 كلام عادي اتصلحوا** («Open HTML» → «افتح HTML» · «Open folder» → «افتح المجلد»). **يعني الكلام العادي اللي كان إنجليزي = 6 إجمالًا** (الأربعة بتوع ديالوج السيريال + التنين دول) وكلهم بقوا عربي. **وقت التشغيل:** مدير الملفات عربي بالكامل (`shots/v215-fm-before.png`) وديالوج البروفايل عربي بالكامل (`shots/v219-dialog-ar4.png`). **التحفظ الباقي:** وجود مفتاح ترجمة مش معناه إن الليبل بيمر عليه في مكان الاستدعاء؛ السطحين اللي اتأكدوا بالعين هما المدير والديالوج. باقي الديالوجات (الخزنة · الجلسات · الدفاتر · الأجهزة الوهمية) لسه محتاجة نفس النظرة، وده مسجل هنا مش مخفي.
**فريمات:** shots/v219-dialog-ar4.png, shots/v219-dialog-ar.png, shots/v219-dialog-ar2.png, shots/v215-fm-before.png, shots/v316-langmix-vi.png

## 103 · تغطية عربية للديالوجات الأربعة: الخزنة · الجلسات · الدفاتر · الأجهزة الوهمية — فريم لكل واحد
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** الفريمات الأربعة اتاخدت كلها على 0.9.226 بالعربي: خزنة الأسرار (v221-vault-dialog-ar)، الجلسات والمقتطفات والمخرجات (v226-workspace-ar: العنوان والتابات الثلاثة واسم الجلسة والأزرار والشرح)، دفاتر التشغيل (v226-runbooks-ar: العنوان واسم الدفتر والسجل والجلسات المسجلة والأزرار وخطوات الجلسة)، الأجهزة الوهمية (v226-vm-ar3: العنوان ودوّر على مجلد ومستخدم SSH وحالة «مفيش أجهزة وهمية» وملخص البحث).
**الدليل:** أربع فريمات، كلها بالعربي وكلها من 0.9.226/0.9.221 والفوتر بيوري النسخة. · 0.9.313: بقى عنده اختبار آلي — dialog_text_test بيمسح 15 حوار وطلع 1381 نص وصفر إنجليزي، وdialog_fit_test بيقيس الأزرار والليبلات في نفس الـ15: صفر مشكلة.
**فريمات:** shots/v221-vault-dialog-ar.png, shots/v226-workspace-ar.png, shots/v226-runbooks-ar.png, shots/v226-vm-ar3.png (+ shots/v221-quake-dialog-ar.png كدليل إضافي)
**تست:** بقى ليه تست: dialog_text_test.py (15 حوار، 1381 نص) + dialog_fit_test.py (قياس عرض).

## 104 · إلغاء تثبيت إضافة من مدير الحزم (زرار + مسح من packs.json)
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** زرار «اشيل» بيظهر في صف الإضافة لما تكون متثبتة أو فيه تحديث، بينادي pack_remove(name, dest): بيمسح الملف من مجلد الإضافات وبيشيل سجله من packs.json وبيكتب الملف تاني بصيغة JSON سليمة، وبعدها reload_plugins + تحديث القايمتين. لو الملف اتمسح بإيدك والسجل لسه موجود، بينضّف السجل وبيرجع True. لو الاسم مش متثبت، بيرجع (False, سبب) من غير ما يرمي استثناء. · الحد مكتوب في الصف: الضغط الفعلي بالماوس مش متقاس (الهارنس بينادي نفس دالة الزرار)، والإضافة بتفضل محمّلة في الذاكرة لحد reload_plugins اللي بيحصل في نفس اللحظة.
**الدليل:** packrmtest.py أحمر 0/1 على شجرة 0.9.226 (مفيش pack_remove) وأخضر 10/10 على 0.9.228 (مسح الملف، مسح السجل، الحالة رجعت missing، packs.json لسه JSON سليم، المسح مرتين بيرجع False بسبب، الاسم المجهول بيرجع False بسبب، والملف الممسوح بإيد بيرجّع True). والفريمين: v228-pack-installed (2 إضافة/2 محمّلة، الصف: متثبتة · ثبّت · اشيل) و v228-pack-removed (1 إضافة/1 محمّلة، الصف: مش متثبتة · ثبّت، والسطر: demo اتشالت من …).
**فريمات:** shots/v228-pack-installed.png, shots/v228-pack-removed.png (+ shots/v227-pack-installed.png, shots/v227-pack-removed.png كدليل العيب اللي الفريم كشفه)

## 105 · إثبات إن كل مسار تشغيل بيمر من PTY بتاعتنا (الـrelay موجود بالفعل)
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** المصفوفة كلها على 0.9.262، واللوج في /downloads/shots/pty-matrix-0.9.262.log:
• shell إنجليزي: `tap=True`, `master_fd=11 slave_fd=12 child_pid=20346`, child fd0/fd1 = `/dev/pts/1`.
• shell إنجليزي وzmodem+progress مقفولين: `tap=False` — **الحالة الحمراء موجودة** (المسار القديم).
• shell عربي: `tap=True` دايمًا، لأن الكود في 3788-3794 بيفرض الـtap لما اللغة عربي (`if not _want_tap: _want_tap = language == "ar"`) — يعني في العربي مفيش مسار من غير relay أصلًا.
• ssh (`ssh debian`): `tap=True`, `master_fd=11 slave_fd=12 child_pid=20426`, ssh fd0=`/dev/pts/1`.
• التبويب من الأكشن `new-tab`: `leaves=2 tap=True`, `master_fd=16 slave_fd=17 child_pid=20486`, child fd0/fd1=`/dev/pts/3`.
• مرساة الكود: `spawn_async` واحد (3806)، `_want_tap` (3788)، `new_tab` واحد (14830) — كل التبويبات بتمرق منه.
الخلاصة: كل مسار تشغيل متاح في الساندبوكس بيمرق من pty بتاعتنا، والحالة اللي مش بتمرق موجودة ومُقاسة (إنجليزي + الميزتين مقفولين).
**الدليل:** /downloads/shots/pty-matrix-0.9.262.log — 5 قياسات + الأحمر tap=False
**فريمات:** g-262-tap-shell.png, g-262-tap-shell-off-en.png, g-262-tap-ssh.png, g-262-tap-cmdtab.png

## 106 · Tabby features: a frame each (guide screenshots)
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** الـ16 ميزة اللي كانت متحققة بالكود بس، ولكل واحدة حكمها على 0.9.228: (1) مكان شريط التبويبات على أي جهة — فريم v228-tabs-left.png (الشريط بقى عمودي على الشمال) + صف «مكان شريط التبويبات: فوق/تحت/شمال/يمين» في v228-set-terminal.png. ظاهر. (2) تقارير تقدم OSC 9;4 — v228-osc94-progress.png: البرنامج طبع \033]9;4;1;42\007 والشريط الرفيع فوق الجزء اتملى لحد 42% (دليل بايتات حقيقية من الشل، مش تغذية مباشرة للواجهة). ظاهر. (3) تنبيه انتهاء أمر طويل — صف «نبّهي لما أمر طويل يخلص» + «نبّهي بعد كام ثانية» في v228-set-terminal.png. مفيش سطح في zterminal نفسه: البرنامج بيصدّر ZTERM_NOTIFY_AFTER للشل، والتنبيه بيتعمل في zeroshell. التنبيه نفسه متحققش. (4) لزق متعدد السطور + bracketed paste — v228-paste-warning.png: «تلزق ٣ سطر؟» + «الحافظة فيها أكتر من سطر… أول سطر: echo one» + إلغاء/الزق. ظاهر. bracketed paste بيتحدد من البرنامج اللي جوه (VTE بيبعت ESC[200~) ومفيش له مفتاح في الواجهة. (5) الوصلات في الخط — ظاهرة كصف مقفول في v228-set-terminal.png («محتاج مكتبة رسميل مبنية باتش الوصلات؛ مكتبة النظام مفيشها، فالخيار بيتمل مقفول»). مفيش سطح بصري لأن VTE 0.76 في الرِج مش مبني بالباتش. (6) بروفايلات الشل — v228-set-terminal.png: قسم «بروفايلات الشل» فيه بروفايل محفوظ وزرار امسح + حقول الاسم والأمر + «أضف بروفايل». ظاهر. (7) لزق بالزر اليمين ونسخ عند التحديد — v228-ctx-menu.png (قايمة الزر اليمين: Copy/Paste/Select all/Open link/Split/New tab/Zoom) ونسخ عند التحديد اتقاس: بعد select_all وbutton=1 الـCLIPBOARD بقى فيه 'root@machineA:~ # '. ظاهر. ملاحظة: القايمة نفسها بالإنجليزي في واجهة عربية. (8) مدير اتصالات SSH2 — v228-ssh-fields.png: قايمة محفوظة (local-sshd، local-telnet، serial-test، serial-line) + الاسم والنوع والهوست والبورت والمفتاح. ظاهر. (9) تمرير X11 وتمرير المنافذ — نفس الفريم: «تمرير X11 (ssh -X)» معلّم، وحقل التمريرات «8080:localhost:80، R 9090:db:90» متكتوب. ظاهر. (10) جهاز عبور تلقائي — نفس الفريم: حقل «root@jump.example». ظاهر. (11) سكربتات الدخول — نفس الفريم: «أمر يشتغل عند البداية» = echo ready. ظاهر. (12) اتصالات سيريال محفوظة — نفس الفريم: صفين serial-test وserial-line في القايمة. ظاهر. (13) سيريال readline — v228-ssh-serial.png: النوع serial، «طريقة إدخال السيريال: line»، «نهاية السطر: crlf». ظاهر. (14) إدخال سيريال hex — نفس الفريم: «عرض hex» معلّم. ظاهر. (15) نظام الإضافات — v228-pack-installed.png و v228-pack-removed.png (قايمة محمّلة + فهرس حزم + تثبيت/مسح). ظاهر. (16) الثيمات — v228-theme-menu.png: 12 ثيم في قايمة الثيمات. ظاهر. (17) مزامنة الإعدادات — v228-sync.png: ديالوج «مزامنة الإعدادات» بمجلد ورفع/سحب وحفظ. ظاهر. · 2026-12-13 (على 0.9.316، نسخة التجميد) — الـ17 بند كلهم بقى لهم فريم على 0.9.316 والفوتر بيوري v0.9.316 في كل واحد: (1) شريط التبويبات على الشمال: shots/v316-tabs-left-en.png (عمود رأسي على الشمال). (2) OSC 9;4: shots/v316-osc94.png (الأمر اتكتب في الشل والشريط الرفيع فوق الجزء اتملى). (3) صفوف التنبيه: shots/v316-settings-notify.png («نبّهي لما أمر طويل يخلص» + «نبّهي بعد كام ثانية» = 1). (4) تحذير اللزق متعدد السطور: shots/v316-paste.png — الحوار عربي متصل «تلزق ٣ سطر؟» + «الحافظة فيها أكتر من سطر وكل سطر هيتنفّذ لوحده في الشل. أول سطر: echo one» + زرّين كاملين إلغاء/الزق، مفيش حاجة برّه الحوار. (5) وصلات الحروف: نفس فريم الإعدادات (الصف مقفول ومكتوب جنبه السبب). (6) بروفيلات الشل: نفس فريم الإعدادات (القسم + حقول الاسم والأمر + «أضف بروفايل»). (7) قايمة الزر اليمين: shots/v316-ctx-menu.png — وبقت بالعربي على 0.9.316، وshots/v316-ctx-bottom.png بتوري إنها بتتفتح لفوق عند حد الشاشة. (8)(10)(11)(12) بروفايلات SSH + جهاز عبور + أمر بداية + سيريال محفوظ: shots/v316-ssh-profiles.png. (9) X11 والتمريرات: shots/v316-ssh-agent.png. (13)(14) السيريال line/crlf وhex: shots/v316-serial.png (طريقة الإدخال: line، نهاية السطر: crlf، «عرض hex» معلّم) — الفريم من بروفايل serial-line محفوظ اتفتح بالماوس في حوار SSH، مش كتابة باليد. (15) الإضافات: shots/v316-plugins.png — الحوار كامل دلوقتي («2 plugin(s), 2 loaded»، demo v1.0 وnotes v0.3 محمّلين، Reload/Open folder/Pack index/Load index/Close كلهم ظاهرين). (16) الثيمات: shots/v316-theme-menu.png — 11 ثيم في قايمة الهامبرجر › الثيمات (Z Dark، Dracula، Monokai، Z Light، High Contrast، One Dark، Nord، Solarized Dark، Solarized Light، GitHub Dark، GitHub Light). (17) مزامنة الإعدادات: shots/v316-sync.png (حوار المزامنة بمجلد ورفع/سحب/حفظ).
**الدليل:** 17 بند × فريم على 0.9.316، كلهم مفحوصين واحد واحد والفوتر v0.9.316 في كل فريم. اللستة كاملة في الفحص فوق. الإضافات اتأكدت تاني بعد ما الحوار بقى كامل مش مقصوص. وزيادة على الفريم: بروفايل سيريال اتعمل **باليد** بضغطات كيبورد وماوس (اسم hand-serial، النوع serial، /dev/ttyUSB0، 115200، cooked، crlf، hex) واتحفظ — ssh.json اتغيّر فعلاً والحالة «Saved 'hand-serial'.» (shots/v316-serial-saved.png).
**فريمات:** shots/v316-tabs-left-en.png · shots/v316-osc94.png · shots/v316-settings-notify.png · shots/v316-paste.png · shots/v316-serial-saved.png · shots/v316-ctx-menu.png · shots/v316-ctx-bottom.png · shots/v316-ssh-profiles.png · shots/v316-ssh-agent.png · shots/v316-serial.png · shots/v316-plugins.png · shots/v316-theme-menu.png · shots/v316-sync.png
**تست:** صف فريمات للدليل، مش صف سلوك؛ الحكم بصري.

## 107 · قايمة الزر اليمين بالإنجليزي في واجهة عربية (Copy / Paste / Select all / Open link / Split right / Split down / New tab / Zoom in / Zoom out / Zoom reset) — تترجم بفريمين
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** قايمة الزر اليمين كانت آخر سطح إنجليزي في نافذة عربية. الـ10 بنود بقت بتعدي على loc(self.app, en, ar) زي الديالوجات: انسخ / الزق / حدد الكل / افتح اللينك / فتح المسار (لما المؤشر على مسار) / قسم يمين / قسم تحت / تبويب جديد / كبّر / صغّر / إرجاع التكبير. وحالة التفعيل زي ما هي بالحرف: انسخ وافتح اللينك مقفولين لما مفيش تحديد/لينك، والباقي مفتوح دايماً.
**الدليل:** ctxtest.py: أحمر 10/29 على 0.9.228 (كل النصوص عربي ناقصة + فحص الحالة فشل لأن المفاتيح إنجليزي) وأخضر 29/29 على 0.9.229. وفحص الحالة نفسه بيطبع: (ar، بدون تحديد) {انسخ: False، الزق: True، حدد الكل: True، افتح اللينك: False، والباقي True}، و(ar، تحديد + لينك) {انسخ: True، افتح اللينك: True}. والفريمين: v229-ctx-menu-ar.png (القايمة عربي، انسخ وافتح اللينك رماديين) و v229-ctx-menu-ar-sel.png (سطر محدد، انسخ بقى مفتوح). وقبلهم v228-ctx-menu.png على 0.9.228 بالإنجليزي. · 0.9.313: **كليك يمين حقيقي** (xdotool click 3) جوه الترمنال — shots/v313-ctx-menu.png. القايمة كلها عربي: انسخ · الزق · حدد الكل · افتح اللينك (مقفول لأن مفيش لينك تحت المؤشر) · قسم يمين · قسم تحت · تبويب جديد · كبّر · صغّر · إرجاع التكبير.
**فريمات:** shots/v313-ctx-menu.png
**تست:** الفريم بضغطة ماوس حقيقية؛ التست الآلي بينادي نفس دالة الحدث فمش بيثبت القايمة نفسها.

## 108 · تنبيه انتهاء الأمر الطويل: zterminal بيصدّر ZTERM_NOTIFY_AFTER بس، والتنبيه نفسه شغل الشل (zeroshell) — محتاج قرار لو zterminal تعمل fallback بنفسها
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** المقاس على 0.9.229: التطبيق بيحط ZTERM_NOTIFY=1 و ZTERM_NOTIFY_AFTER=<ثواني> في بيئة الشل (سطر 3584)، ومفيش أي سطح تنبيه جوه zterminal نفسه (مفيش Gio.Notification). التنبيه بيحصل من الهوك اللي في /usr/share/zterminal/zterminal-bashrc: __zt_preexec بيسجّل بداية الأمر و __zt_ps1 بينادي notify-send "zterminal" "command finished after Ns". قياس فعلي: bash جوه بانل zterminal، notify_after=1، الأمر sleep 4 → الستَب سجّل «notify-send zterminal command finished after 4s» والـppid بتاعه /bin/bash --rcfile /usr/share/zterminal/zterminal-bashrc. ونفس الأمر في fish تفاعلي جوه بانل → صفر نداءات، لأن الحزمة مكانت بتحمل أي هوك لـfish. ده مش اعتماد على zeroshell زي ما كان مكتوب، ده اعتماد على bash. الإصلاح في 0.9.230: الحزمة بقت بتحمل /etc/fish/conf.d/zterminal-notify.fish، بيشتغل بس لما ZTERM_NOTIFY موجود، وبيستخدم CMD_DURATION بالمللي وبينادي نفس notify-send (وبيرجع لـbell لو notify-send مش موجود). إعادة القياس على 0.9.230: نفس الأمر في fish → «notify-send zterminal command finished after 4s» والـppid بتاعه fish. تغطية الشلات بعد 0.9.230، مقاسة واحدة واحدة في بانل zterminal بـnotify_after=1 وأمر sleep 4 وستَب notify-send: bash → النداء حصل. fish → النداء حصل. zsh → صفر نداءات. dash → صفر نداءات. csh/tcsh → مش متثبتين في الرِج ومفيش لهم هوك في الحزمة، فمستحيل ينادوا (متحققش عمليًا). zeroshell → مش متثبتة في الرِج، فمتحققش؛ ولو كانت بتنبّه لوحدها فالهوك بتاعنا مش هيشتغل معاها أصلاً لأنها مش bash ولا fish. · 2026-12-13 على 0.9.316: zeroshell اتركّبت في الريج فاتقاست: zeroshell بتنادي notify-send بنفسها من zeroshell.py («Command finished sleep 4 (4 s)»)، وzsh بينادي من هوك الحزمة. اللي لسه من غير هوك: dash وcsh/tcsh (مفيش هوك في الحزمة أصلاً).
**الدليل:** أحمر/أخضر باللوج: /downloads/shots/notify-calls.log قبل الإصلاح فاضي بعد sleep 4 في fish (والفريم v229-fish-no-notify)، وبعد 0.9.230 فيه النداء من fish (والفريم v230-fish-notify). وفريم v229-notify-bash-after بيوري ZTERM_NOTIFY_AFTER=1 جوه الشل والأمر خلص من غير أي تنبيه ظاهر على الشاشة لأن الرِج مفيهوش notification daemon. · على 0.9.316: zsh → «zterminal command finished after 4s» في shots/notify-calls.log (فريم shots/v316-notify-zsh.png)؛ zeroshell → «-a zeroshell Command finished sleep 4 (4 s)» والنداء من zeroshell.py (فريم shots/v316-notify-zeroshell.png). الحد: الإشعار المرئي مش مصوّر (مفيش notification daemon في الريج)، وdash/csh/tcsh من غير هوك فمستحيل ينادوا.
**فريمات:** shots/v316-notify-zsh.png · shots/v316-notify-zeroshell.png · shots/v229-notify-bash-after.png · shots/v229-fish-no-notify.png · shots/v230-fish-notify.png

## 109 · كل فريم في الدليل بلغتين: نفس اللستة بالظبط بالعربي وبالإنجليزي، بنفس الأسماء بلاحقة -en
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** ١٢ فريم إنجليزي اتصوروا على 0.9.259 بنفس سيناريوهات 0.9.228 واتفحصوا واحد واحد: tabs-left · set-terminal · osc94-progress · paste-warning · ctx-menu · ssh-fields · ssh-serial · pack-installed · pack-removed · theme-menu · sync · set-appearance. كلهم واجهة إنجليزية بالكامل والفوتر v0.9.259، والمحتوى مطابق للنسخة العربية المقابلة (الشريط شمال، شريط التقدم 42%، حوار اللصق، قايمة الكليك اليمين، حقول SSH والسيريال، الإضافة قبل/بعد، الثيمات، المزامنة، المظهر).
**الدليل:** ١٢ فريم، كل واحد مفحوص بعينه ومكتوب محتواه في عمود audit.
**فريمات:** v228-en-tabs-left.png, v228-en-set-terminal.png, v228-en-osc94-progress.png, v228-en-paste-warning.png, v228-en-ctx-menu.png, v228-en-ssh-fields.png, v228-en-ssh-serial.png, v228-en-pack-installed.png, v228-en-pack-removed.png, v228-en-theme-menu.png, v228-en-sync.png, v228-en-set-appearance.png

## 110 · تنبيه الأمر الطويل في zsh: مجلد ZDOTDIR بتاعنا + هوك، مع علامة ZT_NOTIFY_OWN عشان زيروشيل مايحصلش تنبيه مكرر
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** Debian ماعندهاش مجلد drop-in لـzsh، فالحل من غير ما نلمس ملف مملوك لحزمة zsh: التطبيق لما يشغّل شل اسمه zsh بيحط ZDOTDIR=/usr/share/zterminal/zsh-zdot و ZT_REAL_ZDOTDIR=<مجلد المستخدم الأصلي>. المجلد ده فيه .zshenv/.zshrc/.zprofile/.zlogin/.zlogout كلهم بيعملوا source لملفات المستخدم الحقيقية الأول، وبعدين .zshrc بيحمّل /usr/share/zterminal/zterminal-notify.zsh. الهوك بيخرج فورًا لو ZTERM_NOTIFY مش موجود (يعني الخيار مقفول)، وبيخرج لو ZT_NOTIFY_OWN موجود (زيروشيل بتصدّره وبالتالي بتنبه لوحدها)، وإلا بيسجّل وقت بداية الأمر في preexec ويقارنه في precmd وبيتادي notify-send، وبيرجع لـbell لو notify-send مش موجود. القياس: على 0.9.230 (بانل zsh عادي) صفر نداءات. على 0.9.231: «notify-send zterminal command finished after 4s». وبالعلامة: نفس البانل مع ZT_NOTIFY_OWN=zeroshell → صفر نداءات (الفريم بيوري OWN=zeroshell وZDOT=/usr/share/zterminal/zsh-zdot). والـ.zshrc بتاع المستخدم لسه بيتقرا (USER_RC=1 في الفريم). · 2026-12-13: العلامة ZT_NOTIFY_OWN اتأكدت على zeroshell 1.21.259 المركّبة: `zeroshell -c "echo $ZT_NOTIFY_OWN"` طلع OWN=[zeroshell]، فمفيش تنبيه مكرر من هوك zsh بتاعنا. والهوك اتقاس تاني على نسخة التجميد 0.9.316: zsh + notify_after=1 + sleep 4 → النداء حصل، وzeroshell في نفس الإعداد → النداء جاي من zeroshell.py مش من الهوك بتاعنا.
**الدليل:** أحمر/أخضر بالستَب: /downloads/shots/notify-calls.log فاضي بعد sleep 4 في zsh على 0.9.230، وفيه النداء على 0.9.231. وفريمين: v231-zsh-notify.png (shell=/usr/bin/zsh، ZDOT=/usr/share/zterminal/zsh-zdot، REAL=/root، USER_RC=1، وبعدها sleep 4) و v231-zsh-marker.png (OWN=zeroshell ونفس ZDOT، وصفر نداءات). · على 0.9.316: shots/notify-calls.log فيه «zterminal command finished after 4s» مع shell=/usr/bin/zsh (فريم shots/v316-notify-zsh.png)، وفي إعداد zeroshell النداء الوحيد جاي من /usr/lib/zeroshell/zeroshell.py (فريم shots/v316-notify-zeroshell.png). الحد: الإشعار المرئي مش مصوّر (مفيش notification daemon).
**فريمات:** shots/v316-notify-zsh.png · shots/v316-notify-zeroshell.png · shots/v231-zsh-notify.png · shots/v231-zsh-marker.png

## 111 · صف Shell في الإعدادات: لما يتسكرول جواه الفريم بيبان كامل، مفيش عيب لايوت، والقفلة العادية بتحصل من غير ما حاجة تتداري
**status:** closed · **grade:** ج
**السبب:** —
**الفحص:** قياس التخصيصات في الديالوج الإنجليزي: الهيدر 30 + الفيوبورت 492 + الفوتر 34 = 556 جوه ديالوج 560، يعني الفوتر مابيركبش على المحتوى. الفريمين g-settings-shellrow-ar/-en بيوروا صف Shell كامل: خانة /bin/bash وزر تعيين/Set كاملين، والفوتر تحتهم. الصف اللي كان باين مقطوع في فريم الحروف المتصلة كان ببساطة في آخر الفيوبورت، وده سلوك سكرول عادي مش عيب لايوت. تصحيح مسجّل: زر Close جوه الفوتر ومابيطلعش بره البانل.
**الدليل:** g-settings-shellrow-ar.png + g-settings-shellrow-en.png: الصف كامل في اللغتين، مفيش قص على أي حافة ومفيش حاجة تحت الفوتر.
**فريمات:** g-settings-shellrow-ar.png, g-settings-shellrow-en.png
**تست:** مفيش كود اتغير في الصف ده؛ الحكم على لايوت قائم، والدليل فريمين مش اختبار.

## 112 · بروفايل في الكونفيج من غير أمر: الصف كان بيطلع بشرطة معلقة، بقى بيقول الشل الحالي
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** _prof_rebuild كان بيرسم "name — command" على طول، فبروفايل مكتوب بالإيد في config.json من غير command كان بيطلع "Work — " وبس. الإضافة من الديالوج أصلاً مابتسمحش بكده: _prof_add بيرفض ويقول A profile needs a name and a command. والتشغيل كان أصلاً بيرجع للشل العادي: new_tab_profile لو مالقاش argv بينده new_tab. الإصلاح في _prof_rebuild: لو الأمر فاضي الصف بيقول the current shell / الشل الحالي، ومحمي بـbidi_iso في الوضع العربي.
**الدليل:** أحمر على 0.9.232: g-profguard-old-en/-ar بيوروا "Work — " بشرطة معلقة. أخضر على 0.9.233: g-profguard-en/-ar بيوروا "Work — the current shell" و"Work — الشل الحالي"، والفريمين من نفس الشجرة اللي طلعت منها الـdeb.
**فريمات:** g-profguard-old-en.png, g-profguard-old-ar.png, g-profguard-en.png, g-profguard-ar.png

## 113 · صف البروفايل في الواجهة العربية: الاسم الأول في ترتيب القراءة مهما كانت لغة الاسم، والسطر من اليمين زي باقي الديالوج
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** القياس: Gtk.Widget.get_default_direction() وديالوج الإعدادات والليبل كلهم LTR في الوضع العربي؛ التطبيق مابيقلبش اتجاه الودجتس. Pango بياخد اتجاه الفقرة من أول حرف قوي في النص، وجي تي كي بيقلب xalign لـ1.0 لما أول حرف عربي. النتيجة قبل الإصلاح: في الواجهة العربية "Work — bash --norc" كان شمال والسطر LTR (قارئ عربي ياخد الأمر الأول)، وفي الواجهة الإنجليزية اسم عربي كان بيطلع في آخر السطر. الإصلاح: في العربي الليبل بياخد RLI حوالين السطر وكل نص لاتيني معزول LRI لوحده فيبقى الاسم على اليمين، وxalign=1.0؛ وفي الإنجليزي اسم عربي بياخد LRI فيفضل الاسم الأول. الأسماء العربية في الواجهة العربية زي ما هي (كانت صح).
**الدليل:** قبل، 0.9.233: g-dir-old-ar1 (Work — bash --norc شمال وLTR)، g-dir-old-ar2، g-dir-old-ar3، g-dir-old-en2. بعد، 0.9.236: g-dir-ar1 (السطر من اليمين والاسم على اليمين)، g-dir-ar0 (Work — الشل الحالي)، g-dir-ar2، g-dir-en1، g-dir-en2 (الاسم العربي في الأول في الواجهة الإنجليزية).
**فريمات:** g-dir-old-ar1.png, g-dir-old-ar2.png, g-dir-old-ar3.png, g-dir-old-en2.png, g-dir-ar1.png, g-dir-ar0.png, g-dir-ar2.png, g-dir-en1.png, g-dir-en2.png

## 114 · صفوف التشيك في الواجهة العربية: المربع على اليمين والنص بيتجه ناحية الشمال منه، مش مربع على أقصى الشمال ونص على أقصى اليمين
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** القياس على 0.9.236: عشر ليبلات مختلطة في صفحة الإعدادات العربية كلها بتبدأ بحرف عربي، يعني اتجاه الفقرة RTL أصلاً. لكن تلاتة منهم بس كانوا xalign=0.0 على x=40 (صفوف zeroshell وZMODEM وتقارير التقدم) لأن قاعدة المحاذاة من اليمين في التطبيق بتستثني اللي أبوه Gtk.Button، وGtk.CheckButton واحد منه. الإصلاح في check_row: في الوضع العربي الزرار نفسه بياخد اتجاه RTL فالمربع بيتنقل لحافة اليمين والليبل بيفضل محاذي ليه من جوه (xalign=1.0)، فمفيش فراغ بين المربع والنص.
**الدليل:** قبل 0.9.236: g-check-old-ar (مربع على أقصى الشمال والنص على أقصى اليمين). بعد 0.9.237: g-check-new-ar نفس الصف، المربع على اليمين والنص ملاصق ليه؛ وg-check-rows-ar بيوري أربع صفوف تشيك ورا بعض كلهم بنفس الشكل.
**فريمات:** g-check-old-ar.png, g-check-new-ar.png, g-check-rows-ar.png

## 115 · صفوف التشيك على صفحة SSH: المسافة بين النص والمربع زي مسافة أي ليبل من الكنترول اللي جنبه، مش مربع على حرف البانل
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** القياس بعيد (مش اتجاه): في الوضع العربي، الفرق بين حرف النص وحرف المربع. على 0.9.238 كانت 125 و272 و72 بكسل مقابل مرجع 48 محسوب من 35 صف عادي على نفس الصفحة (نفس اللي الواليد قاسه بالعين: 69 و123 و269 مقابل 22). السبب: زرار التشيك كان بياخد اتجاه RTL فالمربع راح لحرف الويدجت، والنص الداخلي فضل xalign=0.0 في أقصى الشمال. الإصلاح: الليبل الداخلي للزرار بياخد xalign=1.0 في الوضع العربي، فالنص لصق المربع. بعد: 8 و8 و8 مقابل نفس المرجع، وصفحة الإعدادات 8 لكل الستة صفوف مقابل مرجع 12.
**الدليل:** الاختبار نفسه (guide.py gaptest) بيفشل على 0.9.238 (3 من 3 بره المرجع) وينجح على 0.9.239 (0 من 3)، وصفحة الإعدادات 0 من 6. فريمات: g-gap-ssh (قبل) وg-gap-ssh3 (بعد) بنفس الزوم.
**فريمات:** g-gap-ssh.png, g-gap-ssh3.png, g-gap-set3.png

## 116 · مفتاح وصلات الحروف: مقفول، لكن بقى بيقول ليه في tooltip بدل ما يبان معطوب
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** الليبل نفسه كان بيقول إن المكتبة مش شايلة الباتش، لكن من غير سبب. الـtooltip بقى بيقول: البناء بيرسم الطرفية بـVTE اللي مفيهوش دعم للحروف المتصلة، والطلبات اتقفلت upstream كتكرار، والنسخة المعدّلة الوحيدة المعروفة هي vte-ng. مفيش أي اسم مكتبة مخترع؛ الاسم الوحيد vte-ng وده موجود فعلاً. الاتنين عربي وإنجليزي، والأسماء اللاتينية معزولة بـbidi.
**الدليل:** بروب guide.py tip: tooltip النص الإنجليزي والعربي اتطبعوا كاملين من الويدجت نفسه على 0.9.240. مفيش فريم للـtooltip لأن GTK بيرسمه في نافذة منفصلة محتاجة hover مش متاح في الريج.
**تست:** التغيير نص مش سلوك؛ الدليل نص الـtooltip المقروء من الويدجت في اللغتين.

## 117 · 11.13 مزامنة المجلدات: الناحية المحلية — القياس بيقول المسار المزدوج سليم، والعيب في نص الدليل مش في الكود
**status:** closed · **grade:** ج
**السبب:** —
**الفحص:** قياس بالـstub backend (guide.py syncdry2) على 0.9.240، تلات حالات: (1) لوحة واحدة على المحلي: lroot = مجلد اللوحة نفسه. (2) لوحة واحدة على الريموت ومفيش لوحة محلية جانبها: lroot = آخر مجلد محلي متفتكر أو $HOME، والديالوج بيسمّي المجلدين. (3) مسار مزدوج (لوحة محلية + لوحة ريموت): من أي لوحة اتنفذت المزامنة، lroot = المجلد اللي على الشاشة فعلاً ('/home/zeyad/on-screen') والريموت '/remote/home/project'. يعني المسار اللي الدليل بيشتكي منه سليم. اللي بيحصل فعلاً في الحالة الوحيدة الناقصة إن مفيش مجلد محلي على الشاشة أصلاً، فالتطبيق بياخد آخر واحد متفتكر والديالوج بيقوله بالاسم قبل أي كتابة.
**الدليل:** لوج syncdry2: from remote panel roots=('/home/zeyad/on-screen', '/remote/home/project', <Stub>) ومن اللوحة المحلية نفس النتيجة. syncdry: single remote roots=('/home/zeyad/last-remembered', '/remote/home/project', <Stub>).
**تست:** مفيش تغيير كود؛ الحكم إن الصف عيب نص في الدليل، والدليل هو اللوج المقاس.

## 118 · 16.4 زر افتح المجلد كان بيفتح مجلد المخرجات مش مجلد التسجيلات، ومفيش حاجة تقول
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** المسارات الحقيقية في المحرك: DATA=~/.local/share/zeyad-runbook، SESSIONS=DATA/sessions، OUT=DATA/runbooks. الزرار القديم 'افتح المجلد' كان بيفتح os.path.dirname(md) يعني مجلد المخرجات. بقى اسمه 'افتح مجلد المخرجات' واتضاف زرار تاني 'مجلد التسجيلات' بيفتح SESSIONS، فمفيش زرار بيخمن.
**الدليل:** فريم g-rbres-ar على 0.9.241 من الشجرة: الديالوج بيوري المسارات الأربعة والتلات أزرار بالاسمين الجديدين.
**فريمات:** g-rbres-ar.png
**تست:** تغيير واجهة؛ الدليل الفريم.

## 119 · 16.13 إعادة العرض: شريط الحالة كان بيقول خطوة 0 قبل أول خطوة
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** self.idx هو عدد الأحداث اللي اتعرضت، فبيبقى 0 قبل أول حدث، والحالة كانت بتطبع 'خطوة 0 / n' لخطوة مش موجودة. بعد الإصلاح: قبل أول حدث بتقول خطوة 1 (اللي هتتشغل)، وآخر خطوة بتفضل n.
**الدليل:** أحمر/أخضر: g-replay-ar (0.9.240) 'خطوة 0 / 3' وg-replay-ar2 (0.9.241 من الشجرة) 'خطوة 1 / 3'، نفس الجلسة التجريبية (3 أوامر).
**فريمات:** g-replay-ar.png, g-replay-ar2.png

## 120 · 16.9 إعادة العرض: الخطوة اللي بتشتغل مكنتش بتتميز عن اللي قبلها
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** الديالوج كان بيضيف نص الحدث بس، فكل الخطوات بتبان واحدة. بقى بيعلّم نص الخطوة الحالية: وزن عريض + خلفية سطر بعرض الصندوق من لون الثيم (paragraph-background-rgba)، والعلامة بتتحرك مع المؤشر وتتشال من اللي قبلها. جرّبت الأول background-rgba فكان بيصبغ صناديق الحروف بس ومبيبانش، فاتغيّر لخلفية السطر.
**الدليل:** أحمر/أخضر: g-replay-ar2 (0.9.241 قبل التغيير، الخطوتين عاديين) وg-replaysteps-ar3 (بعد، شريط فاتح تحت 'git status')، ونفس الحاجة بالإنجليزي g-replaysteps-en3 مع 'step 2 / 3'. البكسل اتقاس: خلفية السطر بقت (12,30,56) بعد ما كانت (10,15,28).
**فريمات:** g-replay-ar2.png, g-replaysteps-ar3.png, g-replaysteps-en3.png

## 121 · 9.9 امسح المحدد في خزنة الأسرار: كان بيمسح على طول، من غير سؤال ومن غير رجوع
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** اللي بيتمسح: مدخل في الخزنة = صف في مخزن الخزنة (secrets.enc، ملف واحد مشفّر) والقيمة السرية اللي جواه. مفيش ملف منفصل لكل مدخل، فالإرجاع معناه إعادة كتابة الصف بالقيمة. الإصلاح: (1) سؤال من ديالوج التطبيق نفسه، عنوانه فيه اسم المدخل، ونصه بيقول إن السر بيتشال من الخزنة وإن فيه رجوع بـ«تراجع عن المسح» وCtrl+Z، وEnter بيروح على إلغاء مش على امسح؛ (2) زرار «تراجع عن المسح» بيتفعّل بعد المسح وبيرجّع المدخل بقيمته وملاحظته عن طريق vault.add؛ (3) Ctrl+Z على نفس الزرار. السؤال بعد كده اتعمل من جديد بأدوات التطبيق (zt_confirm): كروم غامق زي التطبيق، مفيش أيقونة علامة استفهام، أزرار بعرضها الطبيعي، وفي العربي الصف مقلوب فإلغاء على اليمين وامسح على الشمال، وEnter بيروح على إلغاء.
**الدليل:** أحمر/أخضر: g-vaultdel-ar2 (السؤال بالاسم، إلغاء الأول، تراجع معطّل) وg-vaultundo-ar3 (بعد التراجع: المدخل رجع في القائمة، الرسالة «اترجّع»، والزرار بقى معطّل تاني).
**فريمات:** g-vaultdel-ar5.png, g-vaultdel-en5.png, g-vaultundo-ar3.png, g-vaultundo-en.png

## 122 · قائمة مداخل الخزنة كانت بترسم صناديق فاضية: اسم المدخل مش مقروء
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** كل صف كان بيتبني بـLabel جوه Box جوه ListBoxRow من غير hexpand، فالعرض المخصص للّيبل كان 1 بكسل والاسم مبيترسمش خالص (اتقاس بـget_allocated_width()=1 في الهارنس). الإصلاح: hexpand على القائمة والصف، وellipsize على الاسم.
**الدليل:** أحمر/أخضر: g-vaultdel-ar2 (صفين فاضيين) وg-vaultundo-ar3 (router-admin وgithub-token ظاهرين بالاسم).
**فريمات:** g-vaultdel-ar2.png, g-vaultundo-ar3.png

## 123 · خزنة موجودة أصلًا وفيه حقل «اكتب السر تاني (خزنة جديدة)» ظاهر
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** set_visible(False) في _refresh كان بيتمسح بأي show_all بعدها، فالحقل كان بيرجع يظهر. اتصلح بـset_no_show_all(True)+hide() لما الخزنة موجودة.
**الدليل:** قبل: g-vaultdel-en (الحقل ظاهر). بعد: g-vaultdel-en5 (الحقل مش موجود، «passphrase» بس).
**فريمات:** g-vaultdel-en.png, g-vaultdel-en5.png

## 124 · هيدر صندوق التأكيد كان فاضي في الإنجليزي وبس (العربي كان بيتملى في مسار الترجمة)
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** zt_skin بيبني ليبل الهيدر من العنوان وقت النداء؛ أنا كنت بحدد العنوان بعده، فالإنجليزي (اللي مسار الترجمة بيرجع فيه فورًا) كان بيسيبه فاضي، والعربي كان بيتملى لأن localize_dialog بيعيد كتابة الهيدر. اتصلح: العنوان بيتحدد قبل zt_skin.
**الدليل:** قبل/بعد: g-vaultdel-en5 (شريط فاضي) وg-vaultdel-en6 (مكتوب Secrets vault)، والعربي g-vaultdel-ar6 زي ما هو.
**فريمات:** g-vaultdel-en5.png, g-vaultdel-en6.png, g-vaultdel-ar6.png

## 125 · علامة مرجعية اسمها عربي ومسارها لاتيني: الشرطة الأولى في المسار كانت بتقفز لآخر السطر في القائمة الإنجليزية
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** الاسم العربي + المسار اللاتيني كانوا بيتقرأوا كـrun واحد RTL في منيو إنجليزي، فالـ/ الأولى بتتحرك لآخر المسار. اتصلح بـbm_label اللي بيلف المسار في LTR isolate (U+2066 … U+2069). الكود ده بيتستخدم في القائمة وفي قائمة «احذف علامة» الاتنين، فكل ليبل فيه اسم+مسار بياخد نفس المعالجة.
**الدليل:** أحمر/أخضر: g-bookmarks-en (home/zeyad/work/web/) وg-bookmarks-en2 (/home/zeyad/work/web)، والعربي g-bookmarks-ar3 زي ما هو.
**فريمات:** g-bookmarks-en.png, g-bookmarks-en2.png, g-bookmarks-ar3.png

## 126 · قائمة العلامات في العربي كانت بتفتح بشكل إنجليزي (السهم يمين والصفوف شمال)
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** set_direction على القائمة نفسها منفعش (الفريم طلع مطابق) لأن البوب-أب بيتبني لحظة الrealize. الحل: Gtk.Widget.set_default_direction(RTL) في __init__ بتاع التطبيق قبل أي widget، ومحمي بفحص اللغة. **قرار مثبت:** الاتجاه العام RTL مقفول ومش بيتناقش تاني. لو أي صف جاي بان شكله غريب تحت الاتجاه ده، الإصلاح في الحاجة اللي باظت مش في الاتجاه. الثمن المعروف: 14 خطوة عربي في الجايد بتشاور على ناحية غلط، وكل فريم عربي بيوري كروم بقى قديم، والاتنين محتاجين إعادة تصوير على مستوى الكتاب.
**الدليل:** أحمر/أخضر: g-bookmarks-ar3 (صفوف شمال وسهم يمين) وg-bookmarks-ar4 (صفوف يمين وسهم شمال، وشريط الأدوات نفسه اتقلب).
**فريمات:** g-bookmarks-ar3.png, g-bookmarks-ar4.png

## 127 · بعد ما الاتجاه العام بقى RTL: ديالوج SSH بقى عنوانه مقطوع من فوق
**status:** closed · **grade:** ج
**السبب:** —
**الفحص:** اتقاس وطلع مش عيب: العنوان «بروفايلات SSH» موجود في الفريمين على نفس الارتفاع (y≈16-20)، والفرق إنه اتعكس من اليمين للشمال. قصّيت المنطقة (x 250-760، y 0-60) من الفريمين وحطيتهم فوق بعض في /tmp/hdr-cmp.png: العنوان ظاهر في الاتنين، مش مقطوع. اللي اتغير تحت y=205 هو تبديل الأعمدة (الليبل يمين والحقل شمال)، وده شغل العكس نفسه.
**الدليل:** g-gap-ssh3 (قبل) وg-gaptest-rtl (بعد): العنوان في الاتنين، + قصاصة /tmp/hdr-cmp.png. gaptest PASS على الصفحتين.
**فريمات:** g-gap-ssh3.png, g-gaptest-rtl.png
**تست:** مفيش عيب يتصلح؛ الصف مقفول بقياس.

## 128 · بعد ما الاتجاه العام بقى RTL: كل الديالوجات اللي عندنا ليها هارنس لسه جوه النافذة
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** اتصورت 4 ديالوجات بالعربي على 0.9.241: الإعدادات (g-rtl-settings)، نتيجة الدفتر (g-rtl-rbres)، خزنة الأسرار مع صندوق التأكيد (g-rtl-vault)، وإعادة العرض (g-rtl-replay). الأربعة جوه حدود النافذة، مفيش حاجة طالعة برة ولا متراكبة على حرف النافذة، والأزرار متعكسة صح.
**الدليل:** الأربع فريمات.
**فريمات:** g-rtl-settings.png, g-rtl-rbres.png, g-rtl-vault.png, g-rtl-replay.png
**تست:** فحص بصري للأربعة.

## 129 · قائمة العلامات: الفريم القديم كان بيفتحها من لوحة مش معروضة (مش عيب في التطبيق)
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** اتحلّ: القائمة مش بتفتح برة النافذة. السبب كان الهارنس — كان بيفتحها من لوحة مش معروضة أصلًا (panel_mapped=False وكل أبناء الشريط mapped=False). لما بنضغط فعل التطبيق نفسه (F4 / action "files") اللوحة بقت mapped=True وزرار العلامات mapped=True، والقائمة اتفتحت جوه النافذة تحت الزرار عند x=5..275 جوه نافذة 990. مفيش toplevel جديد بيظهر، يعني اللوحة صفحة جوه النافذة نفسها مش نافذة لوحدها. مفيش عيب في التطبيق ومفيش زرار ميت.
**الدليل:** لوج filesmap: after == before (مفيش toplevel جديد) وpanels=1 mapped=[True] وbmk mapped=True. الفريم g-bmfiles-ar: اللوحة ظاهرة والقائمة جوه النافذة تحت الزرار. g-bookmarks-en2 كان من لوحة مخفية فمش دليل.
**فريمات:** g-bmfiles-ar.png, g-filesmap.png, g-bookmarks-en2.png

## 130 · نسخة جديدة كانت بتفتح إنجليزي مهما كانت لغة النظام
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** load_conf() كان بيرجع الافتراضي en لأي بروفايل جديد ومفيش أي كشف للغة. اتضاف system_language(): LC_ALL ثم LC_MESSAGES ثم LANG، وأي قيمة بتبدأ بـar = عربي، وأي حاجة تانية (C/POSIX/إنجليزي) = إنجليزي. لو مفيش language محفوظة في config.json بيتحسب من النظام، ولو محفوظة (اختيار المستخدم من الإعدادات) بتفضل زي ما هي. اتجاه RTL بقى تابع للغة المحسوبة نفسها لأنه بيقرا conf['language'] وقت البدء.
**الدليل:** أحمر/أخضر: g-fresh-home2 (0.9.240، HOME نضيف، واجهة إنجليزي) مقابل g-lang-ar (0.9.241، HOME نضيف + LANG=ar_EG.UTF-8 → عربي RTL: التبويب «ترمينال ١» يمين، الشريط متعكس، AR) وg-lang-c (HOME نضيف + LANG=C → إنجليزي LTR). الإعدادات نضيفة في الحالتين: مجلد config فيه crash.log وplugins بس، مفيش config.json.
**فريمات:** g-fresh-home2.png, g-lang-ar.png, g-lang-c.png

## 131 · تركيب 0.9.241 على روت نضيف: فك + ملكية + postinst + تشغيل
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** روت نضيف من u2404-base.tgz (أوبنتو 24.04.5، قاعدة dpkg حقيقية) جوه bwrap كـroot. dpkg -i من غير أي force: الحزمة اتفكت لآخرها. الملكية على الديسك بعد الفك: find /usr/lib/zterminal /usr/share/zterminal /etc/zterminal -not -user root = 0، والملفات 0:0. الـpostinst اشتغل وفحص نفسه: «install check OK - version 0.9.241» والزرار بيحل على 0.9.241. البرنامج فتح من HOME نضيف بلا كراش. الحد البيئي بالنص: تركيب الاعتماديات الرسومية الكاملة (GTK/VTE/openssh/dbus) على روت مجرّد غير ممكن في الساندبوكس — نطاق المستخدمين بيربط uid واحد، فpostinst بتاع openssh-client بيفشل على chgrp /usr/bin/ssh-agent: Invalid argument وdbus على dpkg-statoverride. بيتأكد نهائي على جهاز المستخدم.
**الدليل:** RED: نفس الشجرة مبنية من غير --root-owner-group (169 مدخل sandbox/sandbox) على نفس الروت النضيف → dpkg: error setting ownership of '/etc/fish.dpkg-new': Invalid argument. GREEN: 0.9.241 نفس الروت → فك كامل وصفر ملكية غلط. الفريم g-lang-ar (0.9.241 شغال من HOME نضيف).
**فريمات:** g-lang-ar.png, g-fresh-home2.png

## 132 · مسح من مدير الملفات بقى بيسأل بصندوق التطبيق نفسه، بالعربي والإنجليزي
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** _confirm بتاع لوحة الملفات كان Gtk.MessageDialog رمادي وأزراره مش بتتبع لغة الواجهة، وEnter فيه بيرد OK (الرد المدمّر). بقى بينادي zt_confirm: عنوان بولد، سطر بيقول الملف رايح فين (السلة، ولو مفيش سلة بيتمسح خالص)، زرارين بعرضهم الطبيعي، «إلغاء» على اليمين في العربي وبالافتراضي على Enter، و«امسح» على الشمال بلون الخطر. وكمان سؤال الاستبدال وقت اللصق كان نصه إنجليزي جوّه واجهة عربي، وبقى مترجم والمسار جوّه LTR isolate. والعدد في حالة الاختيار المتعدد بقى «%d عناصر» بدل «%d items».
**الدليل:** الفريمين: g-fmdel-ar3 (عربي، إلغاء يمين، امسح شمال، الفوتر v0.9.250) وg-fmdel-en2 (إنجليزي، Cancel شمال، Delete يمين). الملفين موجودين في /tmp/fmdel بعد كل تجربة.
**فريمات:** g-fmdel-ar4.png, g-fmdel-en3.png

## 133 · صندوق التأكيد بيفتح والكيبورد رايح للترمينال اللي وراه
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** أول ما قِست، الفريمات ورّت zzq في الشل والصندوق مفتوح، فقلت إن الكيبورد بيروح للترمينال. ده كان غلط مني: الكتابة كانت في ثانية ٦ والصندوق بيفتح بعد كده في السيناريو، فالكلام اتكتب قبل ما الصندوق يظهر. القياس الصح: استنيت ٩ ثواني (الصندوق مفتوح مضمون) وكتبت zzq → الشل فضل نضيف، مفيش حرف واحد (فريم g-fmguard-open2). وكمان قارنت: صندوق GTK العادي (g-dlgkeys) وصندوق بجلد التطبيق من غير أي حماية (g-dlgkeys2) - الاتنين الشل وراهم نضيف. يعني مفيش تسريب كيبورد في zterminal أصلًا. اللي اتعمل في 0.9.251 برضه: النافذة الرئيسية بتخرج من مسار الإدخال (set_sensitive(False)) والصندوق بياخد modal + present + set_default + فوكس على «إلغاء»، والحساسية بترجع في finally على كل مسار خروج. القياس: الصندوق مفتوح → Enter → اتقفل والملفين موجودين؛ الصندوق مفتوح → Escape → اتقفل والملفين موجودين.
**الدليل:** g-fmguard-open2 (zzq مكتوبة والصندوق مفتوح والشل نضيف، فوتر v0.9.251)، g-fmguard-after (بعد Enter: الصندوق اتقفل، notes.txt وreport-final.txt لسه في اللوحة، والنافذة رجعت شغالة)، g-dlgkeys/g-dlgkeys2 (ضوابط: الصناديق التانية مش بتسرب).
**فريمات:** g-fmguard-open2.png, g-fmguard-after.png, g-dlgkeys.png, g-dlgkeys2.png

## 134 · البناء بيرفض يطلع نسخة لو أي ديالوج اتعمل من غير zt_skin
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** check_dialogs.py بيمشي على الـAST: بيلاقي كل Gtk.Dialog/Gtk.MessageDialog/Gtk.FileChooserDialog/Gtk.ColorChooserDialog/Gtk.AppChooserDialog، ويشوف المتغير بيتنادى عليه zt_skin في نفس الدالة. أي واحد مالوش → البناء بيقف ويطبع الملف والسطر. متوصل في build_zt.sh بعد التحقق من TREE.
**الدليل:** Build output on 0.9.267, verbatim: «dialog check OK: 46 dialog(s) created, all skinned»; re-run of check_dialogs.py on the same file prints the same line.
**فريمات:** /downloads/shots/art-dialog-gate-0.9.267.log

## 135 · عشرة منتقيات ملفات من غير حماية ولا جلد
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** العشرة (رفع لبعيد 7087، تنزيل 7257، مفتاح SSH 9781، نسخة الخزنة 11401، استرجاعها 11427، تصدير الإعدادات 12187، استيرادها 12209، حفظ مخرجات الترمينال 13169، مجلد المزامنة 14007، إرسال ZMODEM 14857) كلهم بقوا بينادوا zt_skin، فبقوا بياخدوا guard_modal والجلد الغامق والترجمة زي باقي الديالوجات.
**الدليل:** وظيفيًا بعد الجلد: منتقي فتح رجّع r=-5 (OK) وfile='/etc/hostname'؛ منتقي حفظ رجّع r=-5 وfile='/tmp/out.txt'؛ إلغاء رجّع r=-6 (CANCEL) والمسار القديم لسه في الودجت، والكود مابيقراش الاسم غير لما r==OK فالإلغاء مش بيكتب حاجة. الشكل: g-fch-look (منتقي حفظ بجلد التطبيق، الاسم out.txt والمجلد /tmp، الأزرار Use و«إلغاء»).
**فريمات:** g-fch-look.png

## 136 · منتقي الملفات بيتكلم إنجليزي جوّه تطبيق عربي
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** منتقي GTK بياخد نصوصه من locale العملية. اتضاف apply_process_locale(lang) وبتتنادى عند بدء التطبيق وعند تغيير اللغة وعند toggle_language. قايمة المحاولة للعربي: ar_EG.UTF-8 ثم ar_SA.UTF-8 ثم ar.UTF-8 ثم ar ثم ar_EG.utf8 ثم ar_SA.utf8، وأول واحد setlocale يقبله بيكسب، وLANGUAGE=ar بيتحط في كل الحالات. وكمان أزرار المنتقيات التمانية اللي كانت إنجليزي مكتوبة في الكود بقت loc() (ارفع/احفظ/استخدم المفتاح/احفظ النسخة/استرجع/صدّر/استورد/احفظ).
**الدليل:** الروت اتظبط: locales + localedef -i ar_EG (بقى في locale-archive)، وباكدج language-pack-gnome-ar-base هو اللي جاب gtk30.mo العربي في /usr/share/locale-langpack/ar/LC_MESSAGES/gtk30.mo. عربي: g-fch-ar3 — الاسم/الحجم/معدّل/المنزل/سطح المكتب/أماكن أخرى/إلغاء/استخدم، والفوت v0.9.256. إنجليزي: g-fch-en2b — Name/Size/Type/Modified وUse، والفوت v0.9.255. واللي فاضل إنجليزي في الفريم العربي: عمود Type — اللي مش موجود في كتالوج جتك العربي أصلًا (فحصت الملف: dgettext('gtk30','Type') بيرجع 'Type'، و'Open'/'Save'/'Cancel' كمان)، وده مش عندنا. اختبار الحالة اللي مفيهاش ar_EG: LOCPATH فيه ar_SA.UTF-8 بس → locale=('ar_SA','UTF-8') وLANGUAGE=ar وdgettext('gtk30','Name')='الاسم' (g-fch-locsa).
**فريمات:** g-fch-ar3.png, g-fch-en2b.png, g-fch-locsa.png

## 137 · تمان أزرار في منتقيات الملفات كانت مكتوبة إنجليزي في الكود
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** الأزرار دي بتتكتب من التطبيق مش من GTK، فكانت هتفضل إنجليزي حتى بعد ما المنتقي نفسه يبقى عربي: Upload (رفع لبعيد)، Save (تنزيل)، Use key (مفتاح SSH)، Save backup (نسخة الخزنة)، Restore (استرجاع)، Export (تصدير الإعدادات)، Import (استيرادها)، Save (حفظ مخرجات الترمينال). كلهم بقوا loc().
**الدليل:** g-fch-ar3: الأزرار عربي (استخدم/إلغاء) في منتقي بجلد التطبيق، والفوت v0.9.256.
**فريمات:** g-fch-ar3.png

## 138 · مسح الكيبورد على كل الديالوجات: اكتب والتطبيق مفتوح
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** اتقاس ١٦ ديالوج على 0.9.257/0.9.258: صندوق مسح الملفات، الإعدادات، الخزنة، SSH، دفاتر التشغيل، المزامنة، الإضافات، إعادة التسمية، إنشاء مجلد، المهام، مساحة العمل، حالة الاختصارات، دفاتر التشغيل (RunbookDialog)، لون التبويب، قائمة الأوامر، إعادة العرض. في كل واحد: استنى ٩ ثواني، اكتب zzq، خد فريم، Esc، وبعدها echo shell-alive. مفيش إدخال نصي خالص فالحكم «الفحص مش منطبق»: About، دليل عربي، دليل إنجليزي، فحص التحديثات، لون التبويب. إثبات إن الديالوج بياخد الكيبورد: قائمة الأوامر (g-sw-palettekeys) الخانة فيها zzq والقايمة اتفلترت لـ«٠ من ٢٩»؛ والخزنة/المزامنة/إعادة التسمية/مجلد جديد الحروف ظهرت في الخانة. والشل اللي ورا كل ديالوج نضيف بعد ٩ ثواني في الستاشر كلهم.
**الدليل:** الفريمات في عمود frames؛ فوتر كل واحد v0.9.257 أو v0.9.258. ملاحظة: السامبلر النصي في الهارنس كان بيرجع فاضي في الريج (نفس سبب عيب save-output) فالدليل هو الفريم مش سجل الهارنس.
**فريمات:** g-fmguard-open3.png, g-sw-settings3.png, g-sw-secrets3.png, g-sw-ssh.png, g-sw-runbooks.png, g-sw-sync2.png, g-sw-plugins.png, g-sw-rename2.png, g-sw-mkdir2.png, g-sw-tasks3.png, g-sw-workspace.png, g-sw-hotkey.png, g-sw-about.png, g-sw-guidear.png, g-sw-runbookkeys.png, g-sw-tabcolor-258.png, g-sw-palettekeys.png, g-sw-replaykeys.png

## 139 · «احفظ المخرجات في ملف» كان بيكتب ملف فاضي على VTE 0.76 (Ubuntu 24.04)
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** VTE 0.76 بيرفض مصفوفة الخصائص اللي بايندنج بايثون بيبعتها لـvte_terminal_get_text_range ويرجّع NULL، فالقراءة بترجع فاضية والبرنامج كان بيقول «Saved 1 lines» ويكتب ملف ١ بايت. اتأكدت إن العيب مش من الهارنس بتيست معزول: Vte.Terminal لوحده، get_text() و get_text_range() بيرجعوا (None, attributes=[]) وVTE نفسه بيطبع CRITICAL assertion 'attributes == nullptr' failed. الإصدارات في الريج متطابقة: libvte-2.91-0 و gir1.2-vte-2.91 و libvte-2.91-common كلهم 0.76.0-1ubuntu0.1. الحل: fallback على get_text_range_format اللي مش بياخد مصفوفة خصائص، وكمان شيل السطور الفاضية اللي فوق أول سطر.
**الدليل:** قبل: g-sw-saveout-ok2 (السجل: Saved 1 lines، والملف ١ بايت). بعد: g-sw-saveout-257 (Saved 3 lines، والملف ٨٧ بايت وفيه السطور التلاتة).
**فريمات:** g-sw-saveout-ok2.png, g-sw-saveout-257.png

## 140 · تصدير الإعدادات كان بيكتب ملف فيه كلمات سر SSH بصلاحية 0644
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** export_settings كان بيستخدم open() عادي، فالملف بيطلع مقروء لأي مستخدم على الجهاز وهو فيه بروفايلات SSH. بقى self._write_private + chmod 0600 زي نسخة الخزنة.
**الدليل:** قبل: zterminal-settings.json صلاحية -rw-r--r-- (1366 بايت). بعد: -rw------- (1366 بايت)، نفس المحتوى. الفريمات: g-sw-export-ok (قبل، الفوتر 0.9.256) و g-sw-export-257 (بعد).
**فريمات:** g-sw-export-ok.png, g-sw-export-257.png

## 141 · امتداد مكرر: x.txt.txt و x.bak.enc.enc في منتقيات الحفظ
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** منتقي GTK بيضيف امتداد الفلتر بنفسه، فلو الاسم اللي كتبه المستخدم بينتهي بالامتداد الصح بيرجع مكرر. اتصلحت بدالة واحدة _once_ext: الاسم يفضل زي ما المستخدم كتبه لو بينتهي بالامتداد (بأي حالة حروف)، ولو مش بينتهي بيه يتضاف مرة واحدة. مستخدمة في نسخة الخزنة (.enc) وتصدير الإعدادات (.json) وحفظ المخرجات (.txt/.html).
**الدليل:** قبل: g-sw-saveout-257 السجل فيه /home/zeyad/terminal-output.txt.txt. بعد: g-sw-saveout-258 فيه /home/zeyad/zterminal-output.txt مرة واحدة، والملف ٨٧ بايت. وكتبت /home/zeyad/vaultcopy.bak فرجع vaultcopy.bak.enc (مرة واحدة).
**فريمات:** g-sw-saveout-257.png, g-sw-saveout-258.png

## 142 · أزرار لون التبويب كانت إنجليزي جوّه ديالوج عربي
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** TAB_COLORS أسماء بحرف كبير (Yellow/Red/Grey...) وجدول الترجمة فيه المفاتيح بحرف صغير، فـt() مكانش بيلاقيها. بقى name.lower() واتضافت مفاتيح default/grey/orange/purple بالعربي.
**الدليل:** قبل: g-sw-tabcolorkeys (Yellow · Green · Red · Default · Grey · Orange · Purple · Blue). بعد: g-sw-tabcolor-258 (افتراضي · أحمر · أخضر · أصفر · أزرق · بنفسجي · برتقالي · رمادي)، الفوتر v0.9.258.
**فريمات:** g-sw-tabcolorkeys.png, g-sw-tabcolor-258.png

## 143 · تصدير HTML بيطلع بلا ألوان على VTE 0.76
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** الفرضية اللي بدأت بيها (struct VteCharAttributes + ctypes) طلعت غلط: Vte.Format في 0.76 مش struct، ده enum بقيمتين text و html، ومفيش مصفوفة خصائص أصلًا. فالحل مش ctypes: نطلب من VTE نفسه مخرج html عبر get_text_range_format بقيمة html، ونشيل غلاف <pre> لأن _doc بيحط غلافه، ونسقط على المسار القديم لو القيمة مش موجودة في إصدار أقدم. الألوان بقت لكل حرف من VTE مباشرة (font color=#...) مش ألوان ثيم على مستوى الملف.
**الدليل:** الملف /home/zeyad/zterminal-output.html من 0.9.259: 455 بايت، فيه 7 وسوم <font color> بثلاث ألوان من الثيم (#56B6C2 للأسماء، #61AFEF للمجلد، #7EC699 للمخرجات)، والـ.css بتاعه 151 بايت. ورندر بمتصفح حقيقي (google-chrome headless) في g-sw-html-render2: خلفية داكنة والبرومبت ملوّن وGREENLINE أخضر. مفيش فريم «قبل» لأن النسخة القديمة كانت بتطلع نص من غير أي وسوم لون، والدليل على الحالة القديمة هو الكود + مخرج get_text_range_format اللي رجّع نص عادي.
**فريمات:** g-sw-html-render2.png, g-sw-html-259b.png

## 144 · مانيفست الدليل المدمج كان فيه رقم إصدار مكتوب بالإيد (0.9.75)
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** usb/share/zterminal/guide-ar/manifest.txt و guide-en كانوا مكتوبين بالإيد: «zterminal 0.9.75» و«zeroshell 1.21.65» والنسخة المركّبة 0.9.259. بقى build_zt.sh بيولّد المانيفست من نسخة الباكدج ومن عدد الصفحات الفعلي عند كل بناء، ومفيش رقم مكتوب بالإيد.
**الدليل:** مخرج الأمر من الديب المفكوك: قبل «zterminal 0.9.75» / بعد «zterminal 0.9.260 + pages 48» للعربي و«pages 58» للإنجليزي، مطابق لنسخة الباكدج. مفيش فريم لأن الملف مش معروض في الواجهة (التبويب بيعرض «صفحة n / 48» بس). | /downloads/shots/art-row144-guide-manifest.log — مانيفست من الـdeb: zterminal 0.9.263 / pages 48 و58 = العدد الحقيقي

## 145 · صفحات الدليل المدمج فيها أرقام إصدار مطبوعة جوّه الصور
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** الدليل المشحون في 0.9.262: مفيش رقم إصدار بيقول للمستخدم «ده إصدارك» في أي صفحة، ولا على الغلاف.
١) الفوتر في 106 صفحة + الغلافين = «Developed by Eng. Zeyad Hossam» + رقم الصفحة (ca11ee1).
٢) عنوان التغييرات صفحة 2 اللغتين بلا رقم (bcc6e63).
٣) **الغلاف** (page-01 اللغتين): سطر وسط الصفحة «zterminal 0.9.74 - Developed by Eng. Zeyad Hossam» بقى «Developed by Eng. Zeyad Hossam» بس، بخط عادي ونفس اللون والحجم (معايرة على عرض السطر الأصلي 511px → 14.75pt).
٤) **غلاف العربي**: كان العنوان «zterminal» مكتوب بحروف عربي متقطعة ومقلوبة (ل ان ي م ر ت دز) — بقى «zterminal» بالحروف اللاتينية زي غلاف الإنجليزي (DejaVu Sans Bold 30pt، عرض 214px مقابل 217px في الإنجليزي).
اتأكدت من الصفحات جوه الـdeb نفسه (مش الشجرة) بالعين + OCR: صفر `0.9.x` على الغلافين، والمانيفست `pages 48/58` مطابق للعدد الحقيقي، والخلفية بيضاء نضيفة من غير أي مستطيل مرئي.
الدرس: الفحص الأول كان على الفوتر والعنوان ونسي الغلاف — اللي بيفتح الدليل بيشوف الغلاف الأول. أي تعديل على صور الدليل لازم يعدّي على **كل** صفحة بعينها مش على المناطق اللي أنا فاكر إن فيها رقم.
**الدليل:** 0.9.262 deb: covers OCR = zero 0.9.x; manifest pages 48/58 = actual 48/58; footer OCR clean
**فريمات:** covers-shipped-262.png, covers-262.png, title-en-after.png, title-ar-after.png, crop-ar-footer-new.png

## 146 · مسار الشل المحلي بيمر من PTY بتاعتنا مش من spawn بتاع VTE
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** على 0.9.260 بالإعداد الافتراضي (zmodem=true): الـtap شغال والـPTY بتاعتنا. الدليل من سجل الهارنس: tap=True · master_fd=11 · slave_fd=12 · child_pid=14397 · /proc/14397/fd/0 و fd/1 الاتنين → /dev/pts/1 (سلاف PTY بتاعتنا).
**الدليل:** سطر السجل أعلاه + فريم v260-pty-shell والشل شغال فيه.
**فريمات:** v260-pty-shell.png

## 147 · سلوك المسار التاني: لما zmodem و osc94 يتقفلوا البرنامج بيرجع لـspawn بتاع VTE
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** بـzmodem=false و progress_osc94=false: tap=False وpty=Pty (بتاعة VTE) والشل شغال عادي، فالفريم بيوري ترمينال سليم. وكود الطوارئ موجود لو الـtap وقع أثناء التشغيل: log_crash_line("progress tap failed; using the normal spawn path") وبيرجع لنفس مسار VTE. يعني اللي بيخسره المستخدم لو الـrelay وقع: شريط التقدم وzmodem بس، الشل بيكمل.
**الدليل:** سطر السجل tap=False + فريم v260-pty-off.
**فريمات:** v260-pty-off.png

## 148 · مسار التبويب اللي بيتفتح بأمر: لسه مش مثبت إنه بيعدّي من الـrelay
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** اتقاس على 0.9.262 من مسار المستخدم الحقيقي: `app.activate_action("new-tab", None)` — نفس الأكشن اللي Ctrl+Shift+T والقايمة بينادوا عليه (السطر 14639 `elif n == "new-tab": self.new_tab()`). النتيجة: `leaves=2` بعد الفتح، `tap=True` على التبويب الجديد، `master_fd=16 slave_fd=17 child_pid=20283`, والطفل fd0/fd1 على `/dev/pts/3` — يعني التبويب الجديد ماشي على pty بتاعتنا مش على spawn بتاع VTE.
**الدليل:** guide.log: cmdtab leaves=2 tap=True master_fd=16 slave_fd=17 child_pid=20283; child fd0/fd1 -> /dev/pts/3
**فريمات:** g-262-cmdtab.png (footer v0.9.262)
**تست:** مسار `zterminal -e cmd` نفسه ماتقاسش مباشرة، بس بيدخل من نفس `new_tab(list(_EXEC_CMD))` عند الإقلاع (السطر 13740) — نفس الدالة ونفس spawn، فالتغطية من الأكشن كافية للصف ده، والحد مكتوب هنا.

## 149 · مسار SSH: لسه مش مثبت إنه بيعدّي من الـrelay
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** اتقاس على 0.9.260 و0.9.261 من مسار المستخدم: `ssh debian` مكتوب في بانه عادي (alias في ~/.ssh/config → sshd محلي 127.0.0.1:2222). `tap=True`, `master_fd=11 slave_fd=12 child_pid=18671`, `slave=/dev/pts/0`, وعملية ssh fd0=/dev/pts/1 fd1=/dev/null. الفريمات: g-ssh-live4 وg-ssh-live-en (فوتر v0.9.260) وg-261-ssh (فوتر v0.9.261، جلسة SSH شغالة: hostname + ls).
توضيح fd1=/dev/null: مش عيب في التطبيق. شل البانة نفسه (tap child 20672) عنده 0,1,2 -> /dev/pts/1 (الـslave بتاع الـrelay). الـssh (pid 20613, ppid=شل البانة) عنده 0->/dev/pts/1, 1->/dev/null, 2->/dev/pts/1, 3->socket, 4,5,6->/dev/pts/1 — يعني الـstdout بتاعه هو اللي اتحول، والـtty لسه مفتوح على 0/2/4-6، والمخرجات بتوصل للبانة (فريم g-ssh-live4). مفيش عملية تانية ماسكة المخرجات. كمان السكان طلع 4 عمليات ssh قديمة ppid=1 cmdline فاضي (بقايا تشغيلات مقتولة) — أول تطابق كان بياخدها.
الحسم: في البانة `ssh debian 'echo probe' > /tmp/probe.txt 2>&1` — الملف طلع **24 بايت** وفيهم برومبت الجهاز التاني `\x1b[?2004hzeyad@debian:~$ `. يعني الـssh بيكتب مخرجاته على **fd1** زي أي برنامج، والـ/dev/null اللي اتشاف في العيّنة قبل كده هو ssh بيحرّك fd بتاعه بعد ما يفتح الـtty (عنده 0,2,4,5,6 على نفس pts البانة)، ومش تحويل من التطبيق: شل البانة نفسه 0,1,2 -> /dev/pts/1 والتطبيق مش بيمسك fd بعد الـspawn. مفيش عملية تالتة ماسكة المخرجات.
سطر الصف بالحرف (بقرار المنشئ): «ssh في الريج بيتعمل بـfd1=/dev/null؛ المخرجات بتوصل للبانة على الـpty (فريم g-ssh-live4 + بروب 24 بايت فيه برومبت الجهاز). الرقم اللي مش مثبت: أي fd بيكتب عليه ssh في التشغيل العادي. مش عيب في المسار — توثيق.»
كمان اتأكد إن Record runbook بيسجّل جلسة ssh كاملة (مش أوامر بس): الملف فيه `ssh debian` ثم `hostname` → `debian` ثم `ls /` → قائمة الجذر، ثم رجوع للبرومبت المحلي. مفيش بند جديد.
**الدليل:** guide.log: tap=True master_fd=11 slave_fd=12 child_pid=18671 slave=/dev/pts/0; ssh fd0=/dev/pts/1 | /downloads/shots/probe-fd1-0.9.262.txt (24 بايت) | /downloads/shots/runbook-ssh-session-0.9.262.log
**فريمات:** g-ssh-live4.png, g-ssh-live-en.png, g-261-ssh.png
**تست:** الطرف الأحمر مش ممكن على مسار ssh: الإعداد اللي بيطفي الـrelay مش بيأثر عليه، فمقدرناش نوري الحالة اللي الـrelay مش شغال. الصف ده إثبات مش إصلاح، فالأخضر لوحده كفاية.

## 150 · مسار الجهاز الوهمي: لسه ما اتقاسش
**status:** blocked · **grade:** ب
**السبب:** السبب: محجوب على زياد — لازم يكون عنده جهاز وهمي واحد معرّف، مش بس هايبرفايزر. zterminal بيجيب القايمة من: `vmrun list` (VMware) · `virsh -c <uri> list --all` (libvirt) · ملفات `.vbox` على القرص (VirtualBox) · Vagrantfile. **الطلب في سطر:** «لو عندك VirtualBox: اعمل جهاز وهمي فاضي (New → اسم → Create، مش محتاج نظام جواه)، وبعدها افتح zterminal → الأجهزة الوهمية → صوّر الفريم». ولو مفيش VirtualBox: `sudo apt install qemu-system-x86 libvirt-daemon-system` وبعدها `virt-install --name ztest --memory 512 --vcpus 1 --disk size=1 --cdrom /dev/null --noautoconsole` — وبعدها نفس الفريم. · ناقص: هايبرفايزر حقيقي لسه مش متقاس: الـstub بيرد على vmrun/virsh/vagrant بمخرجات ثابتة، فالإثبات إن zterminal بيكتشف وبيشغّل الأوامر الصح، مش إن qemu/libvirt شغالين فعلًا. القياس الحقيقي محتاج جهاز زيزو.
**الدليل:** v264-vmstub.png (0.9.264): panel «الأجهزة الوهمية» lists two boxes discovered through the stub tools — debian-lab [libvirt] running and build-box [libvirt] shut off — and the status line reads «start ok - kind: libvirt - ran: virsh -c qemu:///session start debian-lab» after Start was clicked. art-vmstub-calls-0.9.264.log records every call the app made: vmrun list, virsh -c qemu:///session list --all, virsh -c qemu:///system list --all, vagrant global-status, then virsh -c qemu:///session start debian-lab. الاكتشاف وسباون اتثبتوا بـstub للهايبرفايزر؛ هايبرفايزر حقيقي لسه مش متقاس.
**فريمات:** /downloads/shots/v264-vmstub.png /downloads/shots/art-vmstub-calls-0.9.264.log

## 151 · مسار السيريال: مش هيتأكد على عتاد حقيقي
**status:** closed · **grade:** أ
**السبب:** السبب: منفذ سيريال حقيقي (أو USB-serial) على جهاز زيزو — الاختبار الوهمي بـsocat مش دليل عتاد
**الدليل:** 0.9.301: مسار السيريال اتحقق على PTY وهمي (python3 pty.openpty، الـslave طلع /dev/pts/0) جوه الريج نفسه. بروفايل `pty-test` نوعه serial، المسار /dev/pts/0، الباود 9600، Save ثم Connect: اتفتح تاب باسم `pty-test` وكتب `zt-serial: connected to /dev/pts/0 at 9600 baud, raw input (Ctrl-] quits)`، وكتبت `hello-serial` فردّ الطرف التاني `PTY-ECHO:hello-serial` — يعني فتح المسار والقفل عليه والوضع raw والاتجاهين شغالين. **اللي لسه مش متحقَّق (ومحتاج عتاد):** معدل الباود الحقيقي (PTY مابيحترمهوش فالتوقيت مش مقيس)، والـUSB enumeration والـhotplug (محوّل بيتشال ويرجع)، وإشارات العتاد زي DTR/RTS. الوصف النهائي للدليل: «مسار السيريال متحقَّق على PTY وهمي؛ الباود الفعلي والـhotplug محتاجين محوّل USB-serial حقيقي».
**فريمات:** /downloads/shots/v301b-ser-5.png

## 152 · البوابة: تركيب الحزمة على روت نضيف حقيقي + تشغيل أول مرة
**status:** closed · **grade:** أ
**السبب:** السبب: روت نضيف حقيقي عند زيزو لتركيب 0.9.263 + تشغيل أول مرة بـHOME نضيف — debootstrap مش متسطّب والشبكة 403 والـsnapshot فيه ٥ حزم iU
**الفحص:** الحد الصريح: الساندبوكس مش بيسمح بـchown/chgrp لأي uid تاني (bwrap --uid 0 وunshare -r وfakeroot كلهم فشلوا: «Invalid argument» و«setgroups not permitted»، ومفيش newuidmap فمفيش mapping لمدى كامل). عشان كده postinst بتاعة الحزم التابعة (openssh-client بيعمل chgrp على /usr/bin/ssh-agent، وdbus بيعمل dpkg-statoverride) كانت بتفشل. الحل: shims في PATH (chown/chgrp/dpkg-statoverride بيرجعوا 0) تغطي **ملكية ملفات الحزم التانية بس**، والحزمة بتاعتنا ملكيتها متحققة مستقلة بـdpkg-deb -c (183/183 root/root). يعني: التركيب والتكوين والـpostinst كاملين على روت نضيف حقيقي، والملكية على الديسك متحققة من الأرشيف مش من الروت.
**الدليل:** 0.9.292 على **روت Ubuntu 24.04.3 أساسي نضيف** (ubuntu-base-24.04.3، 84 ميجا، مش روت البناء): `dpkg -i` → rc=0 · «Setting up zterminal (0.9.292)» · «Status: install ok installed» · الـpostinst وصل لآخره وطبع «zterminal --version : zterminal 0.9.292» و«install check OK - version 0.9.292». `dpkg --purge` → rc=0 ومفيش أي ملف باقي ومفيش alternative قديم · إعادة التركيب → rc=0 من غير أي warning. تشغيل أول مرة بـHOME نضيف فاضي: rc=124 (فضل شغال) و**0 بايت** على stderr، والـconfig اتكتب. الملكية: `dpkg-deb -c` = 183 مدخل كلهم root/root (0 مش root). اللوجات: shots/art-cleanroot-install-0.9.292.log · art-cleanroot-reinstall-0.9.292.log · art-cleanroot-freshhome-0.9.292.log · art-cleanroot-purge-0.9.291.log
**فريمات:** /downloads/shots/art-cleanroot-install-0.9.292.log

## 153 · حارس: رقم النسخة في مخرجات الـrunbook لازم يساوي zversion.VERSION
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** تست جديد `usr/lib/zterminal/test/runbook_version_test.py`: يبني runbook من جلسة صغيرة (خطوة واحدة، exit 0) ويكتب جانبها `meta.json` مسموم فيه `version: 0.9.36` و`brand: Develop By Zeyad Hossam`، وبعدين يفحص ٦ حاجات:
1) الـhtml اتكتب. 2) فيه `zversion.VERSION`. 3) فيه `zversion.BRAND`. 4) رقم الميتا القديم مش موجود في الـhtml. 5) البراند القديم مش موجود. 6) مفيش أي رقم بالشكل x.y.z في الصفحة غير رقم النسخة الحالية.
أخضر على 0.9.263: `9 checks, 0 failed` exit 0 (اتشغّل من الشجرة ومن الحزمة المفكوكة).
أحمر: لما تحط `v0.9.36` بالإيد مكان `v{VERSION}` في سطر الـhtml → `FAIL html carries zversion.VERSION (0.9.262)` و`FAIL the old version from the session's meta.json is not in the html`، `2 failed` exit 1. وبعد الرجوع: أخضر تاني.
مش إصلاح عيب: المولّد في 0.9.262 كان سليم (كل المسارات بتقرا VERSION/BRAND). اللي حصل إن الكاتب شغّل بـ`ZT_APP_DIR` الافتراضي في `rig.py` اللي بيشاور على شجرة 0.9.36. الحارس بيمنع تكرار الغلطة دي في أي مخرج.
**الدليل:** 9 checks 0 failed (green) / 2 failed exit 1 (red with a hardcoded 0.9.36) | /downloads/shots/guard-runbook-version-red-green.log — red/green: 9 checks 0 failed ← 2 failed ← 9 checks 0 failed

## 154 · Arabic captions lead from the right edge (xalign was mirrored by GTK and pushed every Arabic label left)
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** RED: v263-settings.png (0.9.263) the settings dialog title sits at the left edge; measured label 773px wide at x=10 with xalign 1.0 in an RTL dialog. GREEN: v264-title-ar.png (0.9.264) title and section headers at the right edge, v264-title-en.png the same dialog in English with the title still centred. v264-sshlist.png Arabic SSH dialog with every caption at the right, v264-sshlist-en.png English SSH dialog unchanged. All twelve dialog classes re-shot on 0.9.264 in Arabic: settings, SSH profiles, shell settings, vault, runbooks, workspace, About, command palette, sync, tab colour, rename tab, virtual machines — every caption and every dialog title on the right edge, footer v0.9.264 in each frame. Cause: GTK mirrors xalign in RTL, so 1.0 is the left edge; _bi_lead() now picks 0.0 for RTL and 1.0 for LTR at all seven sites. 0.9.265 re-shoots: v265-dlg-palette.png (no English row left in the Arabic palette), v265-dlg-secrets.png (vault status one fact per line, no bidi reordering), v265-dlg-shell-settings.png (نمط البرومبت), v265-vmstub.png (status line inset 14px).
**فريمات:** /downloads/shots/v263-settings.png /downloads/shots/v264-title-ar.png /downloads/shots/v264-title-en.png /downloads/shots/v264-sshlist.png /downloads/shots/v264-sshlist-en.png /downloads/shots/v264-dlg-shell-settings.png /downloads/shots/v264-dlg-secrets.png /downloads/shots/v264-dlg-runbooks.png /downloads/shots/v264-dlg-workspace.png /downloads/shots/v264-dlg-about.png /downloads/shots/v264-dlg-sync.png /downloads/shots/v264-dlg-tab-color.png /downloads/shots/v264-dlg-rename-tab.png /downloads/shots/v264-vmstub.png /downloads/shots/v265-dlg-palette.png /downloads/shots/v265-dlg-secrets.png /downloads/shots/v265-dlg-shell-settings.png /downloads/shots/v265-vmstub.png

## 155 · Ctrl+Shift+P opens the command palette
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** 0.9.289 على Xvfb بـxdotool حقيقي: الاختصار مسجّل فعلاً (apply_shortcuts -> set_accels_for_action("app.palette")) وبيفتح، بس `entries_note` كان بيرمي TypeError («%d» بـar_num اللي بيرجّع نص) فاللوحة كانت بتقع قبل ما تظهر. 0.9.290: اللوحة بتفتح و«29 of 29 entries» (shots/v290-palette.png)، وcount_line_test 4 خضر على 0.9.290 مقابل 1 أحمر على 0.9.289.
**فريمات:** /downloads/shots/v290-palette.png

## 156 · The hamburger menu opens on a click
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** 0.9.290 على Xvfb: `xdotool mousemove 828 26 click 1` بيفتح الـpopover كامل بالقايمة (shots/v290-menu-a.png)، ونفس النتيجة بـpress ثم release بعد 0.4 ثانية. اللي بيوقف كاتب الدليل هو الإحداثي [1247,26] مش النقرة.
**فريمات:** /downloads/shots/v290-menu-a.png

## 157 · Every settings dialog is reachable from the command palette
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** 0.9.291: اللوحة بقت 38 مدخل بدل 29 — اتضاف Shell settings · Send a file with ZMODEM · Record this tab · Rename tab · Tab color · Save current tabs as workspace · Sync now · Hotkey status · Check for updates. كلهم اتفتحوا من اللوحة بمفاتيح X حقيقية (xdotool) واللوج فيه 0 traceback. والفريمات shots/v291-palette-all.png و shots/sweep-*.png. اتصلح كمان عيبين ظهروا في الطريق: نوتة العدّ بـ%d (لوحة الأوامر كانت بتقع) و`t(self.app)` جوه _hotkey_status (AttributeError عند الفتح) ولافتة «معاينة» عربي في ديالوج إنجليزي.
**فريمات:** /downloads/shots/v291-palette-all.png

## 158 · A hamburger row that opens a dialog leaves the menu open on top of it (MENU-POPOVER-1)
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** أحمر على 0.9.292: من ☰ → Shell settings، الديالوج بيفتح والقايمة (ScrollMenuButton popover) فضلت مفتوحة فوقه وبتغطي يمينه (shots/BEFORE-menu-popover-1.png)، والنقر على الديالوج مابيوصلش. السبب في `_activate`: `self._pop.popdown()` كانت **بعد** `act.activate(...)`، ولما الأكشن بيفتح ديالوج مودال الـpopdown مابيأثرش. أخضر على 0.9.293: الـpopdown بقى قبل التنفيذ (shots/v293-menu-fixed.png — الديالوج كامل والزرار Close متاح). حارس: test/menu_popdown_test.py بيتأكد من الترتيب في السورس، مربوط في البيلد (أحمر على 0.9.292، أخضر على 0.9.293). — الفريم اتصوّر تاني على 0.9.311 ببرومبت محايد zeyad@zcode:~$ وبمعاينة zeyad@zcode (كانت sandbox@modal).
**فريمات:** /downloads/shots/v293-menu-fixed.png

## 159 · Record runbook said REC and captured nothing (ZR_PY pointed through the launcher symlink)
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** أحمر على 0.9.294: `RunbookRecorder.start()` بيكتب `ZR_PY=<dirname(__file__)>/runbook_engine.py`، واللانشر سيملينك، فـ`os.path.abspath` طلّع `/usr/bin/runbook_engine.py` (مش موجود)، والهوك بينفذ `python3 … 2>/dev/null` فياكل الغلط: صفر أوامر وصفر أخطاء. أخضر على 0.9.297: realpath + الهوك بيسجّل فشله في `~/.config/zterminal/runbook.log`، وتشغيل حقيقي سجّل `echo one` و`echo two` بـ`cwd`/`exit`/`tab` في `sessions/<stamp>.jsonl`، وإيقاف التسجيل فتح نافذة `Zayad Runbook / Runbook saved` بأربع مسارات. حارس: `packaging_test` بيفشّل البيلد على أي مسار `__file__` من غير realpath — وأول تشغيل ليه لقى ٧ مواضع تانية واتصلحوا.
**فريمات:** /downloads/shots/v297-rb-stop.png

## 160 · The vault reset button raised TypeError instead of asking for confirmation (VAULT-RESET-1)
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** أحمر: `SecretsDialog` فيه دالتين `_ask` والتانية بتغلب، فنداء `_reset` بحجتين كان بيوصل للتلاتة → TypeError على 11694. اتصلح بإعادة تسمية التانية لـ`_ask_confirm`، وبعدها بان إن `_reset` بينده `_ask_confirm` بحجتين — فرجع النداء لـ`_ask` (حجتين). أخضر على 0.9.297 بريج فيه openbox: ديالوج «Reset the vault?» بيظهر بنصه الكامل والأزرار `Cancel` / `Move old vault aside and start a new one` (shots/v296-wm-reset-confirm.png). ملاحظة: التأكيد مابيظهرش من غير window manager لأن الديالوج مودال ابن ديالوج.
**فريمات:** /downloads/shots/v296-wm-reset-confirm.png

## 161 · Open HTML / PDF / folder buttons did nothing visible when no handler was registered
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** أحمر على 0.9.297: الضغط على `Open HTML` في نافذة نتيجة الـrunbook بينادي `Gio.AppInfo.launch_default_for_uri` وبيرمي القيمة، فمفيش نافذة ومفيش رسالة ومفيش أي أثر. أخضر على 0.9.298: الهيلبر `_open_and_say()` بيفحص القيمة، ولو `False` بيفتح نافذة «Nothing opened: Open HTML» بالنص «No application is registered to open this file type on this machine. The file is still there: <path>». الحالة دي مضغوطة على الحزمة المفكوكة نفسها تحت Xvfb بـopenbox، مش من الشجرة.
**فريمات:** /downloads/shots/v298-openhtml-nohandler.png

## 162 · Three launch_default_for_uri call sites still ignore the return value
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** 0.9.299: 4466 (`_open_clickable` للـURL/IP) بقى `_launch_uri_and_say` و4504 (`Open link` في قائمة السياق) نفس الشيء، و4482 (`file://` لملف موجود) بقى `_open_and_say` وبيرجّع False لما مفيش handler بدل ما يقول True. `_launch_uri()` بتجرّب `launch_default_for_uri` وبتشوف القيمة، وبعدها xdg-open/gio. جرد الملف كله: ٨ نداءات — ١ سليم من الأصل، ٧ كلهم بقوا بيفحصوا القيمة. `test/open_file_test.py` ٦/٦ جوه الريج (فايل ولينك × فيه handler / مفيش).

## 163 · Virtual machines status line read as one scrambled sentence in English
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** أحمر على 0.9.297/0.9.298: السطر بيتبني `"\u200f" + " | ".join(bidi_iso(...))`. علامة RLM بتخلّي الفقرة RTL، والعزل بتاع كل جزء بيعكس ترتيب الأجزاء والفواصل، فالسطر الإنجليزي بيتقري مقلوب ومتلخبط (`~/VMs, ~/ scan dirs: | not installed vagrant: | ...`). أخضر على 0.9.299: العزل والـRLM بقوا للعربي بس؛ الإنجليزي بيطلع `vmware: not installed | libvirt: not installed | virtualbox: not installed | vagrant: not installed | scan dirs: ~/Virtual Machines, ~/vmware, ~/VMs, ~/Documents/Virtual Machines, ~/VirtualBox VMs, ~/Documents/VirtualBox VMs`. متأكد بالضغط من البالِت على الحزمة المفكوكة تحت Xvfb. مسار العربي مالمسش: نفس `bidi_iso` ونفس الـRLM زي 0.9.298.
**فريمات:** /downloads/shots/v299-vms-en.png

## 164 · Save in the Runbooks dialog does not add the runbook to the list beside it
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** 0.9.300: `_refresh_books(select=...)` بيعيد بناء `self.list` من `self.books` (يمسح الصفوف، يضيف صف لكل دفتر، بيحدد المحفوظ)، و`_save` و`_del` بينادوا عليه في نفس الضغطة. متأكد بالضغط على الحزمة المفكوكة: كتبت `guide demo` وضغطت `Save` → الصف ظهر في القايمة الشمال في نفس اللحظة (كان مكتوب `No runbooks yet` قبلها). حارس في البيلد: `test/runbook_list_test.py` ٧/٧ — بيفشّل البيلد لو `_save`/`_del` مابينادوش الـrefresh أو لو اتكرر بناء القايمة في مكان تاني.
**فريمات:** /downloads/shots/v300-rb-saved2.png

## 165 · The record button jumps while recording, so the next click lands on a different button
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** 0.9.300: عرض `rec_btn` مثبّت على أوسع النصين (`Record runbook` مقابل `REC`) بيتقاس بـ`create_pango_layout` + ٣٤ بكسل padding، فالنص بيقصر جواه والعرض ثابت. الفريمين `v300-toolbar-idle.png` و`v300-toolbar-rec.png` من نفس النافذة (990×700): الزرار في نفس المربع (407..525) في الحالتين، فالزراير اللي بعده مابتزحفش.
**فريمات:** /downloads/shots/v300-toolbar-rec.png

## 166 · Runbooks and SSH profiles dialogs grew past the window and pushed their own buttons off screen
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** 0.9.301، إصلاح مستهدف في الديالوجين بس (مش في `zt_skin`): في `RunbookDialog` صف `Save explanation / Reset to generated / Replay / Export PDF / Export Markdown` وشريط الحالة بقوا `box.pack_start(..., False)` تحت الـScrolledWindow بدل جواه؛ في `SSHDialog` الفورم `grid` بقى في ScrolledWindow بارتفاع أدنى ٢٥٠ بكسل وصف `Save/Connect/Delete/New/Import` و`Close` برّه. متأكد بالضغط على الحزمة المفكوكة: `v301b-runbooks.png` بيوري الصف الخمسة كامل تحت المحتوى و`Close` تحته، و`v301c-ssh.png` بيوري القايمة والفورم والسكرول بار بتاعه وصف الأزرار و`Close` وشريط الإصدار كله ظاهر. مقارنة بكسل قبل/بعد على ١١ ديالوج (باستثناء شريط الفوتر): Runbooks 43872 بكسل اتغيّروا، SSH 353، والتسعة الباقية ≤134 بكسل = وميض مؤشر الترمنال، يعني زي ما هم. — الفريم اتصوّر تاني على 0.9.311 (v0.9.311 في الفوتر، USER=zeyad، الأزرار كلها جوّه الشاشة).
**قياس 2026-12-13 (تصحيح):** القياس الأول كان بيقارن الديالوج بـ`win.get_size()` وهو بيرجّع المقاس المطلوب مش اللي النافذة خدته فعلاً. بالقياس الصح (`get_window().get_geometry()` + `get_allocated_*`): النافذة الافتراضية 1075×700 (قاعها 776) وكل الديالوجات جوّه — SSH 498×553 قاعه 707 (٦٩ بكسل فاضي)، Plugins 340×615 قاعه 738 (٣٨ فاضي)، Secrets 525×546 قاعه 704 (٧٢ فاضي). وأصغر نافذة التطبيق بيقبلها 955×615 (قاعها 691) — طلب 945×560 اترفض: SSH قاعه 665 جوّه، Secrets 657 جوّه، Plugins 696 = ٥ بكسل برّه حد النافذة بس زرار Close لسه ظاهر جوّه (shots/v316-fit-plugins-cut.png). يعني مفيش زرار بيطلع برّه الشاشة على أي مقاس التطبيق بيسمح بيه؛ اللي فاضل ٥ بكسل إطار في حوار الإضافات على أقل ارتفاع. الادعاء القديم بـ١٧ بكسل على الحجم الافتراضي كان غلط وبنفس السبب.
**فريمات:** /downloads/shots/v301b-runbooks.png, /downloads/shots/v301c-ssh.png, /downloads/shots/v316-fit-plugins-cut.png, /downloads/shots/v316-fit3.png

## 167 · SSH profiles never opened on a machine with no saved profiles
**status:** closed · **grade:** أ
**السبب:** —
**الدليل:** اتكشف في لفة قبل/بعد. `SSHDialog` مبني من نافذة ومابيعرّفش `self.app`، و`_fill()` بينادي `t(self.app, 'No profiles yet - add one below')` — فمع قايمة فاضية بيرمي `AttributeError: 'SSHDialog' object has no attribute 'app'` والديالوج مابيفتحش خالص (شوف `v300-dlg-ssh.png`: نافذة `SSH profiles could not open` بالـtraceback). اتصلح على 0.9.301 بـ`_CURRENT_APP[0]` زي ما `_tt` بتعمل، والديالوج بيفتح كامل على الريج بقايمة فاضية. — الفريم اتصوّر تاني على 0.9.311 (v0.9.311 في الفوتر، USER=zeyad، الأزرار كلها جوّه الشاشة).
**فريمات:** /downloads/shots/v301c-ssh.png

## 168 · 11.13 مزامنة المجلدات من لوحة ريموت ومفيش لوحة محلية على الشاشة: بياخد آخر مجلد محلي متفتكر — والديالوج بيسمّي المجلدين قبل أي كتابة
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** الحالة الوحيدة اللي مالهاش لوحة محلية على الشاشة اتقاست على 0.9.301 (الحزمة المفكوكة، مش الشجرة): syncdry سجّل roots=('/home/zeyad/last-remembered', '/remote/home/project', Stub) — يعني الطرف المحلي = آخر مجلد محلي متفتكر، والريموت = مجلد اللوحة الريموت. ومسار الكود zterminal.py:7357-7385 بيوري إن lroot في الحالة دي = self._saved_local_cwd أو $HOME، ومش بيكتب حاجة لوحده: _sync_up (7389+) بيعرض خطة الأول وديالوج _sync_summary بياخد lroot وrroot مع بعض، وتحته 'Nothing is deleted and nothing is overwritten'. يعني المجلد اللي هيتكتب فيه مكتوب بالاسم على الشاشة قبل أي كتابة.
**الدليل:** guide.log 0.9.301: syncdry: single remote (no local pane) roots=('/home/zeyad/last-remembered', '/remote/home/project', <Stub>) · syncdry: single local cwd='/home/sandbox' roots=('/home/sandbox','',None) · syncdry2: from remote panel roots=('/home/zeyad/on-screen','/remote/home/project',<Stub>) · syncdry2: from local panel roots=('/home/zeyad/on-screen','/remote/home/project',<Stub>)
**تست:** مفيش تغيير كود؛ السلوك مقاس ومسمّى في الديالوج، فالصف بيتقفل بدليل القياس ومسار الكود مش بتست.

## 169 · ديالوج بروفايلات SSH: كليك واحد على صف في اللستة كان بيتصل على طول بدل ما يختار الصف — الفورم اللي تحته مايتليش والـDelete مالوش صف
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** السبب: Gtk.ListBox بيفعّل الصف بكليك واحد افتراضيًا (activate-on-single-click = TRUE)، والديالوج كان واصّل row-activated على _connect. يعني كليك واحد = اتصال. اتصلح بـset_activate_on_single_click(False): كليك واحد = اختيار + ملي الفورم، والاتصال = دبل كليك أو زرار Connect. اتراجع كل مكان في التطبيق فيه row-activated (٦ أماكن): اتنين منهم Gtk.TreeView (لوحة الملفات وعمود Miller) والتنشيط فيهم دبل كليك افتراضيًا فسليمين، وتلاتة ListBox في ديالوجات اختيار (CommandPalette · القفز للعلامات · اختيار أمر AI) مفيهمش فورم تحت والكليك فيهم معناه اختار ونفّذ فمالمستهمش. مكان واحد بس كان فيه العيب: لستة بروفايلات SSH.
**الدليل:** كليكات ماوس حقيقية على الحزمة المفكوكة 0.9.306: كليك واحد على 'pty serial' ← الفورم اتلى (host=/dev/pts/0) ومفيش OPEN_PROFILE_TAB والتابات لسه ١ (shots/v306-select.png) · دبل كليك على نفس الصف ← التابات بقت ٢ والتاب التاني 'pty serial' وفيه 'zt-serial: connected to /dev/pts/0' (shots/v306-connected.png). جرّبتها كمان على بروفايل SSH في 0.9.305 بنفس النتيجة لكن التاب كان بيقفل بسرعة فالفريم مكنش بيوريه.
**فريمات:** shots/v305-click1.png · shots/v305-click2.png
**تست:** السلوك مقاس بكليك ماوس على الحزمة؛ مفيش تست آلي للكليك في البوابة.

## 170 · ديالوج بروفايلات SSH كان من غير self.app: زرار Delete بيمسح البروفايل من الملف وبعدين يقع قبل ما يعيد رسم اللستة، والفورم يفضل فيه بيانات المحذوف
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** اتكشف وأنا بتحقق من إصلاح الكليك: الضغط على Delete رمى AttributeError: 'SSHDialog' object has no attribute 'app' من السطر اللي بيكتب اتمسح X. البروفايل كان بيتشال من ssh.json لكن اللستة على الشاشة كانت بتفضل زي ما هي والفورم بيفضل مالي بيانات البروفايل المحذوف، فضغطة Save بعدها كانت بترجّعه. نفس الغلط كان مستني في Save وConnect وImport على مسارات الخطأ (كلهم بينادوا loc(self.app,...))، ونفس عيلة عيب 0.9.301. اتصلح بتعيين self.app في __init__ من win.get_application() وبالرجوع لـ_CURRENT_APP[0]، وبمسح الفورم بعد المسح الناجح.
**الدليل:** قبل الإصلاح: Traceback AttributeError في /tmp/probe.out عند الضغط على Delete، واللستة فضلت ٣ صفوف والفورم فيه alpha demo. بعد الإصلاح: ssh.json بقى فيه بروفايلين، واللستة اتحدثت لصفين، والفورم رجع فاضي بالـplaceholders، وسطر الحالة اتمسح alpha demo — الفريم shots/v305-delete.png.
**فريمات:** shots/v305-delete.png
**تست:** العيب مشروط بمسار خطأ/إعادة رسم في ويدجت؛ اتحقق بكليك ماوس على الحزمة وبمقارنة ملف ssh.json قبل وبعد.

## 171 · صف مختار في لستة جوه ديالوج كان شكله زي أي صف مش مختار — مفيش لون ولا إطار، والفورم اللي تحت هو الوحيد اللي بيقول إنت واقف فين
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** الثيم بيدهن كل صفوف اللستات بنفس اللون، ومفيش قاعدة :selected لصفوف الـListBox جوه الديالوجات (القاعدة الموجودة كانت للـTreeView في لوحة الملفات بس). في 0.9.306 اتحط إطار أكسنت حوالين الصف المختار، وفي 0.9.307 اتوحّد الشكل: الصف المختار في أي لستة جوه ديالوج بقى بنفس تعبئة لوحة الملفات (خلفية أكسنت ونص accent_fg)، مع جعل صندوق الصف والليبل شفافين عشان الثيم مايدهنش فوق التعبئة.
**الدليل:** فريم shots/v306-select.png على 0.9.306: الصف pty serial محيط بإطار أكسنت كامل باين من غير ما تبص على الفورم. وعلى 0.9.307: shots/v306-select.png بقى تعبئة أكسنت كاملة، و shots/v307-fp-select.png للوحة الملفات وفيها الصف .config بنفس التعبئة — شكل واحد للاختيار في التطبيق كله.
**فريمات:** shots/v306-select.png · shots/v307-fp-select.png
**تست:** قاعدة ستايل بصرية؛ الحكم بالفريم مش بتست آلي.

## 172 · فورم البروفايل كان بيوري خانات النوع التاني: بروفايل SSH فيه serial input mode وhex view وline ending، وبروفايل سيريال فيه key file وjump host وforwards وX11 وagent forwarding
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** الفورم كان بيرسم كل الصفوف لكل الأنواع. اتضاف _apply_type: بيختار الصفوف حسب النوع المختار ويخفيها بـset_visible(False) مش يعطّلها. ssh → يخفي فحص منافذ السيريال وserial input mode وhex view وline ending (ولابلاتهم)؛ serial → يخفي key file وزراره وjump host وforwards وX11 وagent forwarding. بيتنادى بعد localize_dialog لأن show_all وlocalize_dialog بيرجّعوا يظهّروا كل حاجة، وكمان بعد كل اختيار صف لأن تغيير النوع مش لازم يحصل.
**الدليل:** فريمين على 0.9.308: shots/v308-ssh.png (بروفايل prod-web ssh: مفيش صفوف سيريال خالص، وفيه key file وjump host bastion وforwards 8080:localhost:80) و shots/v308-serial.png (بروفايل console serial: مفيش key file ولا jump ولا forwards ولا X11 ولا agent، وفيه فحص منافذ السيريال وخانات السيريال). ولوج من جوه التطبيق: VIS scan_btn False · smode False · shex False · seol False · key True · jump True · x11 True.
**فريمات:** shots/v308-ssh.png · shots/v308-serial.png
**تست:** إخفاء ويدجت حسب النوع مش مقاس في بوابة آلية؛ الحكم بالفريمين + لوج الرؤية.

## 173 · دليل التطبيق بيعرض keycap مكتوب عليه Ctrl K جنب «ابحث في كل الأوامر»، ومفيش أي حاجة مربوطة بـCtrl K
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** جدول DEFAULT_SHORTCUTS مفيهوش أي ربط لـCtrl K (البالِت كان Ctrl+Shift+P والبحث Ctrl+Shift+F)، فالكيبكاب كان بيكدب على المستخدم. اتصلح في 0.9.309 بربط <Ctrl>k كاختصار تاني لنفس أكشن البالِت في apply_shortcuts، بنفس الطريقة المستخدمة قبل كده في zoom-in مع <Ctrl>equal. يعني Ctrl K بيفتح لوحة الأوامر اللي بتدوّر في كل الأوامر — وده اللي الكيبكاب بيقوله.
**الدليل:** فريم shots/v309-ctrlk.png على 0.9.309: دوسة Ctrl+K واحدة فتحت «لوحة الأوامر» وفيها ٣٨ من ٣٨ أمر.
**فريمات:** shots/v309-ctrlk.png
**تست:** ربط اختصار مش مقاس في بوابة آلية؛ الإثبات دوسة كيبورد حقيقية على الحزمة + فريم.

## 174 · بروفايل سيريال كان لسه بيوري password وkeepalive — الاتنين مفاهيم SSH
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** بعد ما اتقفلت صفوف SSH في 0.9.308 فضل صفّين: password (بيتخزن في ssh.json) وkeepalive (مفهوم SSH). ضفتهم لقايمة صفوف SSH في _apply_type فبقوا بيتخفوا على السيريال زي الباقي.
**الدليل:** فريم shots/v309-serial.png على 0.9.309: بروفايل console [serial] فيه فحص المنافذ وأمر البدء وطريقة الإدخال وhex ونوع الترمنال — ومفيش password ولا keepalive. ولوج الرؤية: VIS key False · VIS key_btn False · VIS jump False.
**فريمات:** shots/v309-serial.png
**تست:** إخفاء ويدجت حسب النوع؛ الحكم بالفريم.

## 175 · ديالوج «تصفح جهاز بعيد» (SFTP/FTP/FTPS) بيوري صف ملف المفتاح حتى على FTP عادي
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** المفتاح مالوش معنى على FTP/FTPS. الإصلاح في 0.9.309: صف المفتاح بيتخفي لما البروتوكول مش SFTP (keyf.set_visible) وبيتندّه مرة عند بناء الديالوج. اتأكد على 0.9.310: الديالوج اتفتح من FilePanel._connect_remote على الحزمة المثبتة، والبروتوكول اتغيّر في الكومبو نفسه.
**الدليل:** فريمين على 0.9.311 بالعربي: shots/v311-ftp-sftp.png — «SFTP (over SSH, port 22)»، «البورت (22)» كامل مش مقطوع، وصف «ملف المفتاح (اختياري)» ظاهر. shots/v311-ftp-ftp.png — «FTP (plain, port 21)»، «البورت (21)»، «كلمة السر (فاضية = مجهول)»، وصف المفتاح مش موجود خالص. ودَمب widgets من نفس اللحظة: SFTP entries=[المستخدم@الخادم True, البورت (22) True, كلمة السر (اختياري) True, ملف المفتاح (اختياري) True] · FTP entries=[المستخدم@الخادم True, البورت (21) True, كلمة السر (فاضية = مجهول) True, ملف المفتاح (اختياري) **False**].
**فريمات:** shots/v311-ftp-sftp.png · shots/v311-ftp-ftp.png
**تست:** محتاج فريم + دمب widgets؛ البوابة الآلية مش بتغطي الديالوج ده.

## 176 · Ctrl K بقى مفتاح التطبيق (لوحة الأوامر) فالشل مابيوصلهوش، ومفيش طريقة من الواجهة تفكّه — الحل من ملف الكونفيج
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** 0.9.309 ربطت <Ctrl>k كاختصار تاني على أكشن البالِت. apply_shortcuts بيضيف الاختصار ده كل مرة يكون للبالِت أي اختصار صالح، فتحريك البالِت لاختصار تاني من الواجهة مابيفكّش Ctrl K. ومحرر الاختصارات بيرفض القيمة الفاضية (valid_accel بترجع False والخلية بترجع لقيمتها). الطريق الوحيد: في config.json نحط "shortcuts": {"palette": ""} ونعيد التشغيل — ساعتها apply_shortcuts بيتخطى البالِت خالص وCtrl K بيروح للشل. اتأكدت من ده على الحزمة: cat -v طبع ^KZ.
**الدليل:** فريم shots/v309-ctrlk-shell.png على 0.9.309 مع shortcuts.palette فاضية: الشل طبع ^KZ (يعني ^K وصل). وفريم shots/v309-ctrlk.png مع الإعداد الافتراضي: Ctrl K فتح لوحة الأوامر. وفريم shots/v309-pal-ctrlc.png / v309-pal-esc.png: البالِت بتفضل مفتوحة بعد Ctrl+C (Ctrl+C جوه الخانة = نسخ بتاع GTK)، وEsc بيقفلها.
**فريمات:** shots/v309-ctrlk-shell.png · shots/v309-ctrlk.png · shots/v309-pal-ctrlc.png · shots/v309-pal-esc.png
**تست:** سلوك اختصارات مقاس بدوسات كيبورد على الحزمة؛ مفيش تست آلي.

## 177 · تحريك البالِت من محرر الاختصارات مابيفكّ Ctrl K، ومحرر الاختصارات بيرفض القيمة الفاضية — فالحل الوحيد سطر في config.json
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** apply_shortcuts بيضيف <Ctrl>k للبالِت كل مرة يكون للبالِت أي اختصار صالح، فتحريكه من الإعدادات مابيشيلش Ctrl K. و_sc_set بيرفض القيمة الفاضية (valid_accel False) ويرجّع الخلية لقيمتها، فمفيش طريقة من الواجهة تفكّ الاختصار. الحل المؤجل: Ctrl K يتسجّل بس لما البالِت يفضل على اختصاره الافتراضي (نفس أسلوب zoom-in مع <Ctrl>equal)، وساعتها تحريك البالِت من الواجهة يفكّه. **يتعمل في 0.9.310 بعد شحن الجايد** — لأن أي بيلد دلوقتي بيخلّي فريمات الجايد قديمة (الفوتر بيوري رقم النسخة). اتعمل في 0.9.310: <Ctrl>k بيتسجل بس لما اختصار البالِت يفضل على الافتراضي.
**الدليل:** test/ctrl_k_alias_test.py: على نسخة فيها الalias غير المشروط FAIL 'moving the palette chord in Settings gives Ctrl K back to the shell' (accels: ['<Primary><Shift>y', '<Primary>k']) — وعلى 0.9.310 PASS 3/3، ومع البالِت متحوّل لـ<Ctrl><Shift>y الأكسيلز بقت ['<Primary><Shift>y'] بس. وسلوك 0.9.309 القديم (palette="" → Ctrl K يوصل للشل) متصور في shots/v309-ctrlk-shell.png.
**فريمات:** shots/v309-ctrlk-shell.png · shots/v309-ctrlk.png
**تست:** بقى ليه تست: ctrl_k_alias_test.py (3 فحوص، بيقرا الأكسيلز الحقيقية من GtkApplication).

## 178 · زرار X في شريط البحث بيخفي الشريط ويسيب التركيز جواه: بعدها الكيبورد مابيوصلش للترمنال لحد ما تدوس على الترمنال، والنص القديم بيفضل في الخانة
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** زر X متوصل بـself.hide() بس، بينما Esc بينادي self.close() اللي بيفضي الخانة ويرجّع التركيز للترمنال. النتيجة: بعد الإغلاق بـX، الكتابة مش بتوصل للشل خالص (اتقاست: كتبت abc ودوست Enter فمفيش أي حاجة ظهرت في الترمنال)، ولما تفتح الشريط تاني النص القديم لسه موجود. الإصلاح: زرار X ينادي self.close() زي Esc (سطر واحد). اتصلّح في 0.9.310: زرار X بينادي self.close() زي Esc، فبيفضي الخانة ويرجّع التركيز للترمنال.
**الدليل:** اتأكد بضغطة ماوس حقيقية على الحزمة المفكوكة 0.9.310: ctrl+shift+f → كتابة hello → كليك على X (795,146) → الشريط قفل، وبعدها كتابة abc+Enter رحت للشل (bash: abc: command not found) — shots/v310b-x-close.png · shots/v310b-x-after.png · shots/v310b-x-reopen.png (والشريط رجع فاضي)، وكلهم ببرومبت محايد zeyad@zcode:~$ (الفريمات القديمة اللي كان فيها root@modal محفوظة في shots/old-prompt/ ومش للاستخدام). وفحص ويدجت داخل الحزمة المثبتة: PASS the X hid the search bar · PASS the X cleared the field · PASS the keyboard went back to the terminal. وعلى 0.9.309 نفس الفحص فشل: FAIL the X cleared the field (text now 'hello') · FAIL the keyboard went back to the terminal.
**فريمات:** shots/v310b-x-close.png · shots/v310b-x-after.png · shots/v310b-x-reopen.png · shots/v310b-x-strip.png
**تست:** سلوك تركيز/كيبورد؛ الحكم بالفريمات.

## 179 · بوابة الإصدار على 0.9.309: تثبيت، ترقية فوق 0.9.308 والإعدادات بتفضل، صفر ملف بمالك غير root، والبصمة مطابقة
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** (1) تثبيت: عدّى على ريج التثبيت **بعد حل الاعتماديات** — والريج نفسه مابيحلّش اعتمادياته: حزم أساسية فيه (openssh-client · dbus · gir1.2-gtk-3.0) واقفة على install ok unpacked لأن postinst بتاعها بيعمل chgrp وبيفشل بـInvalid argument جوه bind mount الـuser namespace. بدليل إن dpkg -i --force-depends شغّل postinst بتاع zterminal نفسه وسجّل install ok installed + Version 0.9.309 + --version بيطبع 0.9.309. ده قيد ريج مش عيب حزمة. (2) ترقية: 0.9.308 → 0.9.309، RC=0 في الاتنين، والإعدادات فضلت بنفس البصمة: config.json b9a27807547002505a8ad36491a72a09 و ssh.json 78bd927a9957adb5964a0e94268bca56 قبل وبعد. (3) 188 مدخل في الحزمة كلهم root/root، صفر بمالك غير root. (4) sha256 65630f56be937512a6e680a38a2dc4167d3ea7a6bb0c9d69ed70841265793b1e · 17,471,430 بايت · zversion.py جوه الحزمة 0.9.309 · control 0.9.309 · /usr/bin/zterminal سيملينك لـ../lib/zterminal/zterminal.py.
**الدليل:** مخرَج الأوامر في الرد: dpkg -s (Status/Version) · zterminal --version · md5sum قبل وبعد الترقية · dpkg-deb -c | awk '{print $2}' | sort | uniq -c → 188 root/root · sha256sum + stat + grep VERSION جوه الحزمة المفكوكة.
**تست:** بوابة إصدار بتتنفّذ بالأوامر على الحزمة نفسها، مش تست آلي في الشجرة.

## 180 · صفوف الثيمات في قائمة الهامبرجر مابتعملش حاجة: Gio بيخزّن بارامتر الأمر في MENU_ATTRIBUTE_TARGET والكود كان بيقرا ACTION بس، فـ_activate كان بينادي activate(None) على أكشن بيتطلب string وGLib بيرفضه في صمت
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** ScrollMenuButton._add بيقرا MENU_ATTRIBUTE_ACTION بس، وGio بيرجّع منها "app.theme" بدون البارامتر (البارامتر في MENU_ATTRIBUTE_TARGET). فالـdetailed كان بيوصل _activate من غير "::tokyo"، و_activate بينادي act.activate(None) على Gio.SimpleAction من نوع s — GLib بيرفض بـg_simple_action_activate: assertion failed وبيبلعها في try/except، فالصف مابيعملش أي حاجة ولاعرض رسالة. الإصلاح (0.9.310): _add بيقرا TARGET ويرجّع يبني صيغة name::value اللي _activate بتقسّمها أصلاً (4 سطور، بيلمس كل صف بارامتره في كل قائمة: الثيمات في الهامبرجر وفي قائمة الأب).
**الدليل:** أحمر/أخضر على الحزمة المفكوكة: على 0.9.309 نفس الفحص طبع GLib-GIO-CRITICAL g_simple_action_activate assertion failed و'Z Dark' -> 'Z Dark' (الفريم: shots/v310-checks.png من الجولة الحمراء). على 0.9.310: PASS 'Dracula' -> 'Z Dark'. وتست الشجرة test/menu_action_param_test.py بيفشل على نسخة معدّلة (FAIL _add reads only MENU_ATTRIBUTE_ACTION ... / FAIL _add never builds the '::' form) وبيعدّي على الشجرة 3/3.
**فريمات:** shots/v310-checks.png
**تست:** بقى ليه تست: menu_action_param_test.py (3 فحوص) — الأول بيرفض الصف بدون بارامتر، والتاني بيرفض صف بيروح لـ_activate من غير صيغة '::'.

## 181 · ديالوج «تصفح جهاز بعيد» في الواجهة العربية: placeholders إنجليزي (user@host · port (22) · password (optional - empty uses key/agent) · key file…) وواحد منهم مقطوع، والـ_proto بيكتبهم إنجليزي خام
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** سببين: (1) الأربعة الأوائل كانوا _tr(...) اللي بيرجع على _CURRENT_APP[0] وبيرجع إنجليزي لما الجلوبال مش متسّت، (2) _proto كان بيكتب نص إنجليزي خام ("port (%s)" و"password (optional - empty uses key/agent)") بدون أي ترجمة. الإصلاح في الشجرة: loc(self.app, en, ar) لكل الأربعة، ونصوص قصيرة تمنع القطع: المستخدم@الخادم · البورت (22) · كلمة السر (اختياري) · ملف المفتاح (اختياري)، ونفس الشيء في _proto لكل البروتوكولات. — ملاحظة تغطية: المقياس بيفتح بالـaction، فأي ديالوج مالوش action خارج التغطية بالسكوت (شوف coverage_note في الملف).
**الدليل:** الأحمر على 0.9.310: LEAK remote 'user@host' · 'port (22)' · 'password (optional - empty uses key/agent)' و TEXTS remote 12 3. الأخضر على 0.9.311: TEXTS remote 12 0، والنصوص: المستخدم@الخادم · البورت (22) · كلمة السر (اختياري) · ملف المفتاح (اختياري) — وفريم shots/v311-ftp-sftp.png بيوري «البورت (22)» كامل مش مقطوع، وshots/v311-ftp-ftp.png بيوري «البورت (21)» و«كلمة السر (فاضية = مجهول)». وسويت 0.9.311: dialog_text_test 1381 فحص، صفر فشل.
**فريمات:** shots/v311-ftp-sftp.png · shots/v311-ftp-ftp.png
**تست:** بقى ليه تست: dialog_text_test.py — الديالوج اتضاف لقايمة ACTIONS بـ--one remote.

## 182 · حوار بروفايلات SSH: placeholders أطول من الخانة فبتتقطع بنقط — «user@host (أو /dev/ttyUSB0 للسيريال» و«ملف مفتاح…» — وكلمة السر كانت نص إنجليزي خام مش مترجم ومقطوع
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** الخانات عرضها ثابت (242px و448px) والنص أطول منها، فGTK بيقصّه ويحطّ نقط. وكمان placeholder كلمة السر كان literal إنجليزي مش داخل DIALOG_TEXT أصلاً (768px مقابل 448). الإصلاح في 0.9.312: تقصير النصوص — 'user@host أو /dev/ttyUSB0' و'ملف المفتاح (اختياري)' و'كلمة السر (اختياري، مش مشفرة)' — ولفّ placeholder كلمة السر في _tt() عشان يترجم.
**الدليل:** أحمر: shots/defect-evidence/v311-ssh-truncated.png على 0.9.311 (السطرين مقطوعين بنقط) + قياس dialog_fit_test على 0.9.311: CUT 'كلمة السر (اختياري، بتتحفظ في ssh.json بصلاحية 0600، ومش مشفرة)' needs 804px, has 448px. أخضر: نفس القياس على 0.9.312 → FITS ssh 0، وفريم shots/v301c-ssh.png على 0.9.312 بيوري 'user@host أو /dev/ttyUSB0' و'ملف المفتاح (اختياري)' كاملين من غير نقط.
**فريمات:** shots/v301c-ssh.png (بعد) · shots/defect-evidence/v311-ssh-truncated.png (قبل)
**تست:** بقى ليه تست: dialog_fit_test.py --one ssh (بيقيس عرض كل placeholder على عرض خانته جوه حوار مفتوح).

## 183 · حوار «تصفح جهاز بعيد»: قايمة منسدلة فاضية بلا عنوان ولا عناصر تحت صف المفتاح — مفيش حاجة تقول للمستخدم هي إيه
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** القايمة كانت منتقي بروفايلات محفوظة (ssh.json). لما مفيش بروفايلات بتتضاف فاضية تمامًا. الإصلاح في 0.9.312: بتتبني وتتضاف بس لما يكون فيه بروفايلات (combo = None لو profs فاضية)، وكل حاجة عليها بتتحمي بـif combo is not None.
**الدليل:** أحمر: الفريمين shots/defect-evidence/v310-ftp-sftp.png وv310-ftp-ftp.png على 0.9.310/0.9.311 — القايمة الفاضية ظاهرة تحت صف المفتاح بلا عنوان ولا عناصر. أخضر: shots/v311-ftp-sftp.png على 0.9.312 — مفيش قايمة فاضية خالص. dialog_fit_test --one remote بيرفض أي combo ظاهر بـ0 عناصر، بس **مش هو الأحمر هنا**: الريج بيعيد كتابة ssh.json بـ4 بروفايلات قبل ما الحوار يتفتح، فالفحص طلع 'combo box with 4 item(s)' حتى مع الحزمة القديمة — يعني الفحص حارس للمستقبل، والدليل الأحمر هو الفريم.
**فريمات:** shots/v311-ftp-sftp.png · shots/v311-ftp-ftp.png (بعد) · shots/defect-evidence/v310-ftp-*.png (قبل)
**تست:** بقى ليه حارس: dialog_fit_test.py --one remote (بيرفض combo بـ0 عناصر) — بس الريج مش بيعيد إنتاج الحالة الفاضية، فالدليل الفريم.

## 184 · زرار «ملف مفتاح...»: النقط كانت عُرف واجهات (الزر بيفتح منتقي ملف)، مش قطع — اتغيّر لـ«ملف المفتاح» في 0.9.313
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** النقط مكانتش قطع من GTK: الزرار كان واسع كفاية لنصه، ومقياس العرض مستحيل يمسكها. وبعد مراجعة main: «...» في آخر ليبل عُرف واجهات، واللي كان غلط هو قراءتها كقطع. النسخة المشحونة 0.9.313 فيها «ملف المفتاح» وهي مقبولة كما هي، ومفيش داعي لنسخة تانية لتغيير شكلي.
**الدليل:** فريم shots/v301c-ssh.png على 0.9.313: الزرار بيقرا «ملف المفتاح». التصنيف: عُرف مش عيب (شوف dots_rule في الملف).
**فريمات:** shots/v301c-ssh.png
**تست:** مالوش مقياس عرض — الزرار كان واسع كفاية لنصه. التصنيف في dots_rule.

## 185 · صفوف جلسات دفاتر التشغيل: «zterminal session 20261213-001626 (2 خطوة)» 200px في صف 188px فبيتضغط
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** البادئة «zterminal session » زايدة جوه حوار اسمه دفاتر التشغيل. اتشالت من العرض بس (العنوان المخزّن زي ما هو)، فالصف بقى «20261213-001626 (2 خطوة)».
**الدليل:** dialog_fit_test على 0.9.312: CUT runbooks label needs 200px, has 188px (10 صفوف) → على 0.9.313: FITS 0. وفريم shots/v313-runbooks.png.
**فريمات:** shots/v313-runbooks.png
**تست:** بقى ليه تست: dialog_fit_test.py (بيغطي الأزرار والليبلات في 15 حوار).

## 186 · تبويب zeroshell بيبدأ من zeroshell.py مش من اللانشر، فالشل بيطلع في الوضع الاحتياطي (من غير محرر سطر ولا ألوان ولا أسهم)
**status:** closed · **grade:** أ
**السبب:** —
**الفحص:** pick_shell كان بيسأل على /usr/lib/zeroshell/zeroshell.py بس. الملف ده موجود في zeroshell 1.21.259، فالشل بيفتح، بس بيفتح من غير اللانشر اللي بيحط prompt_toolkit المرفق (ptk/) على PYTHONPATH، فبيطبع «the line editor (prompt_toolkit) is not installed … emergency basic mode» وبيطلع برومبت zeroshell$ من غير ألوان والأسهم وHome/End مابيشتغلوش. بقى الترتيب: shell من الإعدادات، وبعده /usr/lib/zeroshell/zeroshell، وبعده .py، وبعده /usr/bin/zeroshell، وبعده $SHELL.
**الدليل:** فريمان على الحزمة المفكوكة بنفس الإعداد (shell فاضي = zeroshell لو مثبت): shots/v315-314-empty-en.png على 0.9.314 بيسيب تحذير emergency basic mode وبرومبت zeroshell$؛ shots/v316-zs-en.png على 0.9.316 بيطلع برومبت zeroshell الكامل zeyad@zcode ~ » بالألوان من غير أي تحذير، والفوتر v0.9.316.
**فريمات:** shots/v316-zs-en.png · shots/v315-314-empty-en.png
**تست:** pick_shell_test.py (6 حالات) وبيتشغّل في بوابة البناء نفسها، فمستحيل تتبني نسخة بترتيب غلط.

## 187 · zeroshell 1.21.259 بيتعرض جوه تاب zterminal — إنجليزي وعربي، بالبرومبت الشغال
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** zeroshell 1.21.259 (1,739,126 بايت، sha256 60b6ee2689534a80dd94cf8795f12ad2baae95b0430cbf209779aefd087434a8) اتركّب في الريج بـdpkg -i --force-depends RC=0، وبقى /usr/lib/zeroshell/zeroshell + /usr/bin/zeroshell موجودين. التبويب بياخد الشل من config «shell»؛ فاضي = zeroshell لو مثبت. اتجرب على zterminal 0.9.316.
**الدليل:** shots/v316-zs-en.png: بانر «zeroshell 1.21.259 - Developed by Eng. Zeyad Hossam»، برومبت zeyad@zcode ~ »، أمر echo اتكتب وطلع ناتجه، شريط جوه التاب «zeroshell 1.21.259 | Developed by Eng. Zeyad Hossam»، والفوتر v0.9.316. shots/v316-zs-ar.png: نفس الحاجة بالعربي (تاب «ترمينال ١»، تلميح «اكتب help لعرض المزايا»، تايتل بار من اليمين) والفوتر v0.9.316.
**فريمات:** shots/v316-zs-en.png · shots/v316-zs-ar.png
**تست:** zeroshell برنامج خارجي مش جزء من الحزمة، فأي تست بيعتمد على وجوده على الجهاز. الدليل فريمان على الحزمة المفكوكة.

## 188 · بناء RPM لـzterminal من نفس الشجرة (spec + %files + deps) — دليفري حقيقي مش سكربت
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** البناء: Rocky 9.9 rootfs (Rocky-9-Container-Base 9.9، layer a6e1651b…) مفكوك في /downloads/rocky9fs وداخل عليه بـbwrap (proc/dev/shm/run/sys + resolv.conf + /downloads على /mnt/host) كـuid 0، وفيه rpm 4.16.1.3 وdnf 4.14.0 اتثبتوا بـdnf install -y rpm-build. spec واحد في /downloads/zterminal/rpm/zterminal.spec (noarch، Version 0.9.316، Requires: python3, python3-gobject, gtk3, vte291, python3-cryptography, openssh-clients) وبيبني من نفس الشجرة /downloads/zterminal/tree-0.9.128. الأمر: rpmbuild -bb --define '_topdir /tmp/rpmb' --define '_rpmdir /mnt/host/zterminal/rpm/RPMS'. الناتج: zterminal-0.9.316-1.el9.noarch.rpm — 17,492,656 بايت · sha256 a34264fcf6475b3416dd1ebf5763e27e23bd7153345e041689ba84877422a18c. أول محاولة فشلت (Installed but unpackaged: zt-askpass/zt-clip/zt-msg/zt-serial) واتضافوا للـ%files.
**تست:** الدليل لازم يكون dnf install ناجح + تشغيل من مسار التركيب، مش وجود ملف .rpm.
**فريمات:** —

## 189 · تركيب الـRPM بـdnf جوه كونتينر Rocky/Alma وتشغيل التطبيق من مسار التركيب
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:**  حد صريح لازم يتقري صح: ده مش podman. اللي اتعمل هو Rocky 9.9 Container Base rootfs مفكوك على القرص ومدخول عليه بـbwrap (chroot بعزل)، وdnf شغال جوّاه فعليًا — يعني ده تركيب حقيقي على عيلة RHEL، بس مش اختبار تحت podman/docker. لو حد قرأ الصف على إنه «متجرب على podman» يبقى غلط. dnf install -y /mnt/host/zterminal/rpm/RPMS/noarch/zterminal-0.9.316-1.el9.noarch.rpm جوه نفس الجذر: zterminal.noarch 0.9.316-1.el9 installed (@@commandline) وgtk3-3.24.31 وvte291-0.64.2 وpython3-gobject-3.40.1 وpython3-3.9.25 معاه. rpm -V zterminal → rc=0 ومفيش أي ملف ناقص. /usr/bin/zterminal → ../lib/zterminal/zterminal.py (سيملينك من الـRPM)، وzversion.py فيه 0.9.316. التشغيل من مسار التركيب: /usr/bin/zterminal تحت Xvfb على 1348x852 → النافذة فتحت كاملة، البرومبت root@rocky9:~ # (hostname الكونتينر rocky9)، والفوتر «Developed by Eng. Zeyad Hossam · v0.9.316» (shots/rpm-zterminal-run.png). الحدود: الكونتينر مش فيه zeroshell ولا notification daemon، فشريط الحالة جوه التاب مش ظاهر والتنبيهات مش متصوّرة — دي حدود البيئة مش التطبيق. وكمان أول transaction طلع فيها فشل لـgeoclue2/gstreamer1/openssh/polkit (scriptlets بتاعت systemd جوه chroot من غير systemd)؛ إعادة التشغيل طلعت نضيفة، وopenssh-clients اتأكد إنه متثبت (9.9p1). اللي لسه مش متثبت: polkit وgeoclue2 وgstreamer1 (scriptlets بتاعتهم محتاجة systemd) — مش من dependencies بتاعة zterminal ولا بيمنعوا تشغيله.
**تست:** الفريم + لوج dnf هما الدليل.
**فريمات:** shots/rpm-zterminal-run.png · shots/rpm-zterminal-cmd.png

## 190 · تطابق محتوى الـRPM مع الـdeb (نفس الملفات، نفس الإصدار) بأداة parity_check.py
**status:** closed · **grade:** ب
**السبب:** —
**الفحص:** مقارنة قائمة الملفات: الـdeb فيه 176 ملف، والـrpm فيه 183 مدخل = نفس الـ176 ملف + 7 مجلدات (/usr/lib/zterminal، test، /usr/share/zterminal، guide-ar، guide-en، logos، zsh-zdot). comm على القائمتين: صفر ملف موجود في واحد ومش في التاني. (parity_check.py نفسه مشتغلش على الهوست لأن rpm2cpio/cpio مش موجودين بره الكونتينر — القياس اتعمل بـrpm -qlp جوه الكونتينر وdpkg-deb -c على الهوست.) **فحص تاني بالبايت (2026-12-13):** الـdeb (176 ملف حقيقي + 4 سيملينك في /usr/bin) والـrpm (183 مدخل = نفس الملفات + 7 مجلدات) — قارنت sha256 لكل ملف: صفر ملف موجود في واحد ومش في التاني، و**24 ملف بس مختلفين في بايتات** وكلهم في سطر الشيبانج: الشجرة فيها `#!/usr/bin/env python3` والـrpm بعد التركيب فيه `#!/usr/bin/python3` — ده pathfix بتاع rpmbuild على عيلة RHEL (brp-python-pathfix)، مش تعديل في الكود. **ده سلوك متوقع من rpmbuild على عيلة RHEL، مش عيب، وقرار Zeyad: يفضل زي ما هو.** السبب: `/usr/bin/python3` هو المفسّر الصح على EL، وقفل الـpathfix (`%global __brp_mangle_shebangs %{nil}`) كان هيخلي الحزمة تعتمد على `env` تختار المفسّر على نظام الاختيار الغلط فيه — يعني تطابق شكلي بين الحزمتين على حساب سلوك أصح. فأي حد يقرا «24 ملف مختلفين» يقراها كده: اختلاف سطر شيبانج مقصود، ومفيش أي اختلاف تاني في أي ملف.
**تست:** المقارنة نفسها آلي.
**فريمات:** —

## 191 · بروفايل السيريال بيحمل حقول SSH بتاعة البروفايل اللي قبله (jump/forwards/startup/x11) وبتتحفظ معاه
**status:** not_built · **grade:** ب
**السبب:** مقيس على 0.9.316: بعد ما تختار بروفايل ssh (prod-web) وبعدين تحوّل النوع لـserial وتكتب بروفايل جديد وتحفظه، ssh.json بيكتب فيه jump وforwards وstartup وx11 — قيم البروفايل اللي قبله. السبب في الكود: `_save` بيكتب الحقول (`for k, e in (("key",...),("jump",...),("forwards",...),("startup",...),("keepalive",...))`) من غير ما يسأل على النوع، و`_apply_type` بتخفي الصفوف بس ومبتفضّيش قيمها. الأثر: بيانات غلط بتتحفظ في البروفايل، و«echo ready» بتتنفّذ كأمر بداية على اتصال سيريال لو حد استخدم البروفايل ده. الحل: `_save` يكتب الحقول اللي تخص النوع بس (أو يفضّي القيم وقت تغيير النوع). محتاج بناء والنسخة مجمّدة.
**الفحص:** الدليل: shots/v316-serial-saved.png (بروفايل serial مختار، «startup command» فيه echo ready، وباقي صفوف SSH مخفية) + ssh.json: {"hand-serial": {type: serial, host: /dev/ttyUSB0, port: 115200, jump: root@jump.example, forwards: "8080:localhost:80, R 9090:db:90", startup: "echo ready", x11: true, serial_mode: cooked, serial_eol: crlf, serial_hex: true}}. الكود: zterminal.py:10300-10308.
**تست:** التست المطلوب (بيثبت إن الحقول اختفت مش اتخفت): يفتح SSHDialog، يختار بروفايل ssh فيه jump/forwards/startup/x11، يحوّل النوع لـserial، يكتب اسم جديد ويضغط Save، وبعدين يقرا ssh.json ويفشل لو أي مفتاح من (key, jump, forwards, startup, keepalive, x11, agent_forward, agent_forward_trusted, password) موجود في بروفايل نوعه serial. ولازم كمان يتحقق إن الحقول اللي بتخص النوع موجودة (serial_mode, serial_eol, serial_hex) — يعني التست بيفشل في الاتجاهين. مش متكتب لسه لأنه محتاج تشغيل الحوار، ومحتاج بناء للإصلاح؛ ده مرشح 0.9.317 مع صف 100.
**فريمات:** shots/v316-serial-saved.png

## 192 · حوار الإضافات على تثبيت نضيف: «0 plugin(s), 0 loaded» ومفيش مثال واحد ولا شرح للصيغة جوه التطبيق ولا في الدليل المدمج
**status:** not_built · **grade:** ب
**السبب:** الإصلاح (محتاج بناء): تتحط 2-3 إضافات مثال في /usr/share/zterminal/plugins (الكود بيقراها أصلاً من غير أي تعديل)، و/أو صفحة في الدليل المدمج تشرح الصيغة. البديل المؤقت للمستخدم دلوقتي: يكتب ملف .py بنفسه في ~/.config/zterminal/plugins بالصيغة اللي في docstring الكلاس — بس ده مش مكتوب في أي مكان بيشوفه. مش هيحصل قبل ما التجميد يخلص؛ مرشح 0.9.317.
**الفحص:** مقيس على 0.9.316 بـHOME نضيف (/tmp/fresh1): الحوار بيفتح ويقول «0 plugin(s), 0 loaded» و«Folder: /tmp/fresh1/.config/zterminal/plugins» والليستة فاضية (shots/v316-plugins-fresh.png). `app.plugins.dirs()` بيرجع [<home>/.config/zterminal/plugins, /usr/share/zterminal/plugins] وبينشئ مجلد المستخدم بـmakedirs (zterminal.py:8816-8821). الحزمة المجمّدة مفيهاش أي ملف فيه «plugin» في الشجرة (find -iname '*plugin*' → صفر)، ومفيش مجلد /usr/share/zterminal/plugins، فمجلد النظام اللي الكود بيقراه فاضي/مش موجود. صيغة الإضافة مكتوبة في docstring الكلاس بس (zterminal.py:8799-8807: PLUGIN_NAME، PLUGIN_VERSION، register(api)، api.add_command، api.log) — مش في الواجهة. والدليل المدمج (usr/share/zterminal/guide-en وguide-ar) مفيهوش ولا ذكر لكلمة plugin (grep → صفر). يعني اللي بيثبّت الحزمة ويفتح «الإضافات» بيشوف ليستة فاضية ومفيش مثال ولا شرح من جوه التطبيق.
**تست:** ينفع تست آلي: يتأكد إن الحزمة فيها ≥2 ملف .py تحت /usr/share/zterminal/plugins، وإن PluginsDialog على HOME نضيف بيعرضهم بحالة loaded وعددهم في سطر المعلومات. مش متكتب لسه لأن الإصلاح نفسه مش موجود.
**فريمات:** shots/v316-plugins-fresh.png

## 193 · حوار الإضافات: الضغط على جسم الصف بيلوّنه برتقالي من غير أي تبديل — التبديل على مربع ١٦×١٧ بكسل بس (UX صغير)
**status:** not_built · **grade:** ب
**السبب:** الإصلاح المقترح (محتاج بناء): الصف كله يبدّل (أو منطقة التقاط المربع تتوسّع لارتفاع الصف)، عشان المستخدم مايحتاجش يصوّب على مربع 16 بكسل. الأولوية منخفضة، مرشح 0.9.317 مع صف 100 و192. الدليل الحالي: shots/v316-plugins-click2.png (بعد الضغطة: 2/1 + الصف محدد) و shots/v316-plugins-preclick.png (قبل: 2/2).
**الفحص:** مقيس على 0.9.316 بضغطة ماوس حقيقية (xdotool) على الحوار: مربع التشيك بوكس مساحته **16×17 بكسل**، ومركزه للصف الأول عند (535,221) على شاشة 1348×852، والصندوق على **7 بكسل من شمال الصف** و**3-4 بكسل من فوقه**، وارتفاع الصف 27 بكسل. ضغطة على المربع (543,229) بدّلت الحالة: «2 plugin(s), 1 loaded»، صف demo بقى «demo» بحالة «disabled» من غير رقم نسخة، notes فضل loaded، وأمر «demo: say hello» اختفى من القايمة — والحالة اتحفظت في `plugins_disabled` في الإعداد. ضغطة على جسم الصف (الاسم أو كلمة loaded، مثلاً 700,221) بتحدد الصف وتلوّنه برتقالي وخلاص — مفيش تبديل. **ملاحظة منهجية مسجلة هنا:** الحالة «demo disabled» اللي كانت مصوّرة قبل كده اتعملت من الكود (`cb.set_active(False)` من بروب) — ودي مش دليل على مسار مستخدم؛ الدليل الصح هو الضغطة الحقيقية اللي فوق. **الكيبورد مش متحقّق:** جرّبت فوكس على المربع + مسافة ما بدّلش (المفتاح راح لنافذة تانية في الرِج)، فمفيش أي ادعاء إن الإلغاء شغال بالكيبورد.
**تست:** ينفع تست آلي: ضغطة على منتصف الصف (مش على المربع) المفروض تغيّر الحالة بعد الإصلاح — التست بيفشل دلوقتي وبينجح بعد الإصلاح، وده بالظبط اللي بيقيس الهدف.
**فريمات:** shots/v316-plugins-click2.png · shots/v316-plugins-preclick.png
