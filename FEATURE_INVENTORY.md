# Full feature inventories (single-user, local, no server)

Scope from Zeyad: each tool must be COMPLETE, not a first version. Versions below are delivery steps only. Names are "inspired by"; no brand-affiliation wording anywhere in the app.
Marks: [L] works locally and will be built. [S] needs a server or the vendor's cloud, cannot be done honestly, will be shown as "not available offline" or replaced by a local equivalent.

## 1. Markdown vault (inspired by Obsidian)  rows R35a-R35k
- Vault: open any folder as a vault, file tree, create/rename/move/delete notes and folders, attachments folder, multiple vaults, recent vaults [L]
- Editor: live-preview and source modes, reading view, split panes, tabs, pop-out, pinned tabs, folding, vim-style optional keys, spellcheck [L]
- Links: [[wikilinks]], aliases, headings and block links, link autocomplete, rename updates links, unlinked mentions, embeds ![[note]], images, PDF, audio, video [L]
- Backlinks and outgoing links panels, tags (nested), tag pane, properties (YAML frontmatter, typed, property editor, property search) [L]
- Outline panel, search (text, regex, path:, tag:, file:, operators), saved searches, bookmarks, starred [L]
- Graph view (global + local, filters, groups, colors, depth, orphans, animation) [L]
- Canvas (infinite board of notes, cards, images, links, groups, edges, saved as a canvas file) [L]
- Daily notes, periodic notes, templates, template variables, quick switcher, command palette, hotkeys editor with all commands, random note, note composer (merge/split) [L]
- Callouts, footnotes, math (LaTeX render), mermaid, code blocks, tables, task lists, comments, highlight [L]
- Extensions system: local plugin folder with a small documented API (commands, views, settings), community-theme and CSS snippets [L]; a public plugin store [S]
- Export to PDF/HTML/Markdown bundle, import from folders of markdown, file recovery (local snapshots), version history through local snapshots or git [L]
- Sync across devices, publish to the web, mobile apps [S]
Versions: V1 vault+editor+wikilinks+backlinks+tags+properties+search+outline; V2 graph+embeds+canvas+bookmarks; V3 daily notes+templates+palette+hotkeys+callouts/math/mermaid; V4 extension API+snapshots+export. 4 versions.

## 2. Pages and databases (inspired by Notion)  rows R37a-R37n
- Workspace: sidebar tree of pages, nested pages, favorites, trash with restore, search, page icon/cover, full width/small text, breadcrumbs, local files as storage [L]
- Blocks: text, H1-H3 (+toggle headings), bulleted/numbered/to-do lists, toggle, quote, callout, divider, code (language), equation, table of contents, breadcrumb, bookmark, image, file, video, audio, embed (local file or URL), columns, simple table, page link, mention, date, button (runs local actions), synced blocks (same content in many pages), turn-into, drag to reorder, slash menu, markdown shortcuts [L]
- Databases: properties (title, text, number, select, multi-select, status, date, checkbox, URL, email, phone, files, person as local name, created time, last edited, formula, relation, rollup, unique id) [L]
- Views: table, board, list, calendar, gallery, timeline; per-view filters, sorts, groups, sub-groups, hidden properties, multiple views per database, linked database views, templates, new-item defaults [L]
- Relations (two-way), rollups (count, sum, average, min, max, percent, unique), formulas (full expression language: math, text, date, logic, if, prop(), map/filter on lists) [L]
- Page and database templates, recurring templates, duplicate, lock, page history through local snapshots [L]
- Import: markdown, CSV, HTML, text; Export: markdown, HTML, CSV, PDF, whole workspace as a folder [L]
- Forms, charts, dashboards from databases, automations (local button/rules only) [L]
- Real-time collaboration, comments by other people, sharing/permissions, public web pages, guests, web clipper, mobile, AI, notifications, integrations with cloud apps [S]
Versions: V1 pages tree+core blocks+slash menu+storage; V2 remaining blocks+columns+toggles+synced blocks+templates; V3 databases (properties+table view+filters/sorts/groups); V4 board+list+gallery views; V5 calendar+timeline+relations+rollups+formulas; V6 import/export+charts+buttons+history. 6 versions.

## 3. Whiteboard (inspired by Miro)  rows R36a-R36l
- Canvas: infinite pan/zoom, minimap, grid and snap, rulers/alignment guides, layers/z-order, lock, group, align/distribute, undo/redo, multi-select, copy/paste across boards [L]
- Objects: sticky notes (colors, sizes), text, shapes (rectangles, circles, triangles, arrows, callouts, full flowchart set: process, decision, terminator, data, document, database, etc.), freehand pen/highlighter, lines, images, files, links, emoji/stickers (own glyph set), tables, cards, code snippet, icons [L]
- Connectors: smart straight/elbow/curved, snap to shapes, labels, arrowheads, follow on move [L]
- Frames, containers, sections, board navigation by frame, templates library (local: kanban, retro, SWOT, flowchart, user journey, mind map, brainstorm, wireframe, org chart) [L]
- Mind map mode (tab/enter to add children, auto layout, collapse), flowchart auto-layout, diagram from text (Mermaid-like source to shapes) [L]
- Comments (local, with resolve, author = local profile), tags, voting dots, timer, presentation mode (frame by frame), focus mode [L]
- Export PNG, SVG, PDF, JSON board file, import images/PDF pages, open older boards [L]
- Real-time multi-user cursors, cloud boards, share links, video chat, guests, integrations (Jira etc.), AI features [S]
Versions: V1 canvas+stickies+shapes+text+pen+connectors+select/group+export; V2 frames+templates+comments+presentation mode; V3 mind map+flowchart auto-layout+diagram-from-text+tables/cards+import. 3 versions.

## 4. Database tool parity (SSMS / DBeaver-style)  rows R38a-R38p
Existing: dbstudio, dbclient, dbadminui, dbtabledesign, erdcanvas. Full gap table must be re-audited against the real engines; known target list:
- Connections: SQLite, PostgreSQL, MySQL/MariaDB, SQL Server, MongoDB, Redis, others via drivers; connection manager with folders, SSL, SSH tunnel, environments, passwords never stored in clear (vault-style prompt each time or OS keyring) [L]
- Navigator: servers > databases > schemas > tables/views/procedures/functions/triggers/events/sequences/indexes/users/roles, filter, refresh, DDL view per object, dependencies [L]
- SQL editor: tabs, completion with schema awareness, formatting, snippets, history, parameters, multiple statements, execute selection, explain/plan visual, cancel, script runner, result sets as grid/text/json, export CSV/JSON/SQL/Excel, import wizard [L]
- Data editor: edit/insert/delete rows, filter/sort, FK navigation, BLOB/JSON viewer, transactions (commit/rollback), find/replace [L]
- Designer: tables, columns, constraints, indexes, FKs, alter scripts, ERD (diagram from schema, both directions), data generator [L]
- Admin: users/roles/grants, backup/restore, sessions/locks viewer, server status, slow queries, vacuum/analyze where supported [L]
- Compare: schema compare and data compare with sync script, snapshot diff [L]
- Mongo: collections, documents tree/JSON, aggregation builder, indexes [L]
- Cloud-hosted engines need their own server and credentials: we connect, we do not host [S]. SQL Server agent jobs, Always On, replication: server-side features that need the real server; shown only when connected to one [S]. Anything needing a driver absent from the machine is reported as "غير مثبّت" with the install command, never faked.
Versions: V1 audit vs R07/R38 + navigator completion; V2 SQL editor parity; V3 data editor + import/export; V4 designer/ERD parity; V5 admin; V6 compare; V7 Mongo/Redis parity. 7 versions. Each version tested against real PostgreSQL/MySQL/SQL Server/Mongo servers where I can start them here; engines I cannot start here will be marked untested.

## Combined proposed order (for you to set)
1 sweep+frames+register verification  2 re-check R01-R32  3 DB tool V1-V2  4 PDF-as-code  5 MLOps/LLMOps/AI-builder gaps  6 vault V1-V4  7 whiteboard V1-V3  8 pages/databases V1-V6  9 DB tool V3-V7.
Rough total: about 26 versions on top of the current work. Each ships with frames, tests against real data and its AR+EN guide pages.
