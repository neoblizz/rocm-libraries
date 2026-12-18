#!/usr/bin/env bash
# Usage: launch.sh NAME SPEC.md [MODEL] [MAX_ROUNDS]
#   AGENT=codex launch.sh ...   run the session with the Codex CLI instead of Claude Code.
#   Defaults: claude -> claude-opus-5-5[1m] --effort max ; codex -> gpt-6.3-astra, model_reasoning_effort=max.
#   PT_BRANCH overrides the branch name (default pt/NAME).
set -euo pipefail
NAME="$1"; SPEC="$(readlink -f "$2")"; AGENT="${AGENT:-claude}"
# Effort (2026-12-17 09:15 PST): PT_EFFORT=high for tooling builders/checkers/reviewers of tooling; default max.
# Tier default by session name when PT_EFFORT is unset: tool builders/checkers/reviewers of tooling -> high;
# design, steering, merge/integration and prediction/modeling -> max.
TIER=max
if [ -z "${PT_EFFORT:-}" ]; then
  case "$NAME" in
    *pool*|*batch*|*tool*|*gate*|*harness*|*review*) TIER=high ;;
  esac
fi
EFFORT="${PT_EFFORT:-$TIER}"
if [ "$AGENT" = codex ]; then MODEL="${3:-gpt-6.3-astra}"; else MODEL="${3:-claude-opus-5-5[1m]}"; fi; MAX_ROUNDS="${4:-12}"
REPO="$HOME/polymorphic-tensile"; WT="$HOME/pt-worktrees/$NAME"; LOGS="$HOME/pt-logs"; BR="${PT_BRANCH:-pt/$NAME}"
HERE="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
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
if [ "$AGENT" != codex ]; then
  python3 -I "$WT/polymorphic-tensile/.claude/hooks/guard.py" check || {
    echo 'Claude launch requires project hooks and owner patterns; see notes/codex-harness12.md' >&2
    exit 1
  }
fi
mkdir -p "$WT/polymorphic-tensile/sessions/$NAME"
PROMPT_FILE="$WT/polymorphic-tensile/sessions/$NAME/PROMPT.md"
{ cat "$HERE/specs/_common.md"; echo; echo "---"; echo; sed "s/@NAME@/$NAME/g" "$SPEC"; } | sed "s/@NAME@/$NAME/g" > "$PROMPT_FILE"
rm -f "$WT/polymorphic-tensile/sessions/$NAME/STOP"
cat > "$LOGS/$NAME.run.sh" <<EOF
#!/usr/bin/env bash
cd "$WT" || exit 1
[ -r "\$HOME/.config/llm-gateway/env.sh" ] && . "\$HOME/.config/llm-gateway/env.sh"
export PT_SESSION="$NAME"
SD="$WT/polymorphic-tensile/sessions/$NAME"
CLAUDE="\$HOME/.local/bin/claude"
CODEX="\$HOME/.local/bin/codex"
AGENT="$AGENT"
if [ "\$AGENT" != codex ]; then cd "$WT/polymorphic-tensile" || exit 1; fi
run_claude_first() { "\$CLAUDE" -p --model '$MODEL' --effort $EFFORT --dangerously-skip-permissions --output-format stream-json --verbose < "$PROMPT_FILE" >> "$LOGS/$NAME.jsonl" 2>> "$LOGS/$NAME.runner.log"; }
run_codex() { # fresh codex exec each round: the gateway rejects resumed sessions (encrypted reasoning content)
  local pf="\$1"
  "\$CODEX" exec --skip-git-repo-check --json -m '$MODEL' -c model_reasoning_effort=$EFFORT --dangerously-bypass-approvals-and-sandbox -C "$WT" - < "\$pf" >> "$LOGS/$NAME.jsonl" 2>> "$LOGS/$NAME.runner.log"; }
round=1
echo "[\$(date -Is)] round \$round start agent=$AGENT model=$MODEL" >> "$LOGS/$NAME.runner.log"
if [ "$AGENT" = codex ]; then run_codex "$PROMPT_FILE"; else run_claude_first; fi
echo "[\$(date -Is)] round \$round exit \$?" >> "$LOGS/$NAME.runner.log"
while [ \$round -lt $MAX_ROUNDS ]; do
  [ -f "\$SD/STOP" ] && { echo "[\$(date -Is)] STOP sentinel" >> "$LOGS/$NAME.runner.log"; break; }
  if python3 "$HERE/phase-done.sh" "\$SD/STATUS.md"; then echo "[\$(date -Is)] phase DONE/BLOCKED" >> "$LOGS/$NAME.runner.log"; break; fi
  round=\$((round+1)); sleep 20
  echo "[\$(date -Is)] round \$round (continue) start" >> "$LOGS/$NAME.runner.log"
  CONT="Continue from \$SD/PROMPT.md. Re-read \$SD/STATUS.md and \$SD/ORCHESTRATOR.md if present, do the next steps, keep status current, commit and push. Mark DONE only after verification and delivery; report a true blocker with its reason."
  if [ "$AGENT" = codex ]; then
    printf '%s\n\n%s\n' "You are continuing an unattended session. Your spec is polymorphic-tensile/sessions/$NAME/PROMPT.md; your durable state is polymorphic-tensile/sessions/$NAME/STATUS.md, notes/ and git history. Do not rely on memory of earlier rounds." "\$CONT" > "$LOGS/$NAME.cont.md"
    run_codex "$LOGS/$NAME.cont.md"
  else
    "\$CLAUDE" -p --continue --model '$MODEL' --effort $EFFORT --dangerously-skip-permissions --output-format stream-json --verbose "\$CONT" \
      >> "$LOGS/$NAME.jsonl" 2>> "$LOGS/$NAME.runner.log"
  fi
  echo "[\$(date -Is)] round \$round exit \$?" >> "$LOGS/$NAME.runner.log"
done
echo "[\$(date -Is)] runner finished" >> "$LOGS/$NAME.runner.log"
EOF
chmod +x "$LOGS/$NAME.run.sh"
tmux new-session -d -s "pt-$NAME" -c "$WT" "bash '$LOGS/$NAME.run.sh'; echo runner-exited; sleep 86400"
echo "launched pt-$NAME  worktree=$WT  branch=$BR  agent=$AGENT model=$MODEL  log=$LOGS/$NAME.jsonl"
