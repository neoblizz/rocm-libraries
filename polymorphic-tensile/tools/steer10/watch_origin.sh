#!/usr/bin/env bash
# Usage: tools/steer10/watch_origin.sh END_EPOCH [PERIOD_S] [BRANCH...]
# Read-only watcher for steering: fetches the given pt/* branches from origin every PERIOD_S seconds and prints one line
# per new tip (workstation time, branch, short hash, committer time, subject), plus a line when this session's
# untracked ORCHESTRATOR.md changes. Writes nothing to git.
set -uo pipefail
end=$1; period=${2:-60}; shift 2 || true
branches=("$@"); [ ${#branches[@]} -gt 0 ] || branches=(codex-ga3-10 codex-eval10 codex-gfx1201-10 codex-review-11)
here=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
orch="$here/polymorphic-tensile/sessions/claude-steer-10/ORCHESTRATOR.md"
declare -A last
osum=""
while (( $(date +%s) < end )); do
  for b in "${branches[@]}"; do
    git -C "$here" fetch -q origin "pt/$b" 2>/dev/null || continue
    tip=$(git -C "$here" rev-parse --short=11 "origin/pt/$b" 2>/dev/null) || continue
    if [ "${last[$b]:-}" != "$tip" ]; then
      [ -n "${last[$b]:-}" ] && git -C "$here" log --reverse --format="$(date +%H:%M:%S) $b %h %ci %s" "${last[$b]}..origin/pt/$b" | cut -c1-200
      last[$b]=$tip
    fi
  done
  if [ -f "$orch" ]; then s=$(md5sum "$orch" | cut -c1-8); [ "$s" != "$osum" ] && echo "$(date +%H:%M:%S) ORCHESTRATOR.md changed ($s)"; osum=$s; fi
  sleep "$period"
done
