#!/usr/bin/env bash
# Per pt- session status. Usage: status.sh [NAME...]
LOGS="$HOME/pt-logs"; WTS="$HOME/pt-worktrees"
names=("$@"); [ ${#names[@]} -eq 0 ] && names=($(ls "$WTS" 2>/dev/null))
now=$(date +%s)
for n in "${names[@]}"; do
  wt="$WTS/$n"; st="$wt/polymorphic-tensile/sessions/$n/STATUS.md"
  if tmux has-session -t "pt-$n" 2>/dev/null; then
    if pgrep -f "pt-logs/$n.run.sh" >/dev/null; then alive="ALIVE"; else alive="tmux-only (runner exited)"; fi
  else alive="DEAD"; fi
  if [ -f "$LOGS/$n.jsonl" ]; then m=$(stat -c %Y "$LOGS/$n.jsonl"); lt="$(date -d @$m '+%F %T') ($(( (now-m)/60 ))m ago, $(du -h "$LOGS/$n.jsonl" | cut -f1))"; else lt="no log"; fi
  echo "=== pt-$n : $alive | last log: $lt"
  echo "  runner: $(tail -1 "$LOGS/$n.runner.log" 2>/dev/null | cut -c1-160)"
  if [ -f "$st" ]; then tail -5 "$st" | cut -c1-200 | sed 's/^/  | /'; else echo "  | (no STATUS.md yet)"; fi
  echo "  commit: $(git -C "$wt" log -1 --format='%h %cr %s' 2>/dev/null | cut -c1-150)"
done
