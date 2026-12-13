# name: git
# description: Git aliases + fish-style abbreviations (gs, gd, gp, gl)
# version: 1.0
# zeroshell bundled plugin - Developed by Eng. Zeyad Hossam

alias g='git'
alias gst='git status'
alias gcm='git commit -m'
alias gco='git checkout'
alias gb='git branch'
alias glog='git log --oneline --graph --decorate'

abbr -a gs 'git status'
abbr -a gd 'git diff'
abbr -a gp 'git push'
abbr -a gl 'git pull'
abbr -a ga 'git add'
abbr -a gaa 'git add .'
