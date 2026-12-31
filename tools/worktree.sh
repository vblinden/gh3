#!/bin/sh
# A git worktree that shares the extracted disc. Usage: tools/worktree.sh NAME
set -eu
cd "$(dirname "$0")/.."
root=$(pwd)
mkdir -p tmp/wt
git worktree add -q -b "$1" "tmp/wt/$1" main
for d in disc expanded decomp; do ln -s "$root/$d" "tmp/wt/$1/$d"; done
echo "$root/tmp/wt/$1"
