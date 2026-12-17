# Spec: phase 8 - library-scale MI300X sample on the 8-GPU pool (2026-12-17)

## Compute
- Primary MI300X measurement machine: the 8x MI300X machine named in untracked ~/pt-local/compute.md. The user authorized
  exclusive use of all 8 GPUs (09:13 PST). Power cap is 750 W (standard MI300X spec). Record power cap, clocks and SKU in
  each run's metadata. Timings from this machine need not match a standard MI300X exactly: every comparison stays WITHIN
  this one machine.
- Use orchestration/ptpool.sh (per-GPU flock, HIP_VISIBLE_DEVICES, detached workers). Send MI300X timing and counter work
  there instead of waiting on Slurm queues. The retired cluster stays banned. Counters never on the local machine.
- gfx1201 replication runs on the local GPU in parallel under orchestration/gpu-lock.sh.

## Item: stratified library-wide MI300X sample
- Stratify incumbent kernels by dtype, layout, macro tile and problem-size class; aim for thousands of incumbent kernels
  (first wave: several hundred to 1000+). Incumbent = the solution the library selects for the Logic ExactLogic problem.
- Freeze the graph's determinism-axis predictions (which axis stays bitwise-equivalent) and the USO1 row/column bitwise
  predictions BEFORE the run; commit the freeze record with sample and worker hashes.
- Gate every launch with bitwise checks. Untimed bitwise checks run without waiting for per-panel steering approval;
  timed panels keep freeze-before-measure.
- Secondary, if time allows: frozen split-K sign predictions with A/B timing on a kernel-disjoint panel, same machine, 750 W.
- Ledger results as they arrive: kernels covered, per-stratum pass rates, failures, kernels/hour, GPU idle fraction.
- Rules: incumbent kernels only, no retuning or substitution, Origami never for selection.
