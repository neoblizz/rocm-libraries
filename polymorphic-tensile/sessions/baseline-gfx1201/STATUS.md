# STATUS: baseline-gfx1201

## Phase
**Phase:** DONE

## Done
- Read all required agent guidance (repo AGENTS.md, polymorphic-tensile docs, hipBLASLt/TensileLite
  AGENTS.md + harness docs) before building/benchmarking.
- Built hipBLASLt + clients from source for gfx1201 only, Release, into `~/pt-build/gfx1201`
  (out-of-tree, incremental, reusable), `--logic-filter gfx1201/*/*` to scope TensileLite's kernel
  generation to gfx1201. `hipblaslt-bench` builds and is CPU-reference-verified correct
  (`-v`, norm_error ~2.3e-7).
- Found and fixed three real, narrow environment/build bugs along the way, each with root cause and
  fix documented in `notes/baseline-gfx1201.md`:
  1. `--logic-filter` needs the category directory level (`gfx1201/*/*`, not `gfx1201/*`) — the
     one-level form would have silently built a near-empty device library (caught only by the
     `--check-all` validator since `--clients` was on).
  2. WSL's inherited `PATH` has Windows-interop entries with unescaped parens
     (`/mnt/c/Program Files (x86)/...`) that CMake bakes into generated Makefile recipes, which then
     fail to parse under `/bin/sh` (`dash`). Fixed by stripping `/mnt/c/*` from `PATH` before the
     first configure (a later PATH change forces a full, ~11-minute kernel-regen redo, also noted).
  3. No `-dev` package for BLAS/LAPACK and no sudo to install one; worked around with explicit
     `-DBLAS_LIBRARIES=`/`-DLAPACK_LIBRARIES=` pointing at the runtime `.so.3` files directly.
  Also: `invoke` wasn't installed (`pip3 install --user invoke`, no sudo); `invoke build -i` hangs
  on a sudo password prompt unattended, so the configure step was run as raw `cmake` instead.
- Wrote and committed `polymorphic-tensile/bench/gfx1201/{shapes.sh,run_baseline.sh,determinism.sh,
  determinism_harness.cpp,gpu_busy_check.sh}`. Derived (not assumed) and documented the TN-layout
  <-> PyTorch `nn.Linear` mapping from hipBLASLt's column-major semantics. Since `rocm-smi
  --showuse` doesn't work under WSL, both scripts precheck GPU use via `fuser /dev/dxg` filtered to
  known bench/test process names instead. Found and fixed a `set -e`/`pipefail` footgun (a failed
  `grep -m1` inside `$(...)` kills the whole script, verified empirically) in both scripts.
- Ran `run_baseline.sh` once through `gpu-lock.sh`: 504 cases (14 shapes x 6 M x 2 dtypes x TN
  layout x 3 repeats), ~10 min. Committed trimmed result CSVs
  (`baseline_results_gfx1201.csv`, `solution_summary_gfx1201.csv`); full data in
  `~/pt-data/baseline-gfx1201/`. Found: every selected kernel at M>=16 across all 14 shapes/both
  dtypes uses `StaggerU=32`; every M=1 case instead uses a separate `wvSplitK` skinny-GEMM kernel
  family with no StaggerU concept at all.
- Ran `determinism.sh` once through `gpu-lock.sh` for the K=N=4096 reference shape, 6 M values,
  3 repeats: same-GEMM-repeat is bit-identical at every M (PASS); batch-invariance (row 0 across M)
  fails at every M != 1, and the failure tracks kernel/tile-selection differences across M rather
  than being cleanly isolated to StaggerU itself (every kernel in this sweep uses StaggerU=32) — a
  concrete next experiment (pin one solution index across M, then compare StaggerU on/off for that
  fixed solution) is written up in the note for whoever picks up case study 1 next.
- All results, derivations, and caveats are written up in `polymorphic-tensile/notes/baseline-gfx1201.md`
  (build recipe + timings, hipblaslt-bench smoke test, layout-mapping derivation, run_baseline.sh
  results + StaggerU finding, determinism.sh results + batch-invariance finding, environment
  caveats, a top-of-note summary).
- Followed `ORCHESTRATOR.md` steering (appeared mid-session): one-time history rewrite of the
  shared base branch to scrub confidential host names. Committed pending work, `git rebase --onto`
  the scrubbed copy exactly as instructed, verified `git merge-base --is-ancestor` and a 0-count
  confidential-name grep, then the one explicitly-sanctioned
  `git push --force-with-lease=refs/heads/pt/baseline-gfx1201:origin/pt/baseline-gfx1201`. Done and
  verified.

## Next
Not for this session (spec's done criteria are met), but worth flagging for whoever picks up case
study 1 (StaggerU removal) or extends this baseline:
- Run the "pin one solution index across M" experiment the determinism note recommends, to isolate
  kernel-selection-driven batch-variance from StaggerU's own contribution.
- Extend `determinism_harness.cpp` to bf16 (needs manual `hip_bfloat16` conversion, not a plain
  cast) and to more shapes.
- If this baseline is reused as the "before" side of a real StaggerU-removal A/B, re-measure both
  sides in the same time window per `PROFILING.md` rather than diffing against this run's numbers
  (noise was up to ~40% on some (shape, M) cells here, since clocks can't be pinned under WSL).
- Patch `run_baseline.sh` to capture `--print_kernel_info`'s solution-name/kernel-name lines inline
  into the CSV (currently requires a separate raw-log parse step, done once by hand this session).

## Finalization check (new convention, added upstream after this session's history rewrite)
`polymorphic-tensile/orchestration/finalize-history.sh` landed on `origin/polymorphic-tensile`
(commit `bd40d205993`, not yet in this branch's history since it's a sibling-branch addition) with
a new `specs/_common.md` rule: run it and record the result before Phase: DONE. Not present yet in
this worktree, so ran it via `git show origin/polymorphic-tensile:.../finalize-history.sh | bash -s
baseline-gfx1201` instead of merging it in. Output:
```
pt/baseline-gfx1201 tip=fc11023f5af contains_old_base=no host_hits_in_history=0
```
Confirms the history-rewrite rebase from the earlier checkpoint is complete and clean: no
pre-rewrite base commit remains reachable, and no host-name hits anywhere in this branch's history.

## Blockers
None. All done criteria met.

## Re-verification checkpoint (continuation prompt)
Re-read this STATUS.md and `ORCHESTRATOR.md`; the orchestrator file present is the same
history-rewrite steering already acted on last checkpoint (identical commit hashes). Re-verified
rather than re-applied: `git fetch origin` shows local HEAD == `origin/pt/baseline-gfx1201`
(`dc659a1427c7`), `git merge-base --is-ancestor e29dc900d2...` still succeeds, and the confidential
-name grep over `origin/polymorphic-tensile..HEAD` is still 0. No `notes/staggeru.md` has appeared
(the spec's "implement experiment requests if present" condition). No other pending work found.
Nothing to commit.

## Runner-detection bug found and fixed (this checkpoint)
Noticed this session kept getting resumed by the orchestration runner every round despite
`Phase: DONE` having been set several checkpoints ago. Root cause: `launch.sh`'s completion check
is `grep -Eiq '^\**\s*phase\**\s*:\s*\**\s*(DONE|BLOCKED)' STATUS.md` — it requires "Phase" and
"DONE"/"BLOCKED" on the *same line* separated by a colon. My STATUS.md (and, checked read-only for
comparison, the sibling `pt-staggeru` and `pt-param-graph` sessions' STATUS.md files too) used a
two-line markdown-heading style instead (`## Phase` then `DONE` on the next line), which this regex
never matches — a markdown header starting with `#` doesn't match the regex's `^\**` (literal
asterisks only), so the heading line is invisible to it, and a bare `DONE` line has no "Phase:"
prefix to match either. Net effect: the runner has apparently never detected completion for any of
these three sessions via this mechanism, regardless of what Phase field they wrote. **Fixed in my
own STATUS.md** by adding a same-line `**Phase:** DONE` under the `## Phase` heading (verified:
`grep -Eiq ... STATUS.md` now matches). This is a convention bug in `specs/_common.md`'s STATUS.md
guidance (which only says "with exactly these headings: Phase, Done, ...", ambiguous about
same-line vs. next-line), not something introduced this session, but worth the orchestrator fixing
upstream (`_common.md` and the two sibling sessions' STATUS.md files) so this doesn't quietly waste
rounds/compute on every polymorphic-tensile session going forward. Not fixing those other sessions'
files myself (out of scope: "do not touch other... worktrees").

## Last-updated
2026-12-15T14:05:00-00:00

Summary: Built hipBLASLt from source for gfx1201 (fixing 3 real environment/build bugs along the
way, all documented); hipblaslt-bench runs and is verified correct. Ran a 504-case baseline sweep
and a determinism/batch-invariance check, both through gpu-lock.sh, both committed with results
summarized in notes/baseline-gfx1201.md, batch-invariance fails at every M!=1 tracking kernel
selection (StaggerU=32 uniformly in this sweep). Found and fixed a STATUS.md format bug that was
silently preventing the orchestration runner from ever detecting Phase: DONE on this (and
apparently sibling) sessions -- same-line "**Phase:** DONE" now present and regex-verified.
All deliverables committed and pushed; Phase: DONE.
