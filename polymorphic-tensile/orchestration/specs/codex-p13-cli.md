# @NAME@: phase-13 Track C, the hipBLASLt verifier, delivery overlay and unified CLI

## Phase 13: product build (owner launch 2026-12-18 10:47 PST, end-of-day target)

**Branch.** Your branch is `pt/p13-cli`. It is cut from the integration branch `pt/phase13-product`.
- Wherever the common rules above say `pt/@NAME@`, read `pt/p13-cli`: `git pull --rebase origin pt/p13-cli` before `git push -u origin pt/p13-cli`.
- Push only `pt/p13-cli`. Never push `pt/phase13-product`, develop, upstream or another session's branch.
- No force-push, no PRs.

**Read first.**
- `polymorphic-tensile/phase13/CONTRACT.md` on your branch. It defines the architecture, the path ownership, the JSON contracts, the ranking policy, the quality bar and the milestones.
- The component guidance for your paths (`AGENTS.md` and `TESTING.md`).

**Library changes are explicitly assigned.** This overrides the common rule that you commit only under `polymorphic-tensile/`.
- You may change exactly the paths that CONTRACT.md gives to your track, plus your own session files and notes under `polymorphic-tensile/`.
- Keep every library change minimal, documented and default-off.
- Run `pre-commit run --files <changed files>` where the hooks exist.

**No GPU work today.** All tests are CPU tests, deterministic and runnable without a GPU (HIP-linked code runs masked, as in `/verify`).
- The real bench path is validated by phase 12's E1b on the pool. Steering relays its result.
- Any GPU run needs a written steering assignment in your ORCHESTRATOR.md.

**Disk.** Each worktree is about 6.5 GB. Check `df -BG ~` before any build. Keep build trees under `~/pt-data/@NAME@/` and at least 50 GB free; delete your own build trees when done.

**Integration.**
- Steering (claude-steer-12) merges track work into `pt/phase13-product` after codex-review-13 checks it.
- Put each merge candidate (commit SHA plus a one-line summary) in STATUS Next.
- When steering announces an integration merge, merge `origin/pt/phase13-product` into your branch. The other tracks' paths are disjoint from yours.
- Develop against the CONTRACT.md JSON fixtures, so you never wait on another track.

**Milestones (PST).**
- 12:30 M1: interfaces, skeleton and first CPU tests pushed.
- 15:00 M2: feature-complete, CPU tests green.
- 17:30 M3: review fixes; the end-to-end dry run works on the integration branch.
- 18:30: DONE, after finalize-history.

**North Star tie-in.** Every candidate edit is a graph edit (GSU or WGM on an incumbent). Its delta is predicted before measurement, and only verified wins ship. Origami is a scoring backend only, never a selector or substitute.

## Task

1. **Verifier interface** in `projects/hipblaslt/utilities/optgraph/` (Python package and CLI). Three verifiers:
   - **Zero-compile bench verifier.** Builds the E1b argv: `hipblaslt-bench --api_method cpp --algo_method index --solution_index N --splitk G [--wgm W]` with the bare `--use_gpu_timer` switch (it takes no value), fresh processes, S,T alternating five times, median per-call microseconds, ln of the medians, and a noise floor.
     - Take the exact conventions from `origin/pt/codex-sweep12p:polymorphic-tensile/graph/codex-sweep12p/e1b-freeze.json` and `tools/sweep12p/e1_time.py` (read with `git show`), and cite them.
     - It emits `optgraph.verify/1` with provenance: git SHA, SKU, PCI device and revision, power cap, VBIOS and ROCm version. It never records host names.
   - **Deterministic mock verifier.** Fixture-driven; used by CI.
   - **Compile-and-bench hook.** Interface only, for codegen edits.
2. **Delivery overlay** in `TuningCacheStore`.
   - Add optional runtime-edit columns `gsu` and `wgm`, an `overlay_schema` version and provenance fields, in `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/TuningCacheStore.{cpp,hpp}` and the related `UserDrivenTuningParser.*`.
   - Safe by default: with the feature off, behaviour is unchanged. An unknown schema, a `kernel_name` mismatch or missing provenance falls back to the incumbent selection.
   - Document the apply point at heuristic time. Edits map onto `GemmTuning` split-K and WGM, in `hipblaslt-ext.hpp` around lines 303-325. Apply them only when the row is valid and the solution supports user GSU or WGM.
   - C++ CPU tests for parse, round-trip and fallback. Find the lightest way to build and test these units; do not build the whole library if a targeted test target or a standalone test can cover them.
3. **Unified CLI**, `python -m optgraph`, with subcommands `plan` (Track A), `score` (Track B), `rank` (the default policy in CONTRACT.md), `verify`, `emit` and `run`.
   - `run` goes end to end.
   - Flags: `--dry-run`, `--explain`, `--json` (`optgraph.report/1`), deterministic exit codes as in CONTRACT.md.
   - Until Tracks A and B land, run against CONTRACT.md fixtures; then wire their real outputs.
4. **Tests.** pytest on CPU:
   - schema validation;
   - ranking (additions dropped by default; structural-queue order);
   - mock-verifier decisions;
   - only wins are emitted;
   - byte-identical reports on repeated runs;
   - exit codes;
   - an end-to-end dry run with the mock over one real gfx942 logic file once A and B are integrated.

**Done.** Milestones met, tests green, finalize-history output in STATUS, `Phase: DONE`.
