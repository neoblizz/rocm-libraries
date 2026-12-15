#!/usr/bin/env bash
# Finalization check for a session branch pt/NAME after the polymorphic-tensile history rewrite.
# Usage: finalize-history.sh NAME [--fix]
# Reports whether pt/NAME still contains the pre-rewrite base (old tip recorded in ~/pt-local/old-polymorphic-tensile-tip.txt)
# or confidential host names in its history. With --fix, and only if the session is not running and the worktree is clean,
# rebases pt/NAME onto the rewritten base (replaying only its own commits). If the session's own commits contain host
# names it stops (exit 3) so the orchestrator can rewrite them content-preservingly; otherwise force-pushes with lease.
set -euo pipefail
n="$1"; fix="${2:-}"; b="pt/$n"; wt="$HOME/pt-worktrees/$n"
OLD=$(cat "$HOME/pt-local/old-polymorphic-tensile-tip.txt")
# host-name pattern, assembled from fragments so this tracked file does not spell the names out
P='\b('"$(printf %s aGFkZXN8b3BlbmFpLWhmfHJhZGhhfHJhaW5pZXJ8dnVsdHJ8YmFuZmZbYS16MC05Li1dKnxhaWhwYy1bYS16MC05Li1dKnxyb2NtLWZyYW1ld29yay0xM1thLXowLTkuLV0qfHRob3ItWzAtOV0= | base64 -d)"')\b'
git -C "$wt" fetch -q origin
tip=$(git -C "$wt" rev-parse HEAD)
old_base=$(git -C "$wt" merge-base --is-ancestor "$OLD" "$tip" && echo yes || echo no)
hits=$(git -C "$wt" log -p "$tip" --not "$OLD"^ --format= 2>/dev/null | grep -ciE "$P" || true)
echo "$b tip=$(echo $tip | cut -c1-11) contains_old_base=$old_base host_hits_in_history=$hits"
if [ "$fix" = "--fix" ] && { [ "$old_base" = yes ] || [ "$hits" != 0 ]; }; then
  if tmux has-session -t "pt-$n" 2>/dev/null && pgrep -f "pt-logs/$n.run.sh" >/dev/null; then echo "session pt-$n still running; not fixing"; exit 2; fi
  [ -z "$(git -C "$wt" status --porcelain)" ] || { echo "worktree dirty; not fixing"; exit 2; }
  remote=$(git -C "$wt" rev-parse "origin/$b" 2>/dev/null || echo "")
  git -C "$wt" rebase --onto origin/polymorphic-tensile "$OLD" "$b"
  if [ "$(git -C "$wt" log -p origin/polymorphic-tensile..HEAD --format= | grep -ciE "$P" || true)" != 0 ]; then
    echo "own commits still contain host names; needs orchestrator rewrite before pushing"; exit 3
  fi
  if [ -n "$remote" ]; then git -C "$wt" push --force-with-lease="refs/heads/$b:$remote" origin "HEAD:refs/heads/$b"; fi
  echo "fixed: $(git -C "$wt" rev-parse --short HEAD)"
fi
