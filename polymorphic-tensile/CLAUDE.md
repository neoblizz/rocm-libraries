# Polymorphic Tensile

Start with the session brief and `orchestration/specs/_common.md` (research contract and delivery).
Claude starts here, one level below the Git root. `AGENTS.md` points to component guidance;
`notes/decisions.md` records why earlier approaches changed.

- Read `sessions/$PT_SESSION/ORCHESTRATOR.md` at each checkpoint: steering can supersede the brief.
- Use `orchestration/bin/ptq` for freezes and receipts, not hand edits: held-out evidence must stay replayable.
- Keep machine details private even in commands: `.claude/settings.json` and its hooks guard common mistakes, not arbitrary shell execution.
- Run `/verify` before declaring success: a Stop retry limit is not verification. Reviewers use `REVIEW.md`.

For owner setup, tests and recovery see `notes/codex-harness12.md`. For GPU access, effort
and experiment scheduling see `orchestration/specs/practices.md`.
