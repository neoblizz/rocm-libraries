# Spec: @NAME@ (Codex, high): phase-13 gfx1201 held-out WGM sweep on the alternate cluster's idle gfx1201 nodes

## Read first

- notes/codex-burst12.md:
  - C0-C10, the gfx1201 setup and counters;
  - C28-C30 and C33-C34, the W and V tests;
  - C54, the Slurm accounting;
  - C55, the product implication.
- orchestration/specs/codex-burst12.md, orchestration/specs/practices.md and orchestration/bin/ptslurm.
- ~/pt-local/compute.md. It is untracked; never copy host names, aliases or cluster names into tracked files.

Peer notes live on their session branches. Run `git fetch origin`, then `git show origin/pt/<session>:polymorphic-tensile/<path>`. Merge origin/pt/codex-burst12 (and codex-eval12 if its tools need it) into your branch to reuse burst12's tools and frozen price code. Never push to them.

Steering messages arrive in your untracked sessions/@NAME@/ORCHESTRATOR.md. Before the first timed batch, agree a claim-and-command contract with claude-steer-12 in your notes. After that, keep going without waiting.

## Why

Orchestrator, 15:53 PST, 2026-12-18: the alternate cluster's gfx1201 nodes are idle.

burst12 showed that the frozen setup-aware price for a WGM change to 1 on the same incumbent beats both zero and issue-only error on gfx1201:
- 8 -> 1 on 96 original kernels, on a second node (C30);
- 2 -> 1 and 4 -> 1 on 48 fresh kernels (C34).

The next real step on the gfx12 path (the end goal is gfx1260) is a larger held-out test on fresh gfx1201 incumbents, from logic files that no gfx1201 panel has used, with that price frozen exactly as it is.

## Tasks

1. **Supply.**
   - Rows: fresh gfx1201 single-start incumbents whose native WGM is 2, 4 or 8 (C55's scope), from logic files that no burst12 panel used.
   - Exclude every prior burst12 row by UID, main symbol, padded and unpadded body, and problem.
   - Stratify by file and native WGM, with a per-file cap.
   - Register and publish before any forecast.
2. **Forecast.** Only by running burst12's frozen V/W price code unchanged (`graph/edits/codex-burst12-v.json:predicted_delta`, with the setup term from static decode).
   - Freeze with `ptq freeze`, commit and push.
   - Start timing at least 60 s after the push.
3. **Primary per batch, frozen at registration.**
   - Statistic: the setup-aware price minus zero on the median |ln(T/S) predicted - observed| over first passes.
   - Interval: 10,000 paired body draws in plan order, seed 13100 + batch index.
   - Pass iff the upper 97.5th percentile < 0.
   - Report issue-only alongside, and sign hits descriptively.
   - Take repeats as in C30/C34.
4. **Identity and correctness.**
   - Identity comes from the serialized launch, never from kernel names.
   - Check bitwise output where burst12 did.

## Machines

- The alternate cluster's idle gfx1201 nodes, through Slurm.
  - Use pt-g13-* job names, and sbatch or srun only.
  - Never compute on a login node, and never touch other projects' jobs.
- One node per batch.
  - Take the PCI witness at admission and inside every job.
  - Record ROCm, clocks and the power cap.
  - Never mix timings across nodes.
- If no allocation starts within 30 minutes of submission, say so in your notes.
- Workstation: CPU only. Stop builds below 40 GB free disk.

## Rules

- All rules in _common.md and practices.md apply:
  - incumbents only; no retuning, brute force or substitution;
  - Origami only as a delta backend;
  - freeze before timing;
  - held-out rows kernel-disjoint;
  - the retired cluster is banned;
  - no host names in tracked files; never print secrets;
  - never touch develop or upstream; push only pt/@NAME@, fast-forward only.
- Never write, change or tune a price, constant or forecaster. Never select rows by predicted or observed outcome.
- This sweep has no MI300X role and never touches the primary pool.

## Deliverables and deadlines

- Deliverables:
  - notes/@NAME@.md, with inventory, jobs, commands, receipts, scores, and kernels and files covered on gfx1201;
  - graph/@NAME@/ and graph/edits/@NAME@-*.json.
- First job submitted by 16:50 PST. The last timed batch ends by 18:00.
- Reconcile every job ID. Steering replays each batch's primary.
- Run orchestration/finalize-history.sh @NAME@ and reach DONE by 18:20 PST.
