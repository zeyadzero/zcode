# zterminal: tell me when a long command finishes (zsh).
# Same contract as /usr/share/zterminal/zterminal-bashrc and the fish hook:
# zterminal puts ZTERM_NOTIFY=1 and ZTERM_NOTIFY_AFTER=<seconds> in the shell's
# environment, and each shell notifies in its own way.
#
# ZT_NOTIFY_OWN is set by a shell that already notifies on its own (zeroshell
# exports ZT_NOTIFY_OWN=zeroshell). This hook then steps aside, so the user
# gets one alert, not two.
[ -n "$ZTERM_NOTIFY" ] || return 0
[ -n "$ZT_NOTIFY_OWN" ] && return 0

typeset -g __zt_start=0
__zt_preexec() { __zt_start=$SECONDS }
__zt_precmd() {
  local d=0
  (( __zt_start )) && d=$(( SECONDS - __zt_start ))
  __zt_start=0
  (( d >= ${ZTERM_NOTIFY_AFTER:-10} )) || return 0
  if (( $+commands[notify-send] )); then
    ( notify-send zterminal "command finished after ${d}s" >/dev/null 2>&1 & )
  else
    print -n $'\a' >/dev/tty 2>/dev/null
  fi
}
autoload -Uz add-zsh-hook 2>/dev/null
if (( $+functions[add-zsh-hook] )); then
  add-zsh-hook preexec __zt_preexec
  add-zsh-hook precmd __zt_precmd
else
  preexec_functions+=(__zt_preexec)
  precmd_functions+=(__zt_precmd)
fi
