# zterminal: source the user's own .zshrc, then add the long-command hook.
: ${ZT_REAL_ZDOTDIR:=$HOME}
[ -f "$ZT_REAL_ZDOTDIR/.zshrc" ] && . "$ZT_REAL_ZDOTDIR/.zshrc"
[ -f /usr/share/zterminal/zterminal-notify.zsh ] && . /usr/share/zterminal/zterminal-notify.zsh
