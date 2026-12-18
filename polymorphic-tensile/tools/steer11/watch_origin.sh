#!/usr/bin/env bash
# Usage: tools/steer11/watch_origin.sh END_EPOCH [PERIOD_S] [BRANCH...]
# Read-only watcher for steering: fetches the given pt/* branches from origin every PERIOD_S seconds and prints one line
# per new tip (workstation time, branch, short hash, committer time, subject; commits already on origin/polymorphic-tensile
# are omitted), plus a line when this session's
# untracked ORCHESTRATOR.md changes. Writes nothing to git. With PT_OBSERVED=FILE, also appends
# local_epoch<TAB>branch<TAB>tip for every observed tip (input for tools/steer10/freeze_check.py --observed).
# With PT_HEARTBEAT_S=N, prints a heartbeat line every N seconds.
set -uo pipefail
end=$1; period=${2:-60}; shift 2 || true
branches=("$@"); [ ${#branches[@]} -gt 0 ] || branches=(codex-cover11 codex-add11 codex-eval11 codex-cpu11 codex-review-12 codex-xcov11 codex-attr11 codex-burst11 codex-tcov11 codex-review-11b codex-gfx950-11 codex-sk11)
here=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
orch="$here/polymorphic-tensile/sessions/claude-steer-11/ORCHESTRATOR.md"
declare -A last
osum=""
hb=${PT_HEARTBEAT_S:-0}; nexthb=$(( $(date +%s) + hb ))
if [ -n "${PT_OBSERVED:-}" ] && [ -f "$PT_OBSERVED" ]; then
  # Resume from the last tips seen by a previous run, so re-arming does not drop commits.
  while IFS=$'\t' read -r _ b t; do last[$b]=$t; done < "$PT_OBSERVED"
  # The ORCHESTRATOR.md checksum seen by the previous run, so a restart does not re-announce an unchanged file.
  [ -f "$PT_OBSERVED.orch" ] && osum=$(cat "$PT_OBSERVED.orch")
fi
while (( $(date +%s) < end )); do
  # Commits that reach a session branch only by merging the shared base are not news; hide them.
  git -C "$here" fetch -q --no-write-fetch-head origin polymorphic-tensile 2>/dev/null
  for b in "${branches[@]}"; do
    git -C "$here" fetch -q --no-write-fetch-head origin "pt/$b" 2>/dev/null || continue
    tip=$(git -C "$here" rev-parse --short=11 "origin/pt/$b" 2>/dev/null) || continue
    if [ "${last[$b]:-}" != "$tip" ]; then
      if [ -n "${last[$b]:-}" ]; then
        git -C "$here" log --reverse --format="$(date +%H:%M:%S) $b %h %ci %s" "${last[$b]}..origin/pt/$b" --not origin/polymorphic-tensile | cut -c1-200
      else  # first tip of a branch never seen before (a newly launched session): announce it once
        git -C "$here" log -1 --format="$(date +%H:%M:%S) $b first tip %h %ci %s" "origin/pt/$b" | cut -c1-200
      fi
      [ -n "${PT_OBSERVED:-}" ] && printf '%s\t%s\t%s\n' "$(date +%s)" "$b" "$tip" >> "$PT_OBSERVED"
      last[$b]=$tip
    fi
  done
  if [ -f "$orch" ]; then s=$(md5sum "$orch" | cut -c1-8); [ "$s" != "$osum" ] && echo "$(date +%H:%M:%S) ORCHESTRATOR.md changed ($s)"; osum=$s; [ -n "${PT_OBSERVED:-}" ] && echo "$s" > "$PT_OBSERVED.orch"; fi
  if (( hb > 0 && $(date +%s) >= nexthb )); then
    echo "$(date +%H:%M:%S) heartbeat"; nexthb=$(( $(date +%s) + hb ))
  fi
  sleep "$period"
done
