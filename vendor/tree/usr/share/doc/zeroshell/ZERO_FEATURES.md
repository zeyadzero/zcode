# zero editor feature checklist (vim + nano coverage)
Develop By Zeyad Hossam

Legend: [x] done  [~] partial/approximation  [ ] planned

zero is modeless by design (nano-easy first); vim power comes through
:commands. A real opt-in vim mode is planned for 2.3.

## nano compatibility
- [x] ^O save (write out)
- [x] ^X exit (asks when modified)
- [x] ^F search forward
- [x] ^R search & replace
- [x] ^K cut line/selection
- [x] ^U paste
- [x] ^A mark/select text (nano ^^ equivalent)
- [x] ^_ go to line
- [x] ^G help screen
- [x] ^Z undo / ^Y redo (nano: M-U / M-E)
- [x] on-screen shortcut bar
- [x] creates missing file on save
- [x] ^C cursor position report (line/col/char + percentage) - v2.0
- [x] ^J justify paragraph (reflow to 72 cols) - v2.0
- [x] spell check via :spell (aspell/hunspell/ispell, else system or bundled wordlist) - nano's ^T stays the :command key in zero - v2.0, fallback chain v2.6
- [x] M-\ line-wrap toggle (soft wrap) - v2.2
- [x] mouse: click places cursor (any window), drag-select, wheel scroll - v2.0, drag+wheel v2.6

## vim modes
- [x] normal/insert mode split (opt-in :set vimode / zero --vim) - v2.3
- [x] visual mode charwise (v) - v2.3
- [x] visual line mode (V) - v2.3
- [x] visual block mode (Ctrl+V: d/y/x rect, I/A/c insert on all lines) - v2.4

## vim motions (need vimode)
- [x] h j k l - v2.3
- [x] w b e ge (ge = back to end of previous word) - v2.3, ge v2.5
- [x] 0 $ ^ gg G - v2.3
- [x] { } paragraphs - v2.3
- [x] % matching bracket - v2.3
- [x] f/F/t/T char search with counts - v2.3
- [x] counts (3w, 5j, 2dd...) - v2.3

## vim operators (need vimode)
- [x] d/c/y + motion - v2.3
- [x] dd cc yy - v2.3
- [x] p P paste after/before, linewise-aware - v2.3
- [x] x X r s (plus D C Y) - v2.3
- [x] >> << indent operators + = smart reindent (==, =ip, =G: block rules for : { ( [ and dedent keywords) - v2.3, = v2.5

## text objects (need vimode)
- [x] iw aw - v2.3
- [x] i" a" i' a' (and i` a`) - v2.3
- [x] i( a( i{ a{ i[ a[ (and i< a<) - v2.3
- [x] ip ap - v2.3

## registers
- [x] unnamed default register (shared by ^K/^U) - v2.1
- [x] named registers "a - "z (Alt+" picker; ^K/^U use the active register) - v2.1
- [x] system clipboard register "+ via xclip/xsel/wl-copy/pbcopy, OSC52 terminal escape as fallback, internal register last - v2.1, OSC52 v2.6

## macros
- [x] macro record: Alt+q reg / Alt+q stop (modeless binding for vim q{reg}) - v2.1
- [x] macro replay: Alt+@ reg, Alt+. repeat-last - v2.1

## marks & jumps
- [x] marks: Alt+m set, Alt+' jump to exact position (modeless binding) - v2.1
- [x] jump list: real history (search, n/N, G, %, {, }, marks); modeless Alt+o/Alt+i, vim mode ^O back / ^I (Tab) forward - v2.1, vim keys v2.5
- [x] '' previous position: Alt+' then ' - v2.1

## folds
- [x] folds: Alt+z/Alt+Z in modeless mode; za/zc/zo/zR/zM in vim mode (no zf motion) - v2.2, vim keys v2.6
- [x] fold by selection, indent, {{{ }}} markers, and Python syntax (ast def/class blocks) - v2.2, syntax v2.6

## search & replace
- [x] plain-text search (^F) with wrap
- [x] replace with confirm-all (^R, :%s/a/b/g, :s/a/b)
- [x] live incremental search: ^F forward / ^B backward (jumps as you type, ESC cancels, ^W adds word) - v2.0
- [x] repeat search: M-n next / M-N previous (modeless editor, so Alt not plain n/N) - v2.0
- [x] regex in ^F/^R/:s with capture groups (\1) + plain-text fallback on invalid regex - v2.0
- [x] search word under cursor: M-* forward / M-# backward - v2.0
- [x] :s flags c (per-match confirm y/n/a) and i (ignorecase), plus g - v2.0

## ex commands
- [x] :w :q :q! :wq :N(w line)
- [x] :e FILE (open as new buffer)
- [x] :bn :bp :b N :buffers
- [x] :split :vsplit :close
- [x] :set number / :set syntax
- [x] :%s/a/b/g :s/a/b
- [x] :only (close other windows) - v2.2
- [x] :tabnew/:tabn/:tabp/:tabc tabs, each with its own window layout (Alt+t/Alt+T) - v2.2
- [x] :!cmd runs shell command into a scratch buffer - v2.2
- [x] :r FILE / :r !cmd insert file/command output after cursor - v2.2
- [x] :g/pat/cmd (global: d, s/old/new/[gi], p natively; any other :command runs per matching line, bottom-up, single undo) - v2.4, any-cmd v2.5
- [x] :mksession / :source session restore (tabs, splits, cursors; zero -S) - v2.4
- [x] window resize (:resize N/+N/-N, :vertical resize, ^W + - < > _ |) - v2.4

## display & editing
- [x] line numbers (on by default, :set number)
- [x] syntax highlighting (python-style generic) with editor.* colors
- [x] syntax languages: 20+ extensions + special filenames (Dockerfile, Makefile, CMakeLists, .bashrc, .zshrc, Gemfile...) - regex-based, not full grammars - v2.1
- [x] relative line numbers (:set relativenumber) - v2.2
- [x] autoindent + heuristic smart indent (openers/closers), :set noautoindent - v2.1
- [x] show matching bracket (bold underline at cursor) - v2.2
- [x] soft wrap long lines with visual up/down movement (Alt+\, :set wrap) - v2.2
- [x] whitespace/list mode (:set list shows tabs and trailing spaces) - v2.2

## completion & editing aids (user request, added in 2.1)
- [x] Ctrl+Space completion popup: buffer words + language keywords - v2.1
- [x] file-path completion in the same popup - v2.1
- [x] auto-close brackets/quotes with skip-over, :set noautopair - v2.1
- [x] Tab/Shift-Tab indent/unindent selection; :align CHAR and :retab - v2.1

## external formatters & filters (added in 2.2)
- [x] :% !cmd and :N,M!cmd filter lines through any shell command - v2.2
- [x] :format pipes the buffer through black/prettier/shfmt when installed - v2.2

## zero extras
- [x] multiple buffers (^N new, ^P cycle, :buffers)
- [x] window splits (^W cycle, :split :vsplit :close)
- [x] undo/redo stack
- [x] selection with arrows after ^A mark
- [x] bilingual UI where branded, Develop By Zeyad Hossam
- [x] config file ~/.zerorc (set ..., map ^X/M-x/letter :cmd) - v2.4
- [x] persistent undo (across sessions, ~/.local/state/zero/undo) - v2.4

## scoreboard (zero 2.6.0)
- closed: 88 of 88 checklist items
- partial: 0
- remaining: 0 - the checklist is fully closed.
Honest limits of the last five closes: OSC52 copy reaches the system
clipboard in terminals that support it (xterm/kitty/foot/iTerm2/Windows
Terminal/tmux), paste falls back to the internal register there; spell's
fallback wordlist flags unknown words but ranks no suggestions; syntax
folding covers Python (ast) - other languages still use indent/marker
folds; vim fold keys are za/zc/zo/zR/zM (no zf motion).
# never reached the key
  handler), :bN without a space, Enter vs ^J keycode conflict (curses.nonl).
