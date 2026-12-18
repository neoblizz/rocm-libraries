#!/usr/bin/env bash
# Usage: tools/steer10/finalize_replica.sh REF [REF...]
# Read-only replica of orchestration/finalize-history.sh for a published ref (e.g. origin/pt/NAME), run from this
# checkout: does not fetch inside, or touch, another session's worktree. Prints contains_old_base and host_hits
# per ref. Never prints the host-name pattern itself (only its length as a sanity check).
set -euo pipefail
here=$(cd "$(dirname "$0")/../.." && pwd)
OLD=$(cat "$HOME/pt-local/old-polymorphic-tensile-tip.txt")
eval "$(grep -m1 '^P=' "$here/orchestration/finalize-history.sh")"
echo "pattern_length=${#P}"
for ref in "$@"; do
  tip=$(git rev-parse "$ref")
  old_base=$(git merge-base --is-ancestor "$OLD" "$tip" && echo yes || echo no)
  hits=$(git log -p "$tip" --not "$OLD"^ --format= 2>/dev/null | grep -ciE "$P" || true)
  echo "$ref tip=$(echo "$tip" | cut -c1-11) contains_old_base=$old_base host_hits_in_history=$hits"
done
