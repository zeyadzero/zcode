# Z Code bash debug driver. Loaded through BASH_ENV by zcode.bashadapter, so the
# debugged script runs unchanged ($0, arguments, stdin all untouched).
# Protocol (tab separated lines): driver -> adapter on fd $ZC_FD_OUT, adapter -> driver on fd $ZC_FD_IN.
unset BASH_ENV
[ -n "${ZC_DBG_ACTIVE:-}" ] && return 0
export ZC_DBG_ACTIVE=1
__zc_self=${BASH_SOURCE[0]}
__zc_o=$ZC_FD_OUT
__zc_i=$ZC_FD_IN
__zc_base=" $(compgen -v | tr '\n' ' ') "
declare -A __zc_cond=() __zc_hit=() __zc_log=() __zc_cnt=() __zc_has=()
__zc_mode=${ZC_START_MODE:-cont}
__zc_depth=0
__zc_last=
__zc_n=0
__zc_exc=0
__zc_frames=()

__zc_dec() { printf '%s' "$1" | base64 -d 2>/dev/null; }

# handle one adapter command; return 0 when the command resumes the program
__zc_cmd() {
  local c="$1" a="$2" b="$3" cc="$4" d="$5" e="$6" k n v
  case "$c" in
    stack)
      for k in "${__zc_frames[@]}"; do printf 'FRAME\t%s\n' "$k" >&"$__zc_o"; done
      printf '.\n' >&"$__zc_o" ;;
    vars)
      for n in $(compgen -v); do
        case "$n" in __zc_*|ZC_*|BASH*|FUNCNAME|PIPESTATUS|_|LINENO|SECONDS|RANDOM|EPOCH*|SRANDOM) continue;; esac
        [[ "$__zc_base" == *" $n "* ]] && continue
        v=$(declare -p "$n" 2>/dev/null) || continue
        printf 'VAR\t%s\n' "${v//$'\n'/\\n}" >&"$__zc_o"
      done
      printf '.\n' >&"$__zc_o" ;;
    eval)
      local expr out
      expr=$(__zc_dec "$a")
      if [[ "$expr" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]]; then
        out=$(declare -p "$expr" 2>&1)
        out=${out#*=}
        [[ "$out" == \"*\" ]] && { out=${out#\"}; out=${out%\"}; }
      elif [[ "$expr" =~ ^[-+*/%()\ 0-9A-Za-z_\<\>=\!\&\|\^~?:]+$ ]] && out=$(( $expr )) 2>/dev/null; then
        :
      else
        out=$(eval "$expr" 2>&1)
      fi
      printf 'VAL\t%s\n.\n' "${out//$'\n'/\\n}" >&"$__zc_o" ;;
    bp)
      k="$a:$b"
      __zc_has[$k]=1
      [[ "$cc" == "-" ]] && __zc_cond[$k]= || __zc_cond[$k]=$(__zc_dec "$cc")
      [[ "$d" == "-" ]] && __zc_hit[$k]= || __zc_hit[$k]=$d
      [[ "$e" == "-" ]] && __zc_log[$k]= || __zc_log[$k]=$(__zc_dec "$e")
      __zc_cnt[$k]=0
      return 1 ;;
    clearbp)
      for k in "${!__zc_has[@]}"; do
        [[ "$k" == "$a:"* ]] && { unset "__zc_has[$k]" "__zc_cond[$k]" "__zc_hit[$k]" "__zc_log[$k]" "__zc_cnt[$k]"; }
      done
      return 1 ;;
    exc) __zc_exc=$a; return 1 ;;
    go) return 0 ;;
    step|next|out|cont)
      __zc_mode=$c; __zc_depth=$__zc_curdepth; return 0 ;;
  esac
  return 1
}

__zc_poll() {
  local c a b cc d e
  while IFS=$'\t' read -r -t 0 -u "$__zc_i" 2>/dev/null; do
    IFS=$'\t' read -r -u "$__zc_i" c a b cc d e || break
    __zc_cmd "$c" "$a" "$b" "$cc" "$d" "$e"
  done
}

__zc_stop() {
  local c a b cc d e
  printf 'STOP\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4" >&"$__zc_o"
  while IFS=$'\t' read -r -u "$__zc_i" c a b cc d e; do
    __zc_cmd "$c" "$a" "$b" "$cc" "$d" "$e" && return 0
  done
  exit 0      # adapter went away
}

__zc_frames_build() {
  # called from __zc_trap/__zc_err: FUNCNAME[2] is the debugged code's function
  local n=${#FUNCNAME[@]} i
  __zc_frames=("${FUNCNAME[2]:-main}"$'\t'"$1"$'\t'"$2")
  for ((i = 2; i < n - 1; i++)); do
    [[ "${FUNCNAME[i]}" == main ]] && break
    __zc_frames+=("${FUNCNAME[i+1]:-main}"$'\t'"${BASH_SOURCE[i+1]}"$'\t'"${BASH_LINENO[i]}")
  done
}

__zc_trap() {
  local - ; set +eu +x
  local f="$1" l="$2" d="${3:-0}" k why=
  [[ "$f" == "$__zc_self" ]] && return 0
  k="$f:$l:$d"
  [[ "$k" == "$__zc_last" ]] && return 0
  __zc_last=$k
  (( ++__zc_n % 20 == 0 )) && __zc_poll
  if [[ -n "${__zc_has[$f:$l]:-}" ]]; then
    local bk="$f:$l" c h
    c=${__zc_cond[$bk]}
    if [[ -z "$c" ]] || eval "$c" >/dev/null 2>&1; then
      __zc_cnt[$bk]=$(( ${__zc_cnt[$bk]} + 1 ))
      h=${__zc_hit[$bk]}
      if [[ -z "$h" ]] || (( __zc_cnt[$bk] >= h )); then
        if [[ -n "${__zc_log[$bk]}" ]]; then
          printf 'LOG\t%s\n' "$(eval "echo \"${__zc_log[$bk]}\"" 2>&1)" >&"$__zc_o"
        else
          why=breakpoint
        fi
      fi
    fi
  fi
  if [[ -z "$why" ]]; then
    case "$__zc_mode" in
      step) why=step ;;
      next) (( d <= __zc_depth )) && why=step ;;
      out)  (( d <  __zc_depth )) && why=step ;;
    esac
  fi
  [[ -z "$why" ]] && return 0
  if [[ "$why" == step ]]; then       # the "name() {" header line is not a statement to stop on
    local __t
    __t=$(sed -n "${l}p" "$f" 2>/dev/null)
    [[ "$__t" =~ ^[[:space:]]*(function[[:space:]]+)?[A-Za-z_][A-Za-z0-9_:.-]*[[:space:]]*(\(\))?[[:space:]]*\{[[:space:]]*(#.*)?$ ]] && return 0
  fi
  if [[ "$__zc_entry" == 1 ]]; then why=entry; __zc_entry=0; fi
  __zc_curdepth=$d
  __zc_frames_build "$f" "$l"
  __zc_stop "$why" "$f" "$l" "$d"
  __zc_last=$k
  return 0
}

__zc_err() {
  local - ; set +eu +x
  local rc="$1" f="$2" l="$3" d="${4:-0}"
  (( __zc_exc )) || return 0
  [[ "$f" == "$__zc_self" ]] && return 0
  __zc_curdepth=$d
  __zc_frames_build "$f" "$l"
  __zc_stop "exception:command failed with exit code $rc" "$f" "$l" "$d"
  return 0
}

__zc_entry=${ZC_ENTRY:-0}
set -T
__zc_wait_go() {
  local c a b cc d e
  while IFS=$'\t' read -r -u "$__zc_i" c a b cc d e; do
    __zc_cmd "$c" "$a" "$b" "$cc" "$d" "$e" && return 0
  done
  exit 0
}
__zc_wait_go
trap '__zc_trap "${BASH_SOURCE[0]}" "$LINENO" "${FUNCNAME[@]+${#FUNCNAME[@]}}"' DEBUG
trap '__zc_err "$?" "${BASH_SOURCE[0]}" "$LINENO" "${FUNCNAME[@]+${#FUNCNAME[@]}}"' ERR
set -E
