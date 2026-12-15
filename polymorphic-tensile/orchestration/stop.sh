#!/usr/bin/env bash
# Usage: stop.sh NAME [--kill]
n="$1"; touch "$HOME/pt-worktrees/$n/polymorphic-tensile/sessions/$n/STOP"
[ "$2" = "--kill" ] && tmux kill-session -t "pt-$n" && echo "killed pt-$n" || echo "STOP set for $n"
