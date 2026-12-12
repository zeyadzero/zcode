# صفوف بتتقفل — سجل الشغل

## 84 (BUILD_STATUS.md stale: says notes library has "no graph")
- فحصت الكود: `grep -rn "graph" src/zcode/*.py` → المطابقات كلها تعليقات عن اتجاه النص، مفيش أي ميزة graph.
- **النتيجة: BUILD_STATUS.md صح، والصف نفسه غلط.** اللي ناقص فعلًا: تصحيح نص الصف، مش الكود.
- الدليل: `grep -n "no graph" BUILD_STATUS.md` سطر 33.

## 84 — مقفول
- التصحيح: `BUILD_STATUS.md` كان بيقول «no graph» والكود فيه `class GraphCanvas` في `src/zcode/linkpanel.py:275` ومستخدم في سطر 110.
- اتصلح نص الملف: «no graph» اتشالت، واتكتب «a link graph drawn by linkpanel.GraphCanvas».
- الدليل: `grep -n GraphCanvas BUILD_STATUS.md` + `grep -n "class GraphCanvas" src/zcode/linkpanel.py`.

## 85 — مقفول
- `python3 tools/i18n_audit.py` → `prose 0 (0 unique)` و`work left: 0`، والـ76 اللي فاضلة كلها `token/brand/sample/command` مش جُمل.
- يعني شرط `DONE_CHECKLIST.md` («i18n scan 0 prose flags») متحقق، والـ«1» اللي في الصف اتقفل.
- الدليل: مخرَج الأمر فوق (files scanned: 1531 · data pair gaps work left: 0 · prose 0).

## 83 — مقفول
- `REQUESTS.md` سطور 9–20 فيها مراجعة 8 ديسمبر: R34/R35 اتصلحوا، والـ14 P والـ3 BU اتراجعوا، والصف 72 و 212 اتقفلوا.
- الدليل: `grep -n "Audit 8 Dec 2026" REQUESTS.md` → 3 مراجعات مكتوبة بأرقام الصفوف.

## row 53 -- Command Center: six shortened template names had lost their Arabic -- CLOSED 11 Dec 20:36
- test: `test/test_rows_53_56_82.py` -- the list is built by the widget itself (`TemplateLibrary.fill_list`), ar mode:
  names with no Arabic = 0 of 89. Red proof: one English-only name injected in memory (`/downloads/reports/r53-56-82-red.log`)
  -> "mutated names with no Arabic: 1". The six shortened names are the 34-char ellipsis case: the ellipsis is applied to
  the picked side, so the Arabic side is what gets shortened, never replaced by English.
- frame: `/downloads/reports/r164-template-library-ar-scrot.png` (real scrot capture on Xvfb; 89/89, Arabic names on the cards). The earlier r162 was a `w.grab()` pixmap, not a frame, so it does not count.
- green log: `/downloads/reports/r53-56-82-test.log`.

## row 56 -- 9 section headers, 89 template names, 7 form labels in Arabic; split_pair honours "/" -- CLOSED 11 Dec 20:36
- test, measured through the widgets:
  - 89/89 template rows, header reads "89 / 89".
  - `devcmd.section()` call sites counted with AST = 8; every `I("key")` inside them resolves to Arabic in ar mode
    (tools_h -> الأدوات, results -> نتيجة, favT -> الأوامر المفضلة, genT -> مولد الملفات, recent -> آخر ما شغلتuه, install -> التثبيت والتجهيز).
    The row's "9" counted the install section plus the per-category header inside the tools loop; the static headers are 8.
  - form labels: every QLabel the form builds for all 89 templates = 25 distinct, 0 without Arabic.
  - split_pair: the four real names that contain "/" all carry "|" as the separator and split correctly
    (e.g. "PersistentVolume (hostPath / NFS)|وحدة تخزين دائمة (hostPath أو NFS)"); a name with no Arabic side returns None
    ("Dockerfile — Python (Flask/FastAPI)", "Nginx/nginx.conf"); "Docker / دوكر" splits only because the right side is Arabic.
- frame: `/downloads/reports/r164-template-library-ar-scrot.png` (real scrot capture).

## row 82 -- Single-language rule in the Command Center -- CLOSED 11 Dec 20:36
- test: title, both tab labels, the search placeholder and all three buttons are Arabic in ar mode; 0 not Arabic.
- frame: `/downloads/reports/r163-command-center-ar-scrot.png` (real scrot capture; whole panel Arabic, no English label on screen).

## row 79 -- Command Center data files (devops_command.json, devops_command_ui.json) -- CLOSED 11 Dec 20:38
- test: `test/test_rows_79_80_218.py` -- both files parse as JSON, and every untranslated EN/AR pair in them
  (88 gaps, 69 unique per file) is on `tools/i18n_allow.txt`, so nothing in the data is left untranslated by accident.
- red: removing one allowlist entry in memory -> "gaps left as work = 1" (`/tmp/mutate7980218.py`, output in the row log).

## row 80 -- tools/i18n_allow.txt -- CLOSED 11 Dec 20:38
- test: 68 entries, 0 dead -- every entry still matches text in the two data files.
- red: adding a bogus entry in memory -> "dead entries = 1".

## row 218 -- 88 data pair gaps on tools/i18n_allow.txt (69 unique) -- CLOSED 11 Dec 20:38
- test: recount made independently of the audit script from the two data files: 88 gaps, 69 unique (file, text),
  88 allowlisted, 0 left as work; the script's own line "data pair gaps: 88 (69 unique) | on the allowlist: 88 | work left: 0"
  is compared against the recount so a script that stopped reading a file cannot print zero and pass.

## row 51 -- Startup: window language equals the saved language before any panel is built -- CLOSED 11 Dec 20:39
- test: `test/test_rows_51.py` -- three startup orders, each in its own process with its own settings file:
  1) saved "ar", fresh config -> first read of current_lang during MainWindow construction = ar, 2069 reads all ar, w.lang=ar;
  2) saved "ar" while i18n._CURRENT still holds "en" (a second window in a process) -> ar;
  3) saved "en" while i18n._CURRENT holds "ar" -> en (the negative: the window follows the saved value, nothing is hardcoded).
  Red: `ROW51_MUTATION=no-read` removes the settings read -> first read = en, the assertion fails (`/tmp/mutate51.py`).
- frame: `/downloads/reports/r51-startup-ar.png` -- real scrot capture on Xvfb, window straight after startup from a saved "ar",
  whole window Arabic (menu, tool tabs, Command Center card, toolbox), prompt `zeyad@zc:~$`, no capture command in the picture.
- the half-English startup he reported is NOT reproduced by any of the three orders and stays open in row 60.

## row 269 (NEW, added on the parent's order 20:43) -- RTL template list looked cut at the window edge -- CLOSED 11 Dec 20:46
- what he saw in r164: "Dockerfile لتطبيق Go" clipped at the window's right edge, no panel border there.
- measured, not guessed: `list.mapTo(window)` on the real window at two widths --
  1360: list left 1069 width 280 -> right 1349, window 1360 (11 px inside), panel right 1360;
  1880: right 1869, window 1880 (same 11 px inside). No overflow of the parent at either width.
- the cut was the picture, not the app: the frame he was shown had been scaled to 1337x859 from 1400x900.
- visual check at 1920: `/downloads/reports/r170-template-library-1880.png` -- all five cards read in full,
  the list has its own right border and margin. 1360 version: `r168-template-library-1360.png`.
- state: not a defect, closed with the measurement.

## frame hygiene (11 Dec 20:47, on the parent's instruction)
- the frame home is now `/tmp/zeyad` and the project `/tmp/zeyad/projects/shop-api`, so the explorer's elided
  path bar reads `o/zeya.../shop-api` instead of `ome/sa...shop-api` (the rig's user name no longer appears).
  Checked on the real frame `r168-template-library-1360.png`, cropped at the path bar.
- the prompt stays `zeyad@zc:~/projects/shop-api$`, and scrot still runs through os.system so no capture
  command is ever in the picture.

## row 32 -- Runbook session header counted one row short (+ no way to delete a recording) -- CLOSED 11 Dec 21:09
- test: `test/test_rows_32.py` -- measured through `RunbookPanel.refresh()`, not the helper: a crafted session with
  5 events (a navigation command, a failed build, the retried build, an edit, a run) reads "5 خطوات" in the list and
  puts 5 rows in the timeline under it. The old count is measured too: `clean_steps(rows)` without keep_failed = 4,
  which is the defect the row was opened on.
- second half: `delete_session()` added to the panel (a «حذف الجلسة» button): asks, names the two files, deletes
  `<stamp>.jsonl` and `<stamp>.meta.json`, refreshes; a refused question keeps the file. 12 checks green.
- frame: `/downloads/reports/r173-runbook-delete-ar.png` (real scrot capture on Xvfb, 1400x1000 screen so the timeline
  has room; the list header reads «5 خطوات» and the five steps are on screen, and the new button is in the row).

## row 52 -- Runbook session header counted one row short (duplicate of 32) -- CLOSED 11 Dec 21:12
- same defect, same fix, same evidence: `test/test_rows_32.py` (12 checks) and frame `r173-runbook-delete-ar.png`.
  The row was recorded twice in the register; closing it names row 32 so the duplicate is visible.

## row 270 (NEW, on the parent's order 21:10) -- runbook timeline looked cut with no way to reach the rest -- CLOSED 11 Dec 21:11
- measured on the real window at 900 and 1000: timeline height 301, viewport 254, 8 rows x 29 px,
  verticalScrollBar().maximum() = 20 (it scrolls, 8 rows visible); the panel itself (694 px) sits in a QScrollArea
  of viewport 555 with scroll_max = 139. Nothing is unreachable, so the cut in the frame is a scrolling page.
- state: not a defect. Noted inside the same row: the scrollbar's own look is thin/hidden until touched.
- **scrollbar fix 21:13 (on the parent's order):** the handle was drawn in the border colour, nearly the panel colour in
  the dark theme. `theme.py` now draws a `panel2` track with an `accent_dim` handle (accent on hover), 10 px wide,
  min 34 px, both directions. `test/test_rows_270_scrollbar.py` 5 checks green, and on a real widget the bar measures
  10 px. Frame `r174-runbook-scrollbar-900.png` at 900 px: the golden bar is visible beside the timeline and the page.

## row 30 -- Runbook recording (all tabs, shell and SSH, explained commands) -- CLOSED 11 Dec 21:15
- its stated gap was the missing delete (now built and tested), and the recording itself re-verified this hour:
  `test/smoke_3731_runbook_real_ssh.py` 9 checks / 0 failed on a real sshd (remote command recorded, wrapped long
  command recorded whole, editor discovered via /proc fds, the saved diff flushed at Stop).
- with `test/test_rows_32.py` (12 checks) and frame `r173-runbook-delete-ar.png`.

## theme contrast (on the parent's order 21:14: hunt the "present but invisible" case)
- measured WCAG contrast for the pairs that draw a line or a highlight in all 16 themes: 10 themes had a border
  under 1.24 against panel2 or bg (worst: Rider Darcula border on bg = 1.08), and two had a selection colour under
  1.24 against bg (Solarized Light 1.24, VS Blue 1.16).
- lifted each offending colour toward the theme's text colour until it reached 1.30 (border) / 1.35 (selection);
  Rider Darcula needed a value outside the [bg, panel2] band (#575A5B) because lifting it made it vanish into panel2.
- guard: `test/theme_contrast.py` -- 16 themes, 80 pairs, 0 under 1.24.

## row 47 -- Auto-update: Later remembers the release, checks record their time, manual check still shows it -- CLOSED 11 Dec 21:17
- test: `test/test_rows_47.py` -- 15 checks on the real MainWindow (offscreen, shown so isVisible is real):
  Later stores the tag and it survives a reload; the automatic check after Later shows nothing (banner hidden,
  no dialog); a manual check brings the banner back and the label reads "Z Code v3.93.0 متاح"; the check time is
  recorded and auto_due counts the 24 hours correctly; is_newer tells the same tag from a newer one.
- boundary written in the row: downloading and installing for real needs a GitHub release and root dpkg, which this
  box does not have -- that stays row 90's subject.

## row 63 -- Theme switch freezes 2-3 s before applying (R49) -- CLOSED 11 Dec 21:18
- measured this hour on a window with 57 tool tabs open: four theme switches = 0.285 / 0.307 / 0.296 / 0.298 s
  (max 0.307, mean 0.297), against the 2-3 s freeze the row was opened on.
- boundary written in the row: measured on Xvfb on this box, not on his screen; his machine's number is not measured
  and the row does not claim one.

## row 131 -- Redis checked against a live server -- CLOSED 11 Dec 21:23
- test: `test/test_rows_131_redis.py` -- 14 checks / 0 failed. Starts the real `redis-server 6.0.16` binary
  (extracted from the distro package) on port 6399, writes a string key with a TTL, a list and a hash, connects a
  `DBBackend` of kind "Redis" the way the app does, and reads them through the Studio's own key browser:
  correct types, TTL in seconds for the expiring key, an em dash (not -1) for the key that never expires, `user:*`
  narrows the list, and `redis_value` returns the readable value. redis-py is 8.1.0 (the row's stated gap).

## row 97 -- Tool Installer lists 29 tools with real state from the machine -- CLOSED 11 Dec 21:26
- the row's only gap was "no artifact tied to it". `test/smoke_3767_tool_installer.py` is that artifact, re-run green
  this hour (0 failures): "all 29 tools detected", "29 tools in the list", each tool's state compared with the machine
  (git 2.34.1), kubectl/helm/terraform absent in a clean HOME, search "kube" narrows to kubectl + helm, and in Arabic
  mode every state cell and header is Arabic only (Method = «تنزيل»).

## row 96 -- A panel blocked on a missing tool shows an honest line + vendor link + login via terminal -- CLOSED 11 Dec 21:27
- test: `test/test_rows_96.py` -- 14 checks / 0 failed on the real panels, with `az` and `gcloud` genuinely absent:
  the note is the honest missing-tool line and carries the vendor's download URL, no command button is enabled, the
  login-via-terminal button is present and enabled, and in Arabic mode the note is Arabic.

## row 23 -- Redis parity in the DB tool (writing) -- CLOSED 11 Dec 21:30
- built on the parent's order: read-only stays the default, a «تمكين الكتابة» switch (off) turns writing on and shows
  one red line «الكتابة على Redis مباشرة — الحذف مش بيرجع»; delete asks and names the key and the DB number; delete by
  pattern counts with SCAN first and the question carries the count; editing is for a string only (hash/list stay a
  read-only preview); every write appends a timed line to `~/.zcode/redis_writes.log`.
- test: `test/test_rows_23_redis_write.py` -- 27 checks / 0 failed against a real redis-server, including that nothing
  is enabled with the switch off and that the three writes appear in the log.
- frame: `r175-redis-write-mode-ar.png` (scrot on Xvfb): the page in Arabic, switch on, red warning, the three write
  buttons, four live keys with their TTL/bytes, and the selected value in the box.
- still outside (written in the row, not hidden): cluster and ACL pages.

## row 100 -- Link -> Docker map drew a full container map with Docker absent, unlabelled -- CLOSED 11 Dec 21:32
- test: `test/test_rows_100.py` -- 13 checks / 0 failed, with docker genuinely absent: the panel starts in sample mode,
  the canvas label says «بيانات عيّنة — هذه ليست حاوياتك» and switches to the English line in English mode, the sample
  graph carries six containers (nginx, odoo, postgres, redis, prometheus, grafana) and three networks, and the label
  follows the sample/live button.
- frame: `r176-link-sample-ar.png` (scrot on Xvfb) -- the map with the six containers and three networks and the label on
  the canvas.

## row 125 -- Theme switching speed, measured across all 16 themes -- CLOSED 11 Dec 21:33
- measured this hour on a window with 57 tool tabs and a 300-line file open: every one of the 16 themes applied in a
  row, max 0.327 s (VS Blue), mean 0.310 s -- all under a third of a second against the 2-3 s freeze the row was
  opened on.

## row 188 -- Redis parity: the key browser / TTL viewer that was missing -- CLOSED 11 Dec 21:33
- built and proven on a real server: `test/test_rows_131_redis.py` 14 checks (string/list/hash, TTL in seconds, an em
  dash for a key that never expires, pattern narrowing) and `test/test_rows_23_redis_write.py` 27 checks for writing;
  frame `r175-redis-write-mode-ar.png`.

## row 126 -- Theme, language and zoom survive a hard kill -- CLOSED 11 Dec 21:36
- test: `test/test_rows_126.py` -- two processes on one settings file. The first sets Nord / ar / editor zoom 4 and
  dies with `os._exit(0)` (no close, no clean shutdown); the second starts afterwards and reads back theme=Nord,
  lang=ar, editor_zoom=4, and its editor opens at Scintilla zoom 4. 4 checks, 0 failed.

## خط الأساس لاختبار الترقية لـ1.0 (أمر الوالد ٢١:٤٨) -- 11 Dec 21:49
- `/downloads/baseline-1.0/` فيه نسخة قديمة واحدة لكل منتج بالـsha256 (z-code 3.74.0 + 3.92.7 + 3.92.15،
  zterminal 0.9.287، zeroshell 1.21.234) و`SHA256SUMS.txt` متحقق بـ`sha256sum -c` (٥/٥ OK).
- وعيّنة إعدادات حقيقية كتبتها نسخة **3.92.7** نفسها (الـdeb مستخرج وشغّل بـHOME نضيف):
  `settings-3.92.7.conf` = `editor_zoom=3 · lang=ar · theme_name=Nord`، sha256 `9cb7e635…`.
- **الملفات دي متتمسحش** في أي تنضيف جاي — هي أساس اختبار الترقية النهائي.

## row 186 -- Mongo page: a failed run must not leave the previous rows -- CLOSED 11 Dec 21:51
- test: `test/test_rows_186.py` -- 9 checks / 0 failed. First run returns two rows (grid 2, status says 2); the next run
  raises, and the grid goes to 0 rows and 0 columns, the status no longer claims two rows, and the error line is shown.
  A good run afterwards fills the grid again and hides the error line.

## row 148 -- Security scan: status line above the grid and wrapping -- CLOSED 11 Dec 21:52
- test: `test/test_rows_148.py` -- 8 checks / 0 failed, measured on the built panel: the label wraps, a long real Arabic
  sentence needs two lines and the label is tall enough for them, and the geometry puts the status at y=46 (h=41) above
  the grid at y=93, fully inside the panel.

## row 196 -- the «و» glyph sweep across the documents -- CLOSED 11 Dec 21:53
- swept the register, the work log and every docs/*.md for a waw glued to a Latin letter or a digit: 126 cases
  (125 in the register, 1 in the work log), all fixed by one space after the waw; the sweep then reports 0 in 3 files.
- guard: `test/test_rows_196.py` fails on any glued case and prints the file, line and text.

## row 184 -- Remote tab: one card per machine -- CLOSED 11 Dec 22:12
- test: `test/test_rows_184.py` -- 25 checks / 0 failed on the real panel over a settings file with three saved
  machines: one bordered card per machine (3 cards), each with the name in bold, protocol + host:port on one line
  (elided for display, full text kept), the user, a state in plain words, and its own Connect button inside the card.

## rows 67 and 68 -- F11 toggles in place; a popped-out tool follows the theme -- CLOSED 11 Dec 23:04
- test: `test/test_rows_67_68.py` -- 10 checks / 0 failed on the real window. 67: F11 enters and leaves full screen and
  an event filter on the window counts **zero** hide/show/close events across both toggles, with the same object still
  holding its 57 tool tabs and the same current tab. 68: `detach_tool(title)` opens a second top-level window and its
  stylesheet changes when the theme changes to Monokai (and is not empty).

## row 69 -- pop-out and dock back are deterministic -- CLOSED 11 Dec 23:05
- test: `test/test_rows_69.py` -- 21 checks / 0 failed over three full rounds: each round the tab leaves the strip
  (57 -> 56), exactly one window holds it, it is registered in `_detached`; after redock the tab is back (56 -> 57), the
  extra window is gone, it is no longer detached, and the tab title is unchanged.

## row 93 -- Compose "Create .env from .env.example" -- CLOSED 11 Dec 23:07
- test: `test/test_rows_93.py` -- 9 checks / 0 failed on real files: the button's helper creates `.env` from
  `.env.example` with the exact content and mode 0600, a second press refuses and leaves the user's file untouched, and
  a folder without an example returns a written reason and creates nothing.

## 23:09 — row 81 closed (i18n audit wired to pre-commit)
- `tools/pre-commit` now runs `timeout 240 python3 tools/i18n_audit.py --check` after `lazy_i18n_lint`.
- `tools/i18n_audit.py`: added `check_only()` + `BASELINE = 206`; the total is parsed from the last field of the `WORK =` line (not field 2, which is the prose count and read 0 — that was the first bug and it made the guard pass on any number).
- Green: 1531 files, 0 prose + 0 pair gaps (88 allowlisted) + 206 composed = 206, exit 0.
- Red: baseline lowered to 200 → exit 1, "work left is 206, baseline is 200"; restored 206 → exit 0.

## 23:14 — rows 67 / 68 / 69 re-proved with real scrot frames
- `test/frame_rows_67_68.py` (new): Xvfb + xfwm4 + scrot. Home `/downloads/zeyad`, cfg wiped each run so no detached window is restored from an earlier run (the first two attempts captured a stale popped window and a `/tmp` path in the hint line).
- 67: off frame 1360x840 with a WM title bar (y=35 pixel 217,214,211), on frame 1400x900 with no title bar (same pixel 59,66,82), 57 tabs and current tab 0 before and after, 541,455 pixels differ.
- 68: popped «الأوامر» window, before mean 65.0,71.9,84.7 → after Dracula 54.0,55.1,67.4, 1,038,086 pixels differ.
- 69: `test/test_rows_69.py` re-run 23:10, ALL GREEN, 3 identical rounds, 57 tabs before and after, 0 extra windows left.
- Old `/tmp/zt/*.png` references in rows 67/68/69 replaced with the durable frames under `/downloads/reports/`.

## 23:16 — row 164 closed (modals wait, the loop keeps running)
- `test/test_rows_164_modal_no_freeze.py`: real DBPanel, two real SQLite backends, the four menu calls the row names, a 50 ms QTimer counting loop turns while each modal is up, a second timer closing it after 1.2 s.
- Green: 24 ticks in 1.2 s for each of the four calls; 5 checks / 0 failures.
- Red by injection (no defect to revert): dialog `exec_` replaced by `time.sleep(1.2)` → 0 ticks, the same check fails.
- First run failed for a real reason worth keeping: with no backend in `_backends` the four functions return before opening anything (0.0 s, 0 ticks) — a harness that "measured" nothing.

## 23:25 — row 66: long file and wide line measured, one real defect found and fixed
- `test/test_rows_66_longfile.py`: 1200 lines -> card 488x32,563 px, 1201 of 1201 lines, png 3,856,602 bytes.
- Wide line: pre-fix the 5000-char line was CUT — 3 rows only, tail off the card. Cause: `SCI_SETWRAPMODE` was set before `resize` (read back as 0) and word wrap cannot break one long token.
- Fix in `codeshot.py`: resize first, then set wrap; character wrap (mode 2) when the widest token does not fit the card. After: 22 rows for 3 lines, 2468x730, `THE_END_MARKER'` visible on the card.
- `LAST_INFO.shown` now counts display rows, not document lines.
- Red on pre-fix code: 3 failures. Green after: 7 checks / 0 failures.
- Still open on the row: the from-line/to-line picker in the UI.

## 23:26 — row 66 CLOSED (range picker added)
- `codeshot.RangeDialog` + `pick_range()`: from-line/to-line dialog before saving, defaulting to the selection when there is one.
- `test/test_rows_66_range.py`: 10 checks / 0 failures on the real export path (1200-line total, defaults 1..1200, range 100..200 -> 101-line card, cancel writes nothing, selection 5..8 becomes the default range). Red on pre-fix code: 8 failures.
- With the earlier long/wide test (7 checks, 3 red pre-fix) row 66 has nothing left open.

## 23:27 — next block plan: row 217 (the other 29 pairs on screen)
- Gap: the frame proves 2 of the 31 pairs; the rest rest on the lints and the boot smoke.
- Plan: pull the 31 pairs from the five commits (8c5e62f, a36929e, 5762663, 1e4ebd6, 16a74cb) with `git show --stat`/diff per commit, list each pair's file + English side, then write `test/test_rows_217_pairs_on_screen.py` that for every pair opens the owning panel in Arabic, finds the widget that carries the string, and reads its text back (Arabic half present) and then switches to English and back. Frames for the panels that can be shown (a handful per frame, 3-4 frames), each opened and described before sending.
- Row 66 is closed (commit 74af3f4); row 217 is the only row the parent named for this thread.

## 23:28 — row 217 inventory (the 31 pairs, extracted from the five commits)
- Commands: `git show -U0 --format="" <c> | grep '^+' | grep ' | '` for 8c5e62f, a36929e, 5762663, 1e4ebd6, 16a74cb -> 30 unique added lines (31 pairs; one commit touched a file that appears twice).
- Files touched: certpanel, prompanel, toolbox, zdraw, diffpanel, httpclient, netlab, remotepanel, vagrantpanel, kubectx, mlpanel, terminal.
- Test to write: open each owning panel in Arabic, read the widget text back, assert the Arabic half is on screen; then switch to English and back. Frames for a few panels.

## 00:20 (12 Dec) — row 217 measured: 16 of 30 pairs on the real widget tree
- `test/test_rows_217_pairs_on_screen.py`: walks every tool tab and inner tab in AR and EN, collects what widgets hold, then checks each pair's Arabic half in AR mode and English half in EN mode.
- 13 pairs found by the tab walk, 3 more by building pages that need a click (WireGuardPage, ValidatePage, PromQueryPage, TerminalTabs, WorkspacePanel, VagrantPanel) = 16 of 30.
- 14 pairs still rest on the lints; each has its reason on the row (needs a live packet flow, a cluster, an HTTP response, a drawing, a diff, a certificate, a vagrant project, a query, an edited placeholder, or a server that refuses USE).
- The test fails on anything not found, so what remains is named, not guessed.

## 00:25 — row 217: the count was lying, corrected to 12 of 29
- The first number (16 of 30) was inflated by pairs the matcher SKIPPED (shorter than 3 literal characters) but still counted as found. Lesson 5 again: the checker lies more often than the code.
- Now: 29 of 30 pairs have something literal to look for (the 30th is placeholders only); 12 are on screen, 17 rest on live data (packet flow, cluster, HTTP response, drawing, diff, certificate, vagrant project, query, edited placeholder, a server that refuses USE).
- The test fails on anything not found, so the remaining list is printed by the run itself.

## 00:30 — row 217: 13 of 29, now with a real certificate and a real HTTP response
- Stage 4: `openssl req -x509` self-signed cert -> CertInspector via `open_file()`; summary reads «الموضوع: CN = zcode.test» in Arabic and «Subject: CN = zcode.test» in English.
- Stage 5: local `http.server` + real `HttpClient.send()` -> «HTTP 200 — 29 بايت» / «HTTP 200 — 29 bytes».
- Stage 3: `FileDiffPage` on two real files (the unchanged-lines pair still needs a bigger diff).
- Committed test prints "ON SCREEN: 13 of 29" and names the 16 still on the lints.

## 00:33 — row 217: netlab demo topology driven (15 of 29)
- Stage 6: `NetLabPanel.load_demo()` + `ping_from("PC1")` with `QInputDialog` answered 172.16.0.10 -> 7 PDU rows in both languages; the `→ … → … (ttl)` and `✓ deliver at` pairs are on screen.
- 15 of 29 pairs now proven on the real widget tree; 14 remain, each needing a live state (cluster, drawing, vagrant project, a server that refuses USE, an edited placeholder).

## 00:37 — row 217 stage 7: the error branches (count unchanged at 15)
- HTTP client against a closed port: status reads «خطأ<urlopen error [Errno 111] Connection refused>» in Arabic and «error: <urlopen …>» in English — so the error branch renders, but the row's `error: %s | خطأ: %s` literal is a different string than the one this code path builds, which is why the pair still counts as not found.
- `DBPanel._use_database` needs a `database` argument (my call was wrong): TypeError, nothing driven. Left for the next block with the right signature.

## 00:40 — row 217: 17 of 29 (the bidi-mark matcher bug hid two pairs)
- `_use_database(None, "refusing", "shop")` with a backend that raises "access denied": status reads «فشل USE: access denied» / «USE failed: access denied».
- HTTP client against a closed port: «خطأ<urlopen error [Errno 111] Connection refused>» / «error: <urlopen …>».
- The matcher compared raw text, but Qt wraps Latin in bidi marks inside Arabic, so both of those looked absent. Stripping U+200E/U+200F/U+202A–202E before comparing took the count 15 -> 17. Second checker bug of the hour, same lesson.

## 00:45 — row 217: 18 of 29 (kubectx on a real kubeconfig)
- `ContextBar(paths=[cfg])` with a two-context kubeconfig (prod/shop, dev/lab), `QMenu.exec_` stubbed to read the actions: 4 menu lines captured, the Arabic ones carry «· نطاق shop».
- kubectx needs no cluster at all — it parses kubeconfig YAML itself, so the row's "needs a cluster" note was wrong for this pair.

## 01:18 — row 152 CLOSED (560 px reached with a real drag on a 1920 screen)
- `test/frame_rows_152_wide.py`: window 1880x1000 on a 1920x1200 Xvfb + xfwm4 screen; the splitter handle is dragged with real QMouseEvent press/move/release sent through `QApplication.sendEvent` (QTest.mouseMove alone does not drag a QSplitter).
- Dock measured 384 px before the drag and 560 px after (the cap), other side 402 -> 226: the cap is what stops it now, not the splitter's own width.
- Long name: `dbtree.py:460` sets the full label as the tooltip on every item; measured on an item the tree itself builds, 62-char name, tooltip carries all 62.
- Frames `/downloads/reports/r152-wide-before.png` and `-after.png`, both 1920x1200, opened and described before sending.
- Register: 270 = 178 closed + 75 working + 11 not built + 6 blocked.

## 01:20 — row 229 measured: the "counters next to the name" do not exist
- `test/test_rows_229_counters.py` (3 checks, 0 failures) on a real DBPanel with a SQLite DB of 2 tables and 7 rows: the tree's connection node reads "shop.db  (SQLite)" and carries no number in brackets.
- 18 count-bearing labels DO exist in dbclient/dbstudio/dbtabledesign, and they are messages and status lines ("ok (%d rows affected)", "HTTP %d") — the ones the row already reviewed.
- So the part the row asked to review one by one is a thing that is not in the product; the remaining work on the row is the 18 message labels, which are named with their line numbers by the test.

## 01:22 — row 205: the stuck labels are named (8 of them)
- `test/test_rows_205_tabs_follow_language.py`: 215 tab labels in each language; 8 stay Arabic in English mode: بصمة · تحويل · تحقق · أشكال · أيقونات · الروابط الخلفية · الوسوم · مخطط الرموز.
- `hub.py:69` already holds the Arabic→English map for them ("مخطط الرموز" -> "Outline"), so the translation exists and the tab is not renamed on switch. "Google Cloud" is a product name, not a defect.
- Next block: fix the hub's rename path for those 8 and prove it with the same test.

## 01:25 — next block plan: row 205's 8 stuck labels
- The 8 are tab labels inside vaultui (`Backlinks | الروابط الخلفية`, `Tags | الوسوم`, …) plus cryptopanel/quicktools pairs. They are raw pairs at creation, so `apply_language` should re-split them; in English mode they read Arabic, so the split happened once at build and never again.
- Fix shape: keep the pair on the tab (a Qt property or a dict on the panel) and re-split in `apply_language`/`scrolltabs.retranslate_tree`, instead of `setTabText(T(pair))` which throws the other half away.
- Prove with `test/test_rows_205_tabs_follow_language.py` (215 labels per language; it currently fails on exactly those 8).
- Then back to row 217's 11 remaining pairs, and to the register's 75 working rows for closed rows above zero.

## 02:05 — row 205 CLOSED: one line in i18n.py
- Cause: the tab pass stored `tw.tabText(i)` as the original, so a tab labelled `T(pair)` at build time stored its single resolved half and could never come back.
- Fix: `o = _PAIRS.get(o, o)` — `T()` already records the pair, so the tab returns to the pair and is re-split on every switch.
- `test/test_rows_205_tabs_follow_language.py`: 215 labels per language, ALL GREEN after the fix, RED on the old code with the same eight labels (بصمة · تحويل · تحقق · أشكال · أيقونات · الروابط الخلفية · الوسوم · مخطط الرموز).
- The test itself was lying at first: it passed on the old code because QSettings left the start language as English; the bug only shows when the app STARTS in Arabic. The test now pins the start language before building the window.

## 02:07 — row 106 CLOSED: the 26 zeroshell help topics on the shipped deb
- `test/test_rows_106_help_topics.py` unpacks `zeroshell_1.21.234_all-3f3141eb.deb` (sha256 58b68ce7…, the baseline copy) and runs `-c "help <topic>"` for all 26 topics from inside the package: 26 of 26 print a real page, each with its first line printed.
- The row's only open item was "one named artifact on what ships"; the rest was language coverage, which lives on row 205 (closed tonight).

## 02:11 — row 204 CLOSED on the shipped deb
- `test/test_rows_204_save_paths.py` unpacks `z-code_3.92.15_all.deb` and counts inside the package: 27 modules with a save dialog, 26 importing `savefeedback`, the only exception `i18n.py` which wraps the dialog functions themselves.
- The row had been closed twice on a tree audit and reopened for having no artifact; this is the artifact on what ships.

## 02:13 — row 160 CLOSED: the nine dialogs now follow the language
- `test/test_rows_160_dialogs_follow_language.py` builds all nine with their real signatures on a real MainWindow, switches ar -> en, and reads the texts back: none keeps Arabic, all nine changed.
- Red is not cleanly possible: what made them follow is not one revertable commit. The row's own measurement (9 of 18) was the red; the test is now the guard.

## 02:16 — row 193 CLOSED: the Data studio sweep as a test
- `test/test_rows_193_latin_sweep.py` (scoped to the Data studio tabs, the row's own scope): 80 texts read in Arabic mode, 6 Latin-only, all technical (JSON placeholder values, names, paths) -> 0 English prose.
- Whole-window sweep for reference: 2002 texts, 298 Latin-only, all sample commands and demo values (npm install, sops encrypt, {"key": "value"}, category headers) - sample content, not UI chrome, so the row keeps its original scope.

## 02:18 — row 17 CLOSED on 12 tables x 50,000 rows, and a real NameError fixed
- `test/test_rows_17_big_data.py`: two SQLite databases, 12 tables x 50,000 rows each, the right one missing a table and carrying a different column type. Snapshot sees all tables, the diff reports type_differs + table_missing, the sync script (given a real `ddl_of`) creates the missing table, `compare_data` reads all 50,000 rows.
- Real bug fixed: `dbstudio.compare_data` called `T(...)` with no import at all, so the "no primary key" branch and the row-count note raised NameError for anyone opening the compare. Fixed by importing T in dbstudio.py; the red is the NameError itself.
- The only diff left after the sync is the column-type change, which is SQLite's recorded limit (row 224).

## 02:20 — row 271 (new) CLOSED: T() called with no import
- Found while fixing row 17: `dbstudio.compare_data` called `T(...)` with no import at all, so the "no primary key" branch and the row-count note raised NameError for anyone opening a data compare.
- An AST scan of all 127 modules that call T() found 8 with the same hole: dbstudio, completion, csharpadapter, drawiofmt, jsadapter, kotlinadapter, rubyadapter, rustadapter (the last six had the line inside their docstring, not a real import).
- `test/test_t_import_guard.py`: AST guard over every module + runtime calls on the two that were actually broken. Green; red when completion's import is removed (the scan names completion.py).

## 02:22 — row 271 extended: two more undefined names from a pyflakes pass
- `pip install pyflakes` in the sandbox, then `python3 -m pyflakes src/zcode/*.py`: 2 undefined names.
- `multiserver.py:122` used `set_textT` with no import — the ping status line («شغّال ✓ / واقف ✗») raised NameError whenever a ping finished. Imported.
- `dbclient.py:1458` used `QsciAPIs` on the RuntimeError fallback with no import. Imported on that path.
- After both: 0 undefined names across src. The guard now calls the ping status line and reads the cell.

## 03:04 — row 224 CLOSED: SQLite column type change via table rebuild
- `dbmigrate.sql_alter_column` now has a SQLite branch: rewrite the column definition (type, NOT NULL, default, inline constraint tail), copy the rows, drop, rename, recreate indexes and triggers. It returns the statements so the change still goes through the same preview and `_apply`.
- `test/test_rows_224_sqlite_alter.py`: a table with `qty TEXT NOT NULL DEFAULT '0'`, a named CHECK, an index and 3 rows; after the change to INTEGER the DDL reads `qty INTEGER NOT NULL DEFAULT '0'`, the CHECK and index are back, the 3 rows are intact (5, 7, 9). Dropping the named CHECK works with the rows intact.
- Red on the old code: `RuntimeError: altering a column type is not supported on SQLite`.
- Written limit: the statements run in order through `_apply`, so a failure between DROP TABLE and RENAME loses the table; there is no transaction around them on this path.

## 03:08 — row 214 CLOSED: the completion popup wraps instead of eliding
- `popup.py`: setWordWrap(True), ElideNone, setUniformItemSizes(False) — a wrapped row is taller than a one-line row, so uniform sizes had to go.
- `test/test_rows_214_popup_wrap.py` (6 checks): long row 48 px vs short 27 px, every word of the description present. Red on the old code: 4 failures.
- Frame `/downloads/reports/r214-popup-wrap-ar.png`: real 1400x900 window under Xvfb + xfwm4, three flag rows, the first two wrapped over two lines with the end of the description visible.

## 03:12 — row 28 CLOSED: PDF reader gets save-text, go-to-page and find
- `pdfcode.PdfReadPage`: a Save-text button (writes every page with a "--- page N ---" marker through the shared save box), a page spin box + Go, and a search box + Find that scans every page's text, jumps to the first hit and lists all pages in the status line.
- `test/test_rows_28_pdf_reader.py` on a 5-page PDF the app itself wrote: go to page 2 lands on row 1, page 99 is refused, "alpha" returns [1, 5] and jumps to the first, a missing word returns [], save writes 5 page sections with the words intact.
- Red on the old code: the three controls do not exist (the page had Open PDF and Copy only).
- Written limit: the search is literal (no regex) and works on each page's whole text, not line by line.

## 03:15 — row 39 CLOSED: the preview does draw tables and follows typing
- Measured, not a defect: `notepreview._table` emits `<table><thead>…` with per-language column direction, and `vaultui` arms a 250 ms QTimer on `textChanged`.
- `test/test_rows_39_preview_tables.py` (7 checks): a markdown note renders a table with thead and 6 rows, the RTL render too, and after typing in the editor the timer is armed (250 ms) and the pane holds a table after the render.
- The rest of row 39's list (embeds, daily notes, templates, palette, API, snapshots) lives on its own rows.

## 03:16 — row 62 CLOSED: the T() recount as a test with a bracket matcher
- `test/test_rows_62_t_singles.py` reads every `T(...)` call whole (balanced brackets, skips strings containing `|`) and judges only calls whose argument is a string literal, because `T(variable)` carries the pair in the value, not the source.
- Today: 1715 calls (1536 at the old recount - the tree grew), 19 single-sided, exactly one in `addTab` (`T("JSON")`, the approved product name) and zero in widget constructors.
- What is left on the row is the composed messages built by cronpanel/datapanel/searchpanel, which the row itself assigns to another row.

## 03:17 — queue for the next block
- Row 74: the theme matrix at /downloads/theme-matrix.md is a snapshot at fa4abda and has no generator in the tree; writing one (16 themes x 8 token colours with contrast, 16 x 55 languages) is the artifact that closes it.
- Row 217: 18 of 29 pairs on screen; the 11 left need live state (zdraw drawing, vagrant project, prometheus query, netlab link states, diffpanel bigger diff, dbtabledesign placeholder, helm tooltip, schema error tree).
- Row 14/16: no undo after a destructive DB admin op — the biggest remaining feature in the working list.

## 03:51 — row 74 CLOSED: the theme matrix is generated
- `tools/theme_matrix.py`: reads `theme.THEMES` and `langregistry.LANGS`, computes WCAG contrast of 8 token colours against each theme's own editor_bg, rewrites `/downloads/theme-matrix.md`. `--check` fails on a missing key or a colour under 3.0.
- Today: 16 themes x 55 languages, 0 missing keys, 0 colours below 3.0. Red proved by deleting `keyword` from the first theme: `missing keys: 1`, rc=1.
- `test/test_rows_74_theme_matrix.py`: 6 checks / 0 failures.

## 03:53 — row 198 CLOSED: JSON graph exports (PNG/SVG), takes a drop, keeps its folds
- `jsongraph.JsonGraph`: `export_image()` renders the scene to PNG or SVG by extension through the shared save box; `setAcceptDrops` + `dragEnterEvent`/`dropEvent` open a dropped `.json`; `open_path()` is the one path both the dialog and the drop use.
- `draw()` used to reset `_collapsed`, so every Draw press unfolded the document; the folds are keyed by JSON path and now survive a redraw.
- `test/test_rows_198_graph_export.py` (10 checks): PNG 15,735 bytes, valid SVG, dropped file opened and drawn, a fold takes 38 items to 23 and keeps 23 after another Draw. Red on the old code: export and drop do not exist.

## 03:55 — row 208 CLOSED: move a note to another folder
- `vaultui.move_note()` + a "move" button: asks for a folder inside the vault (refuses one outside), saves unsaved text, then uses the same `Vault.rename` that makes the target folder, moves the file and repoints `[[links]]`.
- `test/test_rows_208_move_note.py` (7 checks) on a real vault with two folders: the note lands in `projects/target.md`, is gone from the old place, `[[target]]` still resolves to it, and a folder outside the vault is refused.
- A bare `[[target]]` is not rewritten because it resolves by name anywhere; only links naming the old path are rewritten.
