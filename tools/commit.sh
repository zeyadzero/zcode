#!/bin/sh
# usage: tools/commit.sh "message" [path ...]
#
# 11 Dec: this script used `git add -A`, so it swept every untracked file in the tree
# into the commit. It swept a 554 KB copy of the register that nobody meant to add, and
# the next stray would not have been so obvious. Now it stages tracked changes only, plus
# the paths you name. Nothing else can enter a commit through this door.
cd "$(git rev-parse --show-toplevel)" || exit 1
msg="$1"
[ -n "$msg" ] || { echo "usage: tools/commit.sh \"message\" [path ...]"; exit 2; }
shift
git add -u || exit 1
if [ $# -gt 0 ]; then
    git add -- "$@" || exit 1
fi

staged=$(git diff --cached --name-only)
[ -n "$staged" ] || { echo "nothing staged, not committing"; exit 1; }

# a document that belongs outside the tree, and anything large, stops here by name
bad=$(printf '%s\n' "$staged" | grep -E '^(REGISTER-.*\.md|.*\.(pdf|tsv|xlsx))$' || true)
if [ -n "$bad" ]; then
    echo "refusing: these belong outside the tree:"; printf '  %s\n' $bad
    git reset -q -- $bad
    exit 1
fi
big=$(git diff --cached --numstat | awk '$1 > 4000 {print $3}')
if [ -n "$big" ]; then
    echo "refusing: these staged files are over 4000 added lines:"; printf '  %s\n' $big
    exit 1
fi

echo "staged:"; printf '  %s\n' $staged
untracked=$(git ls-files --others --exclude-standard)
if [ -n "$untracked" ]; then
    echo "left alone (untracked, not named):"; printf '  %s\n' $untracked
fi
sh tools/pre-commit || { echo "guards failed, not committing"; exit 1; }
git commit -qm "$msg" && echo committed
