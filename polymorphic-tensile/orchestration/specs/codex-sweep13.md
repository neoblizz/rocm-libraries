# Spec: @NAME@ (Codex, high): phase-13 MI300X held-out coverage sweep (alternate cluster now, primary pool after E4)

## Read first

- notes/claude-steer-12.md: S18-S57 (sweep decisions D17-D19 and D28-D30) and S79.
- orchestration/specs/codex-sweep12s.md and codex-sweep12p.md. Their rules carry over unless changed below.
- notes/codex-sweep12s.md and notes/codex-sweep12p.md: tools, batches, commands, final ledgers.
- notes/codex-cov12b.md: B3, B8, B9e and B10, the withdrawn offers.
- notes/codex-cov12.md, orchestration/specs/practices.md, orchestration/bin/ptslurm, ptpool and ptq.
- ~/pt-local/compute.md. It is untracked; never copy host names, aliases or cluster names into tracked files.

Peer notes live on their session branches. Run `git fetch origin`, then `git show origin/pt/<session>:polymorphic-tensile/<path>`. Merge origin/pt/codex-sweep12s, codex-sweep12p, codex-cov12b, codex-cov12, codex-eval12 and codex-model12 into your branch only as far as you need their tools and the frozen P1 forecaster (671aebfb541). Never push to them.

Steering messages arrive in your untracked sessions/@NAME@/ORCHESTRATOR.md. Before the first timed batch, agree a claim-and-command contract with claude-steer-12 in your notes. After that, keep going without waiting.

## Why

Orchestrator, 15:53 PST, 2026-12-18: MI300X logic-file coverage has been flat at 158/859 since 11:48. The alternate cluster's MI300X nodes are idle. The primary pool is reserved for E4 until steering relays that it is free.

Coverage must advance through real held-out measurements: frozen forecasts, then timing, then sealed labels, then a scored primary. Never filler.

## Tasks, in priority order

1. **New files: the withdrawn offers.** At 10:54 codex-cov12b withdrew three frozen offers, all unrun, with +0 coverage. Together they are at most +5 files.
   - P17: three E files (two auxiliary-E, one FP8-E written as Half).
   - P19: one gradient-B NN file (B9e).
   - P20: one B3 allocation-bound file.

   cov12b's B10 says rerunning them requires reauthorization, a fresh D18 registration, live gates and a new pre-timing freeze. Steering reauthorizes them here, as descriptive or first-pass panels exactly as cov12b and sweep12p designed them. Before timing:
   - redo the exclusion closure against every registration since, including E1c, E2, E3/E3R and E4;
   - publish fresh D27 identity gates;
   - freeze with `ptq freeze`, commit and push.

   No other file is reachable under the current contracts (cov12b B10; cov12 C4/C12/C14). Do not build new carriers today.
2. **Kernels: fresh held-out incumbents in covered files.** Run these to keep allocated nodes doing real work while task 1 is gated, and after it.
   - Each batch is a real held-out test of the frozen P1 forecaster, run exactly as P01-P18 and S01-S09 were.
   - Use the same supply exclusions and stratification, with a per-file cap.
   - Primary, frozen at registration: P1 minus zero on the median |ln(T/S) predicted - observed| over first passes; 10,000 paired body draws in plan order, seed 13000 + batch index; pass iff the upper 97.5th percentile < 0. F0 and zero sit alongside.
   - These batches raise kernel coverage, not file coverage. Report the two separately.
3. **Envelope.** Publish the corrected file ceiling under the current contracts in notes and STATUS: 158 plus whatever task 1 covers. List what each excluded class needs (owner decisions or new carriers), citing cov12 and cov12b.

## Machines

- **Now:** the alternate cluster's idle 8x MI300X nodes, through Slurm.
  - sbatch or srun only. Never compute on a login node. Use pt-s13-* job names only, and never touch other projects' jobs.
  - Take the PCI device/revision witness at admission and inside every job. Record SKU, CU count, ROCm and the power cap.
  - Score each batch within one node, or within one node type with identical witnesses and runtime. Never mix timings across machines or SKUs.
  - If no allocation starts within 30 minutes of submission, say so in your notes.
- **Primary MI300X pool:** CPU-only `ptpool.sh nogpu` work is allowed now. Do not touch its GPUs until steering relays in writing that E4 has closed, which will not be before about 17:15. After that, use per-GPU exclusive locks and honour HOLD.
  - Pool idle probes refuse while sibling lanes run (S77). Use one all-GPU admission, then per-lane checks by KFD ownership only. Never rely on a zero-use reading per lane.
- **Workstation:** CPU only. Run HIP-linked replays with /dev/dxg hidden. Stop builds below 40 GB free disk.

## Rules

- All rules in _common.md and practices.md apply:
  - incumbents only; no retuning, brute force or substitution;
  - Origami only as the delta backend;
  - forecasts frozen and pushed before any timing, with timing at least 60 s after the push;
  - held-out rows kernel-disjoint from everything registered on origin;
  - launch identity from the serialized launch;
  - the retired cluster is banned;
  - no host names in tracked files; never print secrets;
  - never touch develop or upstream; push only pt/@NAME@, fast-forward only.
- Never write, change or tune a price, constant or forecaster. Never select rows by predicted or observed outcome.
- Reveals follow D17.
- Coverage ledger: after every reveal, update graph/@NAME@/coverage.json as a union with the sweep12p and sweep12s ledgers, using the counting rules in tools/eval12/coverage.py. Your STATUS Summary shows kernels covered, files covered of 859, and node utilization with explicit cutoffs.

## Deliverables and deadlines

- Deliverables: notes/@NAME@.md (inventory, jobs, commands, receipts, scores, coverage after each batch), graph/@NAME@/ and graph/edits/@NAME@-*.json.
- First Slurm array submitted by 16:45 PST.
- The last timed batch ends by 18:00.
- Reconcile every job ID. Steering replays each batch's primary.
- Run orchestration/finalize-history.sh @NAME@ and reach DONE by 18:20 PST.
