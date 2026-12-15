#!/usr/bin/env bash
# Usage: launch.sh NAME SPEC.md [MODEL] [MAX_ROUNDS]
set -euo pipefail
NAME="$1"; SPEC="$(readlink -f "$2")"; MODEL="${3:-claude-sonnet-5[1m]}"; MAX_ROUNDS="${4:-12}"
REPO="$HOME/polymorphic-tensile"; WT="$HOME/pt-worktrees/$NAME"; LOGS="$HOME/pt-logs"; BR="pt/$NAME"
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HOME/pt-worktrees" "$LOGS" "$HOME/pt-locks"
[ -f "$SPEC" ] || { echo "spec not found: $SPEC"; exit 1; }
if tmux has-session -t "pt-$NAME" 2>/dev/null; then echo "pt-$NAME already running"; exit 1; fi
if [ ! -d "$WT" ]; then
  git -C "$REPO" fetch -q origin polymorphic-tensile
  if git -C "$REPO" show-ref -q --verify "refs/heads/$BR"; then
    git -C "$REPO" worktree add --no-checkout "$WT" "$BR"
  else
    git -C "$REPO" worktree add --no-checkout -b "$BR" "$WT" origin/polymorphic-tensile
  fi
  mapfile -t DIRS < <(git -C "$REPO" sparse-checkout list)
  git -C "$WT" sparse-checkout set --cone "${DIRS[@]}"
  git -C "$WT" checkout -q "$BR"
fi
mkdir -p "$WT/polymorphic-tensile/sessions/$NAME"
PROMPT_FILE="$WT/polymorphic-tensile/sessions/$NAME/PROMPT.md"
{ cat "$HERE/specs/_common.md"; echo; echo "---"; echo; sed "s/@NAME@/$NAME/g" "$SPEC"; } | sed "s/@NAME@/$NAME/g" > "$PROMPT_FILE"
rm -f "$WT/polymorphic-tensile/sessions/$NAME/STOP"
cat > "$LOGS/$NAME.run.sh" <<EOF
#!/usr/bin/env bash
cd "$WT"
[ -r "\$HOME/.config/llm-gateway/env.sh" ] && . "\$HOME/.config/llm-gateway/env.sh"
export PT_SESSION="$NAME"
SD="$WT/polymorphic-tensile/sessions/$NAME"
CLAUDE="\$HOME/.local/bin/claude"
round=1
echo "[\$(date -Is)] round \$round start model=$MODEL" >> "$LOGS/$NAME.runner.log"
"\$CLAUDE" -p --model '$MODEL' --dangerously-skip-permissions --output-format stream-json --verbose < "$PROMPT_FILE" >> "$LOGS/$NAME.jsonl" 2>> "$LOGS/$NAME.runner.log"
echo "[\$(date -Is)] round \$round exit \$?" >> "$LOGS/$NAME.runner.log"
while [ \$round -lt $MAX_ROUNDS ]; do
  [ -f "\$SD/STOP" ] && { echo "[\$(date -Is)] STOP sentinel" >> "$LOGS/$NAME.runner.log"; break; }
  if grep -Eiq '^\**\s*phase\**\s*:\s*\**\s*(DONE|BLOCKED)' "\$SD/STATUS.md" 2>/dev/null; then echo "[\$(date -Is)] phase DONE/BLOCKED" >> "$LOGS/$NAME.runner.log"; break; fi
  round=\$((round+1)); sleep 20
  echo "[\$(date -Is)] round \$round (continue) start" >> "$LOGS/$NAME.runner.log"
  "\$CLAUDE" -p --continue --model '$MODEL' --dangerously-skip-permissions --output-format stream-json --verbose \
    "Continue the task from your spec (polymorphic-tensile/sessions/$NAME/PROMPT.md). Re-read STATUS.md and sessions/$NAME/ORCHESTRATOR.md if present, do the next steps, keep STATUS.md current, commit and push. If all deliverables meet the done criteria set Phase: DONE; if truly blocked set Phase: BLOCKED with the reason." \
    >> "$LOGS/$NAME.jsonl" 2>> "$LOGS/$NAME.runner.log"
  echo "[\$(date -Is)] round \$round exit \$?" >> "$LOGS/$NAME.runner.log"
done
echo "[\$(date -Is)] runner finished" >> "$LOGS/$NAME.runner.log"
EOF
chmod +x "$LOGS/$NAME.run.sh"
tmux new-session -d -s "pt-$NAME" -c "$WT" "bash '$LOGS/$NAME.run.sh'; echo runner-exited; sleep 86400"
echo "launched pt-$NAME  worktree=$WT  branch=$BR  model=$MODEL  log=$LOGS/$NAME.jsonl"
