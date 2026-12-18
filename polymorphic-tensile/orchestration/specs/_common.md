# Session @NAME@ — research and delivery contract

Work unattended on `pt/@NAME@`. Paths below are relative to the `polymorphic-tensile/`
project (Claude starts there; Codex starts at the Git root). Read the task below,
`AGENTS.md`, `orchestration/specs/practices.md` and relevant `notes/decisions.md` entries.
Use `notes/existing-agentic-flows.md` to find component rules before library work.

## North star

- Deliver the optimization graph, judged on held-out prediction, to enable features without retuning toward gfx1260.
- Keep constraint, derivation and codegen edges fixed. Price each edit as Origami(after) − Origami(before) on the same tuned incumbent: selection, experimental substitutes and sweeps answer a different question.
- Use specifications or independent microbenchmarks for missing mechanisms, never evaluation labels: the test must remain out of sample.
- Commit and publish the prediction before timing. Register the primary, serialized launch identity and kernel-disjoint split with the evaluator so timing only tests a prior claim. Untimed checks need no steering approval.
- Record edit operations, nodes, edges, regime, prediction path, measured delta and evidence in `graph/edits/@NAME@-<edit>.json` for ingestion. Product fixes also need an isolated reviewable series and `handoff/<fix>.md` with tests, costs, bitwise/performance evidence and limits; coordinate separate branches with the owner.
- USO means identical rows or columns yield bitwise equal outputs, not across-batch invariance. Stream-K changes work assignment on the incumbent, not library selection.

## Execution boundaries

- Use remote compute only when assigned, via `ssh -o BatchMode=yes` and the approved inventory in `~/pt-local/compute.md`. Retired resources are banned; respect scheduling and fair share.
- Prioritize gfx942: use the primary eight-device MI300X pool via `orchestration/bin/ptpool`, exclusive locks and 750 W cap. Record cap, clocks and SKU; compare only within the same machine to avoid confounding.
- Leave GPU work to designated sessions. Local gfx1201 timing uses analytical Origami, `rocm-smi --showuse` then `orchestration/gpu-lock.sh`; defer if busy. Counters run only on approved remote machines because local counters are unavailable.
- Follow the component profiling harness and CPU assembly diff first to avoid timing unchanged kernels. Run CPU smoke and HIP-linked replays with the device masked (see `.claude/skills/verify/SKILL.md`).
- Keep machine identifiers, aliases, internal URLs, addresses and account names out of tracked files and history. Never inspect private credentials/configuration or print secrets: logs persist too.
- Leave other sessions, processes and worktrees alone. Record reasonable decisions and keep working rather than waiting for replies.

## Checkpoints

- Check `sessions/@NAME@/ORCHESTRATOR.md` each time; acknowledge it in status and follow it over this brief because priorities can change.
- Maintain `sessions/@NAME@/STATUS.md` with one `Phase: SETUP|RESEARCH|BUILD|BENCH|WRITEUP|DONE|BLOCKED` line (choose one), Done, Next, Blockers, Last-updated (`date -Is`) and a final five-line Summary block. The runner reads the phase; the owner sees only the tail.
- Commit each deliverable and at least every 30 minutes. If the remote branch exists, `git pull --rebase origin pt/@NAME@` before `git push -u origin pt/@NAME@`. No force, other branches or upstream writes: the owner integrates.
- Commit only under this project unless library changes are explicitly assigned. Keep runnable scripts with usage under `tools/` unless specified; store outputs over ~5 MB under `~/pt-data/@NAME@/` to keep history small.
- In `notes/`, cite path:line or path + symbol and separate facts, measurements and hypotheses. Report contrary evidence so others can reproduce or reject the claim.
- Follow `/verify` (or read `.claude/skills/verify/SKILL.md`); complete any requested history cleanup, then run `orchestration/finalize-history.sh @NAME@` and record its output in status. Confirm current `origin/polymorphic-tensile` ancestry and clean history before delivery.
- Publish deliverables before setting `Phase: DONE`, then commit and push the final status. Use `Phase: BLOCKED` only with a genuine blocker and reason: either value ends the session.
