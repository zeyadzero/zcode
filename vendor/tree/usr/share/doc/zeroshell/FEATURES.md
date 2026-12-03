# zeroshell feature checklist per shell
Develop By Zeyad Hossam

Legend: [x] done  [~] partial/approximation  [ ] planned

## bash
- [x] pipes, redirects (> >> < 2> 2>>), background &, jobs/fg/wait
- [x] real tty job control (Ctrl-Z stops to jobs, fg hands back the terminal) - v1.1
- [x] aliases, functions, local - v1.1
- [x] variables, export, $((arith)), $(cmdsub), `backticks`
- [x] if/elif/else, for, while, case/esac - v1.1
- [x] test/[ and [[ ]] (glob ==, =~, &&, ||, !, -f/-d/-e/-v...) - v1.1
- [x] indexed arrays + associative arrays (declare -A) - v1.1
- [x] here-docs (<<, <<-), here-strings (<<<) - v1.1
- [x] process substitution <(cmd) ; >(cmd) runs right after the command - v1.1 (~)
- [x] brace expansion {a,b,c} {1..10} {01..10} {a..z} - v1.1
- [x] set -e / -u / -x / -o pipefail - v1.1
- [x] trap (EXIT ERR INT TERM ...) - v1.1
- [x] getopts - v1.1
- [x] (( arith )) command, let - v1.1
- [x] history file + history builtin
- [x] select loop (menu, REPLY, PS3, break/continue) - v1.4
- [x] coproc + print -p / read -p - v1.4 (~) one coproc at a time per name, pipes only (no socketpair)
- [x] here-doc body parameter expansion (unquoted delimiter expands $var/$()/$(( ))/backticks; quoted stays literal) - v1.4
- [x] full POSIX grammar edge cases + namerefs - v1.4: namerefs (declare -n, read + write-through) done; v1.13: one-line `if c; then x; fi` done (incl. else/elif chains); v1.13.1: one-line `for/while ..; do ..; done` done (quotes honored, nesting and mid-line starts work, `; fi; next` tails run, `while` exit status matches bash); a nested one-line if is refused, not mis-split; v1.18: nested arrays (arrays of arrays) added as a zeroshell extension beyond bash: m=( (1 2) (3 4) ), ${m[0][1]}, ${#m[@]} rows, ${#m[0]} row length, m+=( (5 6) ), m[0][1]=x
- [x] shopt: globstar, nullglob, dotglob, nocaseglob (real glob behavior changes) + autocd - v1.4

## zsh
- [x] prompt themes (default/classic/fish/minimal) with git branch
- [x] AUTO_CD, CORRECT, HIST_IGNORE_DUPS (setopt/unsetopt)
- [x] pushd/popd/dirs
- [x] print, whence - v1.1
- [x] zsh-style Tab menu completion (multi-column, arrows/Tab cycle) - v1.2
- [x] glob qualifiers *(.) *(/) *(@) *(x) *(r) *(w) - v1.2
- [x] recursive glob ** - v1.2
- [x] AUTO_PUSHD option - v1.2
- [x] =cmd expansion (=ls -> /usr/bin/ls) - v1.2
- [x] glob qualifiers: size/time/owner (Lk+100, Lm-2, m-1, mh+2, mm-30, u:name:, u1000) + a/c times - v1.5
- [x] EXTENDED_GLOB semantics: ^pat negation, pat1~pat2 exclusion, x#/x##, (ab)## groups - v1.5 (~) combined with ** the special components are skipped
- [x] programmable completion: compdef/compadd + csh complete/uncomplete register static word lists used by the Tab menu; v1.13: restricted zsh completion functions (compadd-only bodies); v1.15: unrestricted - compdef _func cmd runs the body as ordinary shell code (loops, if/else, pipes, command substitution) and collects every compadd word, like zsh; stray stdout is swallowed so the menu stays clean; real compadd builtin (prints its words outside completion)
- [x] vared edits a variable with full line editing - v1.5; v1.14: zle -N creates widgets from shell functions and bindkey binds them live (BUFFER/CURSOR shared like zsh; builtin widgets bindable too; bindkey -r removes); v1.16: zle -A widget aliases, zle -U undefines (its bindings go too), zle -M prints below the prompt, and full keymaps: bindkey -l/-N/-A/-D/-M, bind in any named map, switch the live keymap with bindkey -M MAP
- [x] named dirs: hash -d name=path, cd ~name - v1.5

## fish
- [x] autosuggestions from history
- [x] live syntax highlighting (valid/unknown command, strings, vars, ops)
- [x] smart completion (commands, builtins, aliases, functions, paths)
- [x] abbreviations (abbr -a / -e)
- [x] friendly greeting plugin
- [x] universal variables: set -U var value, persisted across sessions in ~/.zeroshell/universal, set -e erases - v1.6
- [x] web-based config: fish_config serves a LIVE config UI on localhost (theme/colors/options/prompt symbol, applies to the running shell immediately, opens in a browser when possible) - v1.6 wrote a static page, v1.14 made it live
- [x] fish scripting syntax: set x val (no =), set -e, string length/upper/lower/trim/replace/split/repeat/sub, function name ... end - v1.6

## csh
- [x] history substitution !! !$ !^ !n ^old^new
- [x] set var = value, setenv/unsetenv - v1.1
- [x] aliases
- [x] csh script syntax: foreach/end, while/end, switch/case/breaksw/default/endsw, @ var = expr arithmetic - v1.5
- [x] complete/uncomplete (static word-list form) - v1.5

## zeroshell extras
- [x] plugin system (list/info/enable/disable/install/remove) + bundled plugins
- [x] bilingual AR/EN help: `help` (English) + `مساعدة` (Arabic), both with per-topic pages (`help cd`, `مساعدة السجل`); `man` via man-db (declared dependency); "Develop By Zeyad Hossam" bar - v1.11.3
- [x] zero text editor (nano-easy + vim-power) - v1.2
- [x] zero creates missing files on save - v1.2
- [x] zero: undo/redo, selection+cut/paste, search/replace, syntax highlight, buffers + splits, vim :commands - v1.2
- [x] kill %job builtin - v1.2
- [x] color builtin: color list / set <item> <color> / reset (names, 0-255, #hex) - v1.3
- [x] colors persisted in ~/.zeroshell/colors - v1.3
- [x] ls/dir colors for file types + custom extensions via LS_COLORS (ls.dir, ls.exec, ls.link, ls.ext.*) - v1.3
- [x] customizable prompt (user/host/path/git/symbol), syntax highlighting, autosuggest, completion menu, error color - v1.3
- [x] zero editor syntax colors from the same colors file (editor.keyword/string/comment/number) - v1.3
- [x] English-only status bar - v1.3
- [x] English-only startup banner (Arabic brand line removed everywhere) - v1.4
- [x] break / continue builtins in for/while/select loops - v1.4
- [x] configurable prompt symbol: `prompt symbol <char>`, default » on UTF-8 / > fallback, persisted - v1.4

- [x] Ctrl+R atuin-like full-screen fuzzy history search (dedup, most-recent-first, subsequence scoring, arrows + Enter + ESC) - v1.11
- [x] dangerous-command confirmation guard: rm -rf on critical paths, mkfs, dd to devices, fork bomb, recursive chmod/chown on /, shred/wipefs, curl|sh - asks for an explicit "yes" first; `unsetopt DANGER_CONFIRM` disables - v1.11
- [x] `explain` builtin: bilingual command/flag explainer, Egyptian Arabic by default, `-e` for English, unwraps sudo, splits pipelines - v1.11

## scoreboard (v1.18.0)
- closed: 68 of 68 checklist items (bash 19, zsh 13, fish 8, csh 5, extras 18)
- partial: 0
- remaining: 0 - the checklist is fully closed
- v1.20.1: suggestions deduped (an alias shadowing a PATH command appears
  once); option completion universalized - fallback chain man -> --help ->
  -h / trailing 'help' (whitelisted dispatchers) -> packed usage lines
  (ssh-style [-46AaCf]) -> bash-completion script data; nested subcommand
  paths resolve with parent fallback (git remote add -> git remote -> git);
  probing never blocks (stdin closed); the safe -h whitelist now covers
  the devops fleet (aws, gcloud, az, podman, kubectl family, helm,
  terraform, ansible, nginx, jq, ...)
- v1.20.0 closed: live option completion - type - or -- after any
  command and its full option list appears in the menu with short
  descriptions, parsed from the command's man page (or --help output, or
  -h for whitelisted subcommand dispatchers like git/docker/kubectl);
  git-style two-line help entries are understood; results cached in
  ~/.cache/zeroshell/options.json keyed by binary mtime; subcommands
  resolve (git commit -); off via unsetopt OPTION_COMPLETE
- v1.18.0 closed: nested arrays (m=( (1 2) (3 4) ), ${m[0][1]}, ${#m[@]},
  m+=( ... ), m[i][j]=x); bash-exact IFS splitting for non-whitespace IFS
  chars (a::b with IFS=: -> a "" b, trailing delimiter dropped, IFS
  whitespace absorbed around delimiters - verified against real bash); and
  `set -- a b c` / `set a b c` now assign the positional parameters
- v1.17.0 closed: IFS field splitting after unquoted expansion (`for x in
  $(seq 1 3)` iterates 1, 2, 3; quoted text and assignment RHS never split;
  custom IFS honored); $(...) now captures builtin and external output
  through one shared fd, preserving the exact interleaving order; and
  `zeroshell -c` accepts any script - one-line and multi-line function
  definitions included
- also in v1.14.0: command substitution $(...) captures external-command
  output at the fd level
