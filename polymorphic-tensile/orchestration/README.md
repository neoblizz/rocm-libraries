# Orchestration harness

Headless Claude Code sessions run on the workstation (WSL), each in its own tmux session + git worktree, using the AMD LLM
gateway configured in ~/.claude/settings.json. Nothing here contains secrets.

## Layout
- launch.sh NAME SPEC.md [MODEL] [MAX_ROUNDS]  start session pt-NAME
  - worktree ~/pt-worktrees/NAME on branch pt/NAME (off origin/polymorphic-tensile), same sparse checkout
  - log: ~/pt-logs/NAME.jsonl (claude --output-format stream-json), runner log ~/pt-logs/NAME.runner.log
  - prompt = specs/_common.md + SPEC.md
  - unattended: claude -p --dangerously-skip-permissions; when a round ends and STATUS.md phase is not DONE/BLOCKED,
    the runner resumes the same conversation (--continue) up to MAX_ROUNDS (default 12).
- status.sh            per pt- session: alive?, last log time, STATUS.md tail, last commit
- stop.sh NAME         touch STOP sentinel (runner exits after current round) and optionally kill tmux (stop.sh NAME --kill)
- gpu-lock.sh CMD...   run CMD under an exclusive flock on the workstation's GPU (~/pt-locks/gpu-local.lock). All benchmarks on the workstation MUST use it.
- specs/               task specs (one per session) + _common.md conventions

## Conventions (enforced by specs/_common.md)
- Each session keeps polymorphic-tensile/sessions/NAME/STATUS.md (Phase, Done, Next, Blockers, Last-updated).
- Durable findings go to polymorphic-tensile/notes/*.md; claims cite file:line.
- Commit + push branch pt/NAME at every checkpoint (at least every ~30 min of work).
- Research sessions do not run benchmarks; build/benchmark sessions own GPU time via gpu-lock.sh.
- The orchestrator merges finished pt/* branches into polymorphic-tensile.

## Agents and models
- `launch.sh NAME SPEC [MODEL] [MAX_ROUNDS]` runs Claude Code; `AGENT=codex launch.sh NAME SPEC [MODEL] [MAX_ROUNDS]` runs the Codex CLI.
- Defaults: Claude `claude-opus-5-5[1m]` with `--effort max`; Codex `gpt-6.3-astra` with `model_reasoning_effort=max`.
- Codex rounds are fresh `codex exec` runs (the gateway rejects resumed Codex sessions); state carries over through STATUS.md, notes and git.
