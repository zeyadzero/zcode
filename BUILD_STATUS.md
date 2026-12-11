# Build status - running list

One list, kept exact. "Driven" means the feature was run on a real screen or
against a real server in this sandbox. Everything else is listed as unproven.

## Release shape (set Dec 5)

Split so a version he installs carries less untested surface at once:

- **3.92.0** - the new panels on their own (password vault, SSH/SFTP, PDF as
  code, notes library, AI assistant).
- **3.93.0** - auto-update, RPM packaging and the Windows build.

Nothing goes to 1.0 without him installing a build and saying so.

## Built and driven

- **Password vault** (local): first-run master password, add/edit/delete, reveal,
  copy, Lock, restart showing locked, wrong password rejected, entry intact after
  restart, Arabic mode. Unproven: the 5-minute idle auto-lock, clipboard read-back.
- **SSH/SFTP**: key auth and password auth against a paramiko server on
  127.0.0.1:2222 - connect, browse, open a remote file in a tab, new file,
  upload, download (byte-exact), rename, delete, save-back. Unproven: Sudo
  toggle, Shell in terminal, docker/podman/k8s connection kinds, stock OpenSSH
  interop (no installable openssh-server in this sandbox).
- **PDF as code**: Markdown in, live preview, A4/Letter, export through QPrinter,
  page numbers, margins measured with pdftotext -bbox. Gaps: no in-app viewer,
  no page-break control, no styled headers/footers, no images, no syntax
  highlighting.
- **Notes library** (Obsidian-like, V1): open a folder, recursive .md list,
  search (text/regex/tag/folder/name), editor with Ctrl+S, new note, follow
  [[wikilink]] and [[link|alias]], backlinks, unlinked mentions, tags and tag
  index, outline, rename with link repointing, Arabic mode, and a link graph
  drawn by linkpanel.GraphCanvas. Gaps: no canvas, no daily notes, no templates,
  no export, no preview pane, no YAML property editor.
- **AI assistant**: multi-turn chat with streaming replies, Stop mid-answer, Clear,
  Copy reply, Insert into the editor at the cursor, Settings (provider, base URL,
  model, session-only key), Test connection, Fetch models, honest error lines
  (wrong key shows the provider's HTTP 401). Driven end to end against a local
  OpenAI-compatible stub on 127.0.0.1:8791. NOT proven against a real provider:
  no real key here, and no network from the app to OpenAI/Anthropic.
- **Auto-update**: repo setting (owner/name, nothing hardcoded), a background
  check on start and every 6 hours, a passive banner with Update/Later, the
  .deb downloaded with its .sha256 and the checksum checked before anything is
  installed, install through pkexec dpkg -i, and the real exit code of that
  process read back before the app says anything. Success, refused admin prompt
  and checksum mismatch each get their own dialog, and the banner comes back
  with Update enabled after a failure. Driven against a local release feed on
  127.0.0.1 with a dummy .deb: banner, verified download, exit 0, exit 126,
  tampered sha256 (package deleted, nothing installed). Every updater refusal
  is a bilingual pair, so the dialog is one language in either mode. Unproven: a real GitHub
  release, a real root dpkg install (the pkexec step ran through a stand-in
  that returns the same exit codes), and the terminal fallback for machines
  without pkexec.
- **i18n sweep** of the generic tool-tab labels. Still English in Arabic mode:
  HTTP client Headers/Body/Resp headers, "unified" in the diff view, product names.

## Built but not driven

- Nothing currently. Every panel above has been run on screen; the "unproven"
  items inside each line are the only unverified parts.

## Not built, in the order set

1. **AI** - built and driven against the local stub; a real provider still needs his key.
2. **Auto-update** - built and driven against the local feed; a real GitHub release
   and a real root install are still unproven.
3. **RPM packaging**.
4. **Windows build** (cannot be proven in this sandbox).

Parked or blocked elsewhere:
- Whiteboard/canvas for the notes library - deferred by the parent.
- RTL layout mirroring - separate decision for Zeyad; not started on purpose.
- Tree right-click truncate/drop path - open item, not scheduled.
- Stock OpenSSH interop and any server that cannot run here - needs his machine.

## Tool-strip reload (⟳) - which pages really reload

The button calls `reload()` or `refresh()` on the page that is showing. Two traps:

1. Qt's own `QTextBrowser.reload()` / `QTextEdit.reload()` exist on every text view, so a page
   built on one looks like it has a reload and the button reports success for doing nothing.
   `mainwindow._qt_builtin_slot()` rejects those; a page must define its own reload/refresh.
2. A page whose reload returns `False` is reported as "this tool has nothing to reload".

Matrix measured on 2026-12-06 by walking every tool tab (`/tmp/clip/app_db20.py`):

| page | reload |
|---|---|
| Notes | yes |
| Tool Installer | yes |
| Data / DB panel (Connections, Client, ...) | yes (`DBPanel.reload`) |
| JSON⇄YAML, .env, Crypto, Quick, Toolbox, Tools, Link, Z Draw, Net Lab, ShTrace, PDF, Plugins | no |

A new tool page that holds state should define `reload()`; one that holds nothing should not
add a fake one - the button will say so honestly.

## Proof rig stand-ins (read before trusting a proof line)
- **Cron panel, Run now / Last run**: the machine has no `crontab` binary, so the
  listing was driven against a stand-in `crontab` on PATH that keeps its file on
  disk. That proves the panel's own code path and the run record; it does not
  prove a real cron daemon. UNPROVEN: the 900 s timeout branch on Run now.
- **Vagrant panel, SSH and Console**: `vagrant` is not installed, so both buttons
  were driven against a stand-in `vagrant` that logs its argv. That proves the
  command, its working folder and the terminal-tab wiring; it does not prove a
  real VM session or a real provider display window.
