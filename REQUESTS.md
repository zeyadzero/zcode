# Z Code request register (v1, Dec 4 2026)

Status: B = built and proved (frame or live test), BU = built, user has not confirmed yet, P = partial, N = not built, ? = built per audit but proof not yet re-checked against this register.
Rule: every new request gets a row at once. No release is called done until its rows are checked here. Proof column is filled only with a frame or test name.

| id | request (short quote) | status | proof | planned |
|----|----------------------|--------|-------|---------|

Audit 8 Dec 2026: R34 and R35 (with R35a-R35c) read N although the work had shipped; corrected here against REGISTER rows 27 and 34-36, and R35d-R35h confirmed still not built (row 39). R38 already read P with proof and was not one of the rows that lied.

| R01 | Browser: "اي حاجه بدوس عليها بيطلع البرنامج" (Dec 2 12:53AM) | B | smoke_3760_browser_click PASS under Xvfb: 6 console tabs, clicks on the page and on every toolbar button, tab close, new page - the process never aborted; the per-console WebEngine profile is now held by the module, so a gc pass cannot drop it (that was the crash). This container cannot paint WebEngine pages, so page rendering is unproven here |  |
| R02 | Completion/suggestions for every language, auto-close tags (html, cpp, "اي لغه") (Dec 2 1:02AM, Dec 3 1:25AM, 1:52AM) | B | smoke_3762_completion_langs PASS: all 55 registered languages answer completion (plain text has no table by design), auto-close brackets/quotes via pairs_for, closing tags for html/vue/xml/php; smoke_365_langs PASS. Not exercised: typing in a live editor window, and quality of each language's word list | |
| R03 | More file types and colors, many more project templates (react, angular, next...) (Dec 2 1:42PM, 4:20PM) | B | 28 templates + manager: smoke_3772 and smoke_3773 PASS (scaffold writes real files, manager lists/filters/previews); smoke_331_wizard and smoke_365_langs PASS | more types on request |
| R04 | Runbook records every tab, shell and SSH, explains commands, keeps names distinct (Dec 2 1:55PM, Dec 3 4:13AM, 6:58PM, 8:12PM) | B | smoke_3731_runbook_real_ssh PASS (a real ssh session captured), plus smoke 329/3725/3726/3729 PASS |  |
| R05 | Combine VS Code + Visual Studio + Rider; rainbow-style extras, add/remove (Dec 2 1:59PM, 2:01PM) | P | switches proven: smoke_3763_rainbow_prefs PASS (real editor, same path as Settings > Editor: 10 brackets coloured, 12 indent columns, each off clears live, persisted) | adding/removing extra colour schemes is not built and untested |
| R06 | Open any container/SSH host and edit inside it in the IDE (Dec 2 2:55PM) | B | smoke_363_remote PASS under Xvfb (ssh, podman, k8s: browse, open a file with a space and an apostrophe, edit, Ctrl+S writes back, binary refused); smoke_364_remoteops PASS; smoke_3721_remotepass PASS. Clients are stubs, so argv/quoting/IO are proven, no real cluster |  |
| R07 | Data tools: save works, no pymssql dependency error, SQL Server-level GUI (Dec 2 3:26PM, 4:11PM) | B | smoke_3671_dbsave, 3758_gridsave, 338_data, 3904_remote_db_save and 3746_dbstudio_ui PASS: saves work and no pymssql error path. Found and fixed a real bug here: the import confirmation was wiped by the schema refresh before the user could see it. SQL Server-level GUI is tracked in R38 |  |
| R08 | Auto-install any dependency the app needs (Dec 2 3:35PM) | P | smoke_3732_suite_bundling PASS (zeroshell and zterminal are bundled in the package); the deb Depends list pulls the core libraries and ssh/openssl tools through apt | apt installs the Depends and Recommends of the deb; when an optional tool is missing at runtime the panel shows the install command (35 places) but Z Code does not run it for you. A generic auto-installer is not built; needs a per-item list from Zeyad |
| R09 | Registry/compose errors (GF_SECURITY_ADMIN_PASSWORD interpolation) (Dec 2 4:11PM) | B | smoke_345_registries 21/21 PASS; compose interpolation proven by the test, no real registry contacted |  |
| R10 | Debugger step by step (Dec 2 4:20PM) | B | smoke_3582_debug_flow PASS headless with real debugpy: step over/into, exception stop, breakpoint inside an imported file; smoke_3481_debugui PASS |  |
| R11 | Pin a tool to the left list, open external or internal terminal choice (Dec 2 4:51PM, 7:02PM) | B | smoke_3588_pin_ssh PASS (internal/external terminal choice); smoke_3671_tools_reopen PASS after scrolltabs fix | pin to left list: frame not re-shot |
| R12 | zeroshell (bash+zsh+fish+csh) and its editor, separate packages (Dec 2 5:21PM, 5:33PM) | BU | separate packages, untouched | no change |
| R13 | Version guide PDFs AR+EN, cumulative, steps + screenshots (Dec 2 5:28PM, 6:02PM, 9:57PM, 9:59PM; Dec 4 3:44AM) | B with limit: new pictures taken only for 3.90.12 | 3.90.12 guides rebuilt: AR 98 pages, EN 63 pages (pdfinfo), entry 3.90.12 present in both (pdftotext), cumulative list kept, page-count assertion in build_deb.sh, pages viewed | guide prose is still Egyptian wording in AR; some older pictures predate the Arabic review; every release |
| R14 | Use VS Code/Visual Studio/Rider plugins in Z Code (Dec 2 6:05PM) | P | smoke_3589_plugins PASS: 4 bundled plugins install, disable, enable, remove live; install from file; settings; broken plugin reported; plugin Arabic is MSA (3.90.12) | VS Code, Visual Studio and Rider extensions cannot run in Z Code: they need those IDEs' own extension hosts (genuinely impossible); Z Code has its own Python plugin API |
| R15 | Themes in zterminal, terminal panes/tabs layout (Dec 2 11:23PM, 11:26PM) | B | smoke_3243_terminal and 3246_terminal PASS on a real PTY (bash, vim, htop, less, nano) and the panes/tabs layout; zterminal's own themes belong to the other builder |  |
| R16 | Full GUI review with all logos, official logos (Dec 2 11:31PM, 11:58PM, Dec 3 2:57PM) | P | logo inventory /downloads/review/logos_inventory.json and contrast check s2_logo_contrast.json, frames in /downloads/review/clean_ar and clean2 | a full tab-by-tab walk of every panel in both languages and both theme families is not done; before 1.0 |
| R17 | 1.0 review for Z Code, zterminal, zeroshell (Dec 2 11:34PM, 11:35PM) | N | no 1.0 until approved | after approval |
| R18 | Tools opened externally vanish from list (Dec 3 12:33AM) | B | smoke_3671_tools_reopen PASS; found and fixed a real bug: closing a pinned CommandPanel window crashed removeTab (scrolltabs.py) | frame not re-shot |
| R19 | Shell: path completion, suggestions from man/help, ghost text, Tab cycles (Dec 3 12:38AM, 1:14AM, 1:17AM, 3:53AM, 6:16PM, 6:30PM) | P | smoke_3243_terminal PASS incl. Tab completion, smoke_3590_devcmd_engine and _ui PASS; suggestions scraped from man/help are not built (no man/help lookup in completion.py) | man/help suggestions |
| R20 | k8s context/cluster switch button (Dec 3 12:45AM) | B | smoke_3587_galaxykube and smoke_3671_kubectx PASS; the bar buttons read Switch context / Namespace in AR; no real cluster contacted |  |
| R21 | SSH key generate shows key (Dec 3 12:47AM) | B | smoke_3671_sshkeygen: real ssh-keygen under a pty finishes and shows the key (0 fails) | none |
| R22 | Vagrant: open VM GUI (VMware/VirtualBox) + ssh, password and ssh-agent test (Dec 3 1:38AM, 1:56AM) | BU | smoke_3720_vagrant and smoke_323_vagrant PASS, but this container has no VirtualBox or VMware, so a real VM GUI was never opened | real VM run |
| R23 | SSH profile: connect opens terminal tab, delete works, zeroshell inside SSH, sftp/ftp/ftps (Dec 3 2:22AM, 3:00AM, 3:22AM, 3:27AM, 4:27PM) | B | smoke_3713_ssh_profile PASS against a real sshd (paramiko) on 127.0.0.1:2223: connect by key, by ssh-agent, password typed into the terminal, tab titled with the profile, delete selected and form fallback, persistence across a fresh panel; smoke_3714_ssh_load and smoke_330_ssh PASS. The test was stale (it clicked another panel's Connect/Delete, and its fake sshd refused the pty); fixed, app unchanged | real external server |
| R24 | Copy/paste Ctrl+Shift+C/V, Ctrl+Shift+A select all (Dec 3 2:38AM) | B | smoke_3711_terminal_keys PASS (Ctrl+Shift+C/V/A bound; plain Ctrl+A stays 0x01) | real clipboard round-trip not framed |
| R25 | zssh, VM tab in zterminal fixes (Dec 3 3:29AM, 3:59AM) | BU | zssh ships only inside the deb, so it cannot be run from the tree; needs the packaged build | packaged run |
| R26 | PDF/image double-click preview in the file list (Dec 3 8:11PM) | N | | with PDF-as-code |
| R27 | Group Remote + servers under one tab, drag tabs between groups (Dec 3 7:36PM, 7:38PM, 7:42PM) | P | the 7 sub-tabs PASS (smoke_334_network); dragging a tab from one group to another is not built - the group tab bar has no drag-drop | drag between groups |
| R28 | Default shell zeroshell, external zterminal, auto-update with them (Dec 3 4:34PM, 4:37PM, 4:41PM) | P | smoke_3712_extterm PASS; smoke_3737_autoupdate PASS; smoke_3738_autoupdate_ui PASS (banner names the new tag, download verified against its sha, install called, info message) against a local fake GitHub release. Default zeroshell inside the deb is not exercised here | packaged run Gap: the app ships with NO update repo set (by design: nothing hardcoded). Auto-update does nothing until a GitHub owner/name is entered in Help > Set update repo; there is no published Z Code release repo yet, so the update path is proven only against the fake release server. Help > Check for updates with no repo now says where to set it. |
| R29 | Splash: remove "by Zeyad Hossam" gold text (Dec 3 6:54PM) | B | frame /downloads/review/splash_now.png: logo, then Z Code, then a small muted letter-spaced line under it - the gold text is gone |  |
| R30 | Enter-as-root button (Dec 3 6:47PM) | B with limit: real elevation not exercised | terminal header has a Root button: it opens a tab titled root and runs sudo -i there, and in an SSH tab it elevates the session that is already open; smoke_3761_root_shell PASS (button, tab, command, SSH path), frame /downloads/review/root_shell_ar.png. The sudo in that frame is a stand-in: this machine cannot elevate, so a real password prompt on a real desktop was not exercised. The Remote workspace Root/root toggle for remote file commands stays; smoke_3764_sudo_path PASS on a real pty (button writes exactly sudo -i, wrong password re-prompts, right one enters, Ctrl+C aborts, secret never on screen, buffer or any file; typed-line buffer now skips password prompts) using a named test double for the password asker | real sudo and PAM only on Zeyad's machine (3-line checklist sent) |
| R31 | Shell colors: real values, save works (Dec 3 7:16PM; Dec 4 2:53AM, 2:55AM) | B | the colour row shows the real swatch and an LTR hex label and the value persists (theme override set and reset); smoke_314_persist PASS, smoke_3586_shells PASS; frame cmp_ZL_settings. Which shell-settings panel he meant is still unidentified |  |
| R32 | GitHub upload of app fails: files too large (Dec 3 8:30PM) | P | 9394 tracked files; largest is src/zcode/data/codelldb/lldb/lib/liblldb.so at 96.9 MiB, then dlv 15.8 MB, shellcheck 14.9 MB, libpython312.so 14.3 MB. GitHub warns above 50 MiB and blocks above 100 MiB, and its browser upload caps at 25 MiB per file (docs.github.com about-large-files-on-github) - so a git push fits, a browser upload cannot; never commit dist/ or .deb | move the 3 big binaries to a release asset |
| R33 | MLOps, LLMOps, AI-builder: full features (Dec 3 7:21PM; Dec 4 12:45PM) | B | smoke_3739_ai, 3740_ai_ui, 3741_ml and 3742_ml_ui PASS (engine and UI against a local fake provider); no real cloud provider or LLM account exercised |  |
| R34 | PDF as code with live preview (Dec 3 3:12PM) | B | shipped in 3.92.0 (REGISTER row 27): Markdown in, live preview, A4/Letter, QPrinter export, page numbers, margins measured with pdftotext -bbox. Gaps on that row: no page-break control, no styled headers, no images | |
| R35 | Obsidian-like tool (Dec 3 3:12PM, 7:19PM; Dec 4 12:57PM) | P | V1 shipped in 3.92.0 (REGISTER row 34): vault, editor, wikilinks, backlinks, unlinked mentions, tags, outline, rename with link repointing, search; search hits and Ctrl+click a link in 3.92.1 (row 35, 9f6eab9); graph view in 3.92.1 (row 36, 738f9b3). R35d-R35h are not built (row 39) | |
| R36 | Miro-like tool (same messages) | N | | see plan |
| R37 | Notion-like tool (same messages) | N | | see plan |
| R38 | DB navigator (Dec 2-3: full GUI like SQL Server/MySQL/Postgres/Mongo tools) | P | SQLite and PostgreSQL proven: 3746_dbstudio_ui, 3748_designer, 3749_erd, 3750_designer_ui, 3751_admin, 3753_objects PASS. MariaDB/MySQL and Mongo/Redis cannot run here (no server), and their tests now skip with a named reason instead of failing. Parity rows R38a-g are not built | engines + parity |
| R39 | Arabic UI: one language at a time, MSA | B with limit: heuristic flagger | flagger run over every src/zcode/*.py: no colloquial UI string left after the four bundled plugins were swept; remaining hits are false positives (بيانات, اتصال) or hub.py old-key map kept on purpose; smoke_3589 asserts it for plugins | a word-list flagger cannot prove MSA grammar; the parent reads every new string; 3.90.12 |
| R40 | Review zeyad mentor and zeyad command repos, give opinion (Dec 3 9:19PM) | ? | not a Z Code build item | ask parent |


Scope change Dec 4 1:10PM: Obsidian-, Notion-, Miro-like tools and the DB tool must each be COMPLETE (single-user local). See FEATURE_INVENTORY.md.

| id | request | status | proof | planned |
|----|---------|--------|-------|---------|
| R35a | Vault + editor + wikilinks + backlinks | B | REGISTER row 34, shipped in 3.92.0 and driven on a real vault in Arabic mode | |
| R35b | Tags + properties + search + outline | B | REGISTER rows 34 and 35: tags, outline and search in V1; search hits inside notes and Ctrl+click a link in 3.92.1 (9f6eab9, 55e7e7a). Properties have no separate panel | |
| R35c | Graph view | B | REGISTER row 36: nodes, links, missing links, click to open, folder labels (738f9b3, 27da488), in 3.92.1 | |
| R35d | Embeds + canvas + bookmarks | N | | vault V1-V4 |
| R35e | Daily notes + templates + command palette + hotkeys | N | | vault V1-V4 |
| R35f | Callouts/math/mermaid | N | | vault V1-V4 |
| R35g | Extension API (local) | N | | vault V1-V4 |
| R35h | Snapshots/history + export | N | | vault V1-V4 |
| R36a | Infinite canvas + stickies + shapes + connectors | N | | whiteboard V1-V3 |
| R36b | Frames + templates | N | | whiteboard V1-V3 |
| R36c | Comments + presentation mode | N | | whiteboard V1-V3 |
| R36d | Mind map + flowchart auto-layout + diagram from text | N | | whiteboard V1-V3 |
| R36e | Export PNG/SVG/PDF/JSON, import | N | | whiteboard V1-V3 |
| R37a | Pages tree + core blocks + slash menu | N | | pages V1-V6 |
| R37b | All block types, columns, toggles, synced blocks | N | | pages V1-V6 |
| R37c | Databases: properties + table view | N | | pages V1-V6 |
| R37d | Board/list/gallery views | N | | pages V1-V6 |
| R37e | Calendar + timeline views | N | | pages V1-V6 |
| R37f | Relations + rollups + formulas | N | | pages V1-V6 |
| R37g | Templates + import/export + charts + buttons + history | N | | pages V1-V6 |
| R38a | Navigator completion (all object types, DDL) | N | | db V1-V7 |
| R38b | SQL editor parity (plan, snippets, history, export) | N | | db V1-V7 |
| R38c | Data editor + import wizard | N | | db V1-V7 |
| R38d | Designer + ERD parity | N | | db V1-V7 |
| R38e | Admin (users, backup, sessions, status) | N | | db V1-V7 |
| R38f | Schema and data compare | N | | db V1-V7 |
| R38g | Mongo/Redis parity | N | | db V1-V7 |
| R41 | Server-only parts of the four tools (sync, collab, publish, cloud, SQL Server Agent) | N | | [S] not built, shown as unavailable offline |
| R42 | Stage F audit: every menu item and toolbar button does something, no empty/clipped dialog at min size, no test path or placeholder reachable | P | test/audit_f_menus.py and audit_f_tabs.py (EN and AR), frames in review/audit; smoke_3774 (missing-tool texts, 32 PASS) | not exercisable headless: Open, Open Folder, Save As, Open PDF, Set update repo, Guide EN, Attach to Node |
| R43 | UI Arabic is MSA (colloquial only in teaching content and chat) | B | 157 candidates swept in 3 commits; smoke_313_i18n, smoke_3589 PASS | none |
| R44 | Brand only in About, splash, deb Maintainer and code screenshots | B | audit grep + smoke_3774, smoke_30/31/310 PASS | none |
| R45 | Git on a non-repo folder says so plainly, raw text kept in a log | B | smoke_3774, busy.RAW_LOG (~/.config/zcode/command.log) | none |
| R46 | Final pass: review every logo; every tool in the hub and every tab gets a real logo, no reused placeholder or grey square (Dec 4 9:29PM) | N | | end, with the review pass; inventory of icon per tool first, one frame per new logo |
| R47 | Arabic typing in every code-writing place: editor (comments, strings, text files), terminal, file-name and search fields; RTL run inside LTR code, sane cursor/selection/delete/word-jump/Home/End, no breakage of highlighting, completion, find, UTF-8 save/reopen (Dec 4 9:29PM) | N | | functional batch; frames of real typed Arabic in a real editor tab, per place |
| R48 | Every theme carries colours for every supported file type and extension; matrix of themes x languages sent before filling; fill all empty cells; contrast per theme counts (Dec 4 9:30PM) | N | | functional batch; matrix first, then fill, then frames of one file per family (.py .cpp .yaml .tf Dockerfile .sh .html .json .md) in all 16 themes |
| R49 | Theme switch freezes 2-3 s before applying; must flip on click; also language switch (Dec 4 9:31PM, found testing 3.91.0) | N | | measure click-to-repaint with timestamps (several tabs + hub open), breakdown, fix cause, before/after numbers + frames |
| R49 | Theme switch freezes 2-3 s; must flip on click; also language switch (Dec 4 9:31PM) | N | probe test/measure_theme_switch.py: setStyleSheet 2810 of 2850 ms, 5728 widgets | fix, before/after numbers, frames |
| R50 | Theme, language, zoom must persist: write at change, sync, shared config path, read before UI build, second instance safe (Dec 4 9:33PM, 9:35PM) | P | rig: theme+language survive clean quit and SIGKILL (test/persist_restart.py); zoom from keys was saved only on close | fix by construction + SIGKILL frames on extracted deb |
| R51 | Right-click on tools: Pin / Open external menu not working (Dec 4 9:34PM) | N | | regression hunt, frames per action |
| R52 | Code screenshot captures only part of the file (Dec 4 9:38PM); must hold for long files, wide lines, selection vs whole, Arabic line; size stated | N | | probe 200+ lines + one very long line; image with first/last lines and line count |
| R52 | Code screenshot captures only part of the file (Dec 4 9:38PM) | P | cause: 1000x1600 px cap; stitching fix in progress, uncommitted | exact stitch + frame |
| R53 | Runbook regression pass: record two tabs + ssh, stop, save, reopen, replay, no duplicate names, chosen dir honoured, zero-event stop gives dialog (Dec 4 9:39PM) | N | | frames each step |
| R54 | F11 closes and reopens instead of toggling fullscreen in place (Dec 4 9:41PM) | N | | find cause; frame sequence off/on/off, tabs and scroll intact |
| R55 | Popped-out tool window does not follow theme change; re-docked widget keeps stale theme; fix with R49 as one design (one theme source; restyle on change, on reparent, new windows, second instances) (Dec 4 9:44PM) | N | | frames: pop out 2 tools (one with terminal/editor), change theme, both windows, dock back |
| R56 | Pop-out / dock is non-deterministic: sometimes pops out, sometimes hangs and never appears, sometimes click hides the tool and it never returns (Dec 4 9:48PM); one state-machine defect with R51/R55 | N | | find state machine fault, guaranteed way back + timeout fallback to dock in place, 20x pop out/dock loop, click during pop-out, frames of recovery |
