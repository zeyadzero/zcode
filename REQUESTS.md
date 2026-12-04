# Z Code request register (v1, Dec 4 2026)

Status: B = built and proved (frame or live test), BU = built, user has not confirmed yet, P = partial, N = not built, ? = built per audit but proof not yet re-checked against this register.
Rule: every new request gets a row at once. No release is called done until its rows are checked here. Proof column is filled only with a frame or test name.

| id | request (short quote) | status | proof | planned |
|----|----------------------|--------|-------|---------|
| R01 | Browser: "اي حاجه بدوس عليها بيطلع البرنامج" (Dec 2 12:53AM) | ? | | recheck 3.90.12 |
| R02 | Completion/suggestions for every language, auto-close tags (html, cpp, "اي لغه") (Dec 2 1:02AM, Dec 3 1:25AM, 1:52AM) | P | sweep of 3.90.x | audit per language |
| R03 | More file types and colors, many more project templates (react, angular, next...) (Dec 2 1:42PM, 4:20PM) | ? | | recheck |
| R04 | Runbook records every tab, shell and SSH, explains commands, keeps names distinct (Dec 2 1:55PM, Dec 3 4:13AM, 6:58PM, 8:12PM) | ? | smoke runbook passes | recheck vs real SSH |
| R05 | Combine VS Code + Visual Studio + Rider; rainbow-style extras, add/remove (Dec 2 1:59PM, 2:01PM) | P | | audit |
| R06 | Open any container/SSH host and edit inside it in the IDE (Dec 2 2:55PM) | ? | | recheck |
| R07 | Data tools: save works, no pymssql dependency error, SQL Server-level GUI (Dec 2 3:26PM, 4:11PM) | ? | | recheck with DB navigator |
| R08 | Auto-install any dependency the app needs (Dec 2 3:35PM) | ? | | recheck |
| R09 | Registry/compose errors (GF_SECURITY_ADMIN_PASSWORD interpolation) (Dec 2 4:11PM) | ? | smoke registries passes | recheck |
| R10 | Debugger step by step (Dec 2 4:20PM) | ? | | recheck |
| R11 | Pin a tool to the left list, open external or internal terminal choice (Dec 2 4:51PM, 7:02PM) | ? | | recheck |
| R12 | zeroshell (bash+zsh+fish+csh) and its editor, separate packages (Dec 2 5:21PM, 5:33PM) | BU | separate packages, untouched | no change |
| R13 | Version guide PDFs AR+EN, cumulative, steps + screenshots (Dec 2 5:28PM, 6:02PM, 9:57PM, 9:59PM; Dec 4 3:44AM) | P | AR 96 pages, EN 62 | every release |
| R14 | Use VS Code/Visual Studio/Rider plugins in Z Code (Dec 2 6:05PM) | P | bundled_plugins | scope in plan |
| R15 | Themes in zterminal, terminal panes/tabs layout (Dec 2 11:23PM, 11:26PM) | ? | | recheck |
| R16 | Full GUI review with all logos, official logos (Dec 2 11:31PM, 11:58PM, Dec 3 2:57PM) | P | | before 1.0 |
| R17 | 1.0 review for Z Code, zterminal, zeroshell (Dec 2 11:34PM, 11:35PM) | N | no 1.0 until approved | after approval |
| R18 | Tools opened externally vanish from list (Dec 3 12:33AM) | ? | | recheck |
| R19 | Shell: path completion, suggestions from man/help, ghost text, Tab cycles (Dec 3 12:38AM, 1:14AM, 1:17AM, 3:53AM, 6:16PM, 6:30PM) | ? | | recheck |
| R20 | k8s context/cluster switch button (Dec 3 12:45AM) | ? | smoke galaxykube passes | recheck |
| R21 | SSH key generate shows key (Dec 3 12:47AM) | ? | | recheck |
| R22 | Vagrant: open VM GUI (VMware/VirtualBox) + ssh, password and ssh-agent test (Dec 3 1:38AM, 1:56AM) | ? | | recheck |
| R23 | SSH profile: connect opens terminal tab, delete works, zeroshell inside SSH, sftp/ftp/ftps (Dec 3 2:22AM, 3:00AM, 3:22AM, 3:27AM, 4:27PM) | ? | | recheck vs real servers |
| R24 | Copy/paste Ctrl+Shift+C/V, Ctrl+Shift+A select all (Dec 3 2:38AM) | ? | | recheck |
| R25 | zssh, VM tab in zterminal fixes (Dec 3 3:29AM, 3:59AM) | ? | | recheck |
| R26 | PDF/image double-click preview in the file list (Dec 3 8:11PM) | N | | with PDF-as-code |
| R27 | Group Remote + servers under one tab, drag tabs between groups (Dec 3 7:36PM, 7:38PM, 7:42PM) | P | 7 sub-tabs (smoke_334) | recheck |
| R28 | Default shell zeroshell, external zterminal, auto-update with them (Dec 3 4:34PM, 4:37PM, 4:41PM) | ? | | recheck |
| R29 | Splash: remove "by Zeyad Hossam" gold text (Dec 3 6:54PM) | ? | brand only in About/splash rule | recheck |
| R30 | Enter-as-root button (Dec 3 6:47PM) | ? | | recheck |
| R31 | Shell colors: real values, save works (Dec 3 7:16PM; Dec 4 2:53AM, 2:55AM) | ? | | recheck |
| R32 | GitHub upload of app fails: files too large (Dec 3 8:30PM) | ? | | check |
| R33 | MLOps, LLMOps, AI-builder: full features (Dec 3 7:21PM; Dec 4 12:45PM) | P | mlpanel.py, mltools.py exist | build plan |
| R34 | PDF as code with live preview (Dec 3 3:12PM) | N | | see plan |
| R35 | Obsidian-like tool (Dec 3 3:12PM, 7:19PM; Dec 4 12:57PM) | N | | see plan |
| R36 | Miro-like tool (same messages) | N | | see plan |
| R37 | Notion-like tool (same messages) | N | | see plan |
| R38 | DB navigator (Dec 2-3: full GUI like SQL Server/MySQL/Postgres/Mongo tools) | P | dbstudio/dbclient/dbadminui/dbtabledesign | build plan |
| R39 | Arabic UI: one language at a time, MSA | P | sweep committed, flagger count pending | 3.90.12 |
| R40 | Review zeyad mentor and zeyad command repos, give opinion (Dec 3 9:19PM) | ? | not a Z Code build item | ask parent |
