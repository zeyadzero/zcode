# Build status - running list

One list, kept exact. "Driven" means the feature was run on a real screen or
against a real server in this sandbox. Everything else is listed as unproven.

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
  index, outline, rename with link repointing, Arabic mode. Gaps: no graph, no
  canvas, no daily notes, no templates, no export, no preview pane, no YAML
  property editor.
- **i18n sweep** of the generic tool-tab labels. Still English in Arabic mode:
  HTTP client Headers/Body/Resp headers, "unified" in the diff view, product names.

## Built but not driven

- Nothing currently. Every panel above has been run on screen; the "unproven"
  items inside each line are the only unverified parts.

## Not built, in the order set

1. **AI** - next.
2. **Auto-update**.
3. **RPM packaging**.
4. **Windows build** (cannot be proven in this sandbox).

Parked or blocked elsewhere:
- Whiteboard/canvas for the notes library - deferred by the parent.
- RTL layout mirroring - separate decision for Zeyad; not started on purpose.
- Tree right-click truncate/drop path - open item, not scheduled.
- Stock OpenSSH interop and any server that cannot run here - needs his machine.
