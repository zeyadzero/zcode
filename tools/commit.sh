#!/bin/sh
# usage: tools/commit.sh "message"   (runs the Arabic guards on the staged diff, then commits)
cd "$(git rev-parse --show-toplevel)" || exit 1
git add -A
sh tools/pre-commit || { echo "guards failed, not committing"; exit 1; }
git commit -qm "$1" && echo committed
