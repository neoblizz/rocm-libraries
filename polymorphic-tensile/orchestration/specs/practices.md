# practices.md - working practices for polymorphic-tensile (2026-12-17)

Adapted from the user's best-practices playbook (09:14 PST). The NORTH STAR in _common.md still governs.

## 1. Fast test tiers, short output
- orchestration/bin/ptgate runs the gate suite in tiers: smoke (< 4 min, sharded across the GPU pool) and full.
- Output is at most ~15 lines: tier, pass/fail counts, first failures, ledger path.

## 2. One consolidated tool
- orchestration/bin/ptq covers compile checks, bitwise equality, A/B timing, ratio to baseline and the scoreboard,
  and appends every result to one ledger (orchestration/ledger/*.jsonl). Agents do not write their own harnesses.
- ptq enforces: predictions frozen (committed) before timing; per-GPU exclusive lock; power cap, clocks and SKU in metadata.

## 3. Small, high-signal context
- CLAUDE.md / AGENTS.md are a table of contents: commands, rules, current state, dead ends.
- Read a span of a kernel, not the whole file. Briefs carry the excerpt itself, not a reading list.

## 4. Parallelism
- GPU pool on the primary MI300X machine (8 GPUs): orchestration/ptpool.sh, exclusive flock per GPU, HIP_VISIBLE_DEVICES pinning,
  detached workers, plus a no-GPU mode for compile-only work. Measure GPU idle fraction before and after.

## 5. Scheduling
- The lead agent schedules. Builders and evaluators are separate. Agree "done" before each experiment as a
  claim-and-command contract. Every brief has a wall-clock deadline. Integrate continuously, not in big bundled phases.
- No round ends just to wait on steering. Untimed checks (e.g. bitwise gates) need no steering approval; timed panels keep
  freeze-before-measure.

## 6. Effort (user, 2026-12-17 09:15 PST)
- Best models everywhere. Tool builders, checkers and reviewers of tooling run at HIGH effort.
- Design, steering, merge/integration and core prediction/modeling work stay at MAX effort.
- launch.sh: PT_EFFORT=high|max (default max). Running sessions keep their setting until a natural restart.

## 7. Re-measure the process after the next wave
- Where time goes, GPU idle percentage, suite time. Report before/after numbers.
