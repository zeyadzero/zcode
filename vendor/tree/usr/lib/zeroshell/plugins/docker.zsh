# name: docker
# description: Docker + docker-compose shortcuts (dps, dimg, dcup, dclogs)
# version: 1.0
# zeroshell bundled plugin - Developed by Eng. Zeyad Hossam

alias d='docker'
alias dps='docker ps'
alias dpsa='docker ps -a'
alias dimg='docker images'
alias dexec='docker exec -it'
alias dlogs='docker logs -f'
alias dprune='docker system prune'

abbr -a dcup 'docker compose up -d'
abbr -a dcdown 'docker compose down'
abbr -a dclogs 'docker compose logs -f'
abbr -a dcps 'docker compose ps'
