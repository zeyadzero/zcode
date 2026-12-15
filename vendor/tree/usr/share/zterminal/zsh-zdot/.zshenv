# zterminal: our own zsh start directory (ZDOTDIR).
# The user's real startup files are sourced first, in their original order, so
# the shell behaves exactly as it does outside zterminal. Nothing of theirs is
# edited or replaced.
: ${ZT_REAL_ZDOTDIR:=$HOME}
[ -f "$ZT_REAL_ZDOTDIR/.zshenv" ] && . "$ZT_REAL_ZDOTDIR/.zshenv"
