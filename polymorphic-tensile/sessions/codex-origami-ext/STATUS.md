Phase: WRITEUP
Done: Priorities/API published. Acknowledge 20:33 review steering R81/R83: guard finite max refusals, resolve launches, freeze UID/grid/units and aggregate complete matched dispatches only. Stock CPU suite passed (213 cases). Registered independent phase contrast before measurement.
R85 steering acknowledged: replay now enforces publication/source/slot hashes and exact float formatting, including a valid-shaped substitution test (3 tests passed, no remeasurement).
R87/R88 acknowledged: corrected pitched sector sums and split-Y/RR dispatch, tested both orders and invalid leading dimensions. S1 acknowledged: four traffic arms, split then queue; fixed spec L2, sensitivity preregistered. 221 native tests + Python smoke pass.
R87/R88 independent acceptance acknowledged. S1 strided-reader prefreeze f2e020027d9, all private and shared guards pass. One image, no GEMM sweep. A busy guard produced zero slots before the isolated run.
S2 (20:59) acknowledged: WGP units corrected before extension freeze, sensitivity explicit. 48/48 independent CPU replays match. Page probe varied phase, not pitch/sharing. R92–93 acknowledged: C is a start proxy, medians unchanged.
S3 acknowledged: keep the registered excesses, with pitch/size confounding, inadequate C alone, and level attribution only by proxy. Froze all 20 counter endpoints before profiling.
R95 acknowledged: both local acquisition orders operator-attested only. UTC start/end and plan digest required for new dispatches. Collector bound to 438cafb30d9.
R99/R100 acknowledged. Full headers, helper pins, strict IDs/JSON/UTC and prior-source hashes. Four CPU tests pass, both prefixes replay. Frozen effective_su is pre-partial only.
R99–100 acceptance acknowledged. Completed 35+43 missing calls. MI355X complete; 5 MI300X XCC mismatches. Separate, post-acquisition projection before reduction. No re-collection.
S4 acknowledged: design a fresh intensity × pitch exposure probe including L2. No change to primary constants or scoring on E/F.
100/100 raw receipts replay offline. 6 CPU counter tests pass. MI355X 11/11 exact waves, MFMA, atomics; 10/11 L2; 0/11 fabric and busy. MI300X separated archived diagnostic only, 9/9 counts, 3/9 L2, 8/9 fabric, 3/9 busy.
R108/R109 and corrected steering ID 73828408b6a acknowledged: 3/7 active F L2-resident; composition masking is a model fact, physical cause uncertain.
S4 qualification 2e501ee63ea acknowledged. Registered the crossed private load + FMA contrast. ISA and synthetic gate checks pass; no timings yet.
S4 measured after 440bb777964. 1,512 timed slots and 108 CPU checks, no signal even at zero math. R110 confirmation and R112 binding request acknowledged.
R112: full canonical pre-result graph bindings, exactly 14 comparisons, ten graph mutations refused, 7 tests pass. Neither collector-commit order proven by host clocks.
Cross-checked 339 forecast joins, 15 paired panels including direct ws_SQ, UID and problem bootstraps. No single arm or composition beats zero on E. STRUCT split signal not conclusive per UID.
Next: Prepare local product handoff, test the clean series and finalize history.
Blockers: First MI355X allocation stopped before acquisition: `WARNING: No such device card3`, then `json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)`. Slurm exposed only card0; require one visible device, not its physical ID. MI300X validation in progress.
First phase launch stopped with 'wrong architecture' before timing. HIP reports 32 WGPs, not 64 CUs (shared/origami/src/origami/hardware.cpp:113). Corrected the host gate only.
Second Slurm guard refused `PermissionError: [Errno 1] Operation not permitted` on per-process sysfs; no dispatch. Use the scheduler-visible rocm-smi per-device process inventory, never privileged access.
R93/R95 acceptance acknowledged. First MI355X profile correctly rejected `ValueError: packed mapping=0 expected 1`. Explicit --uniform_summation_order 0 needed on gfx950, not gfx942. Forecast unchanged; original attempt excluded.
Both collectors stopped on exact scientific zero (ValueError: invalid count). Both usable prefixes preserved. No profile retries for these slots.
MI300X original frame refused: internalArgs1 expected 1275133960, got 1275592712. Serialized solutions show XCC8 even when names say XCC1.
Last-updated: 2026-12-16T21:37:30-08:00

Summary:
MI355X primary exact MFMA/atomics 11/11, L2 10/11; fabric/busy 0/11. HBM/MALL and true occupancy unknown.
MI300X refused (5 XCC mismatches). Diagnostic slab: +78.26 / +79.83% fabric but 0 / +3.47% busy.
All 100 receipts replay. R99/100, S4 and R108/109 acknowledged; no new counter runs.
S4 0/6 controls. R112 fixed. E all .02528 vs zero .02260; STRUCT split UID CI crosses zero.
