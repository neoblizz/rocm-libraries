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
R112 clearance and R113/R116 independent replays acknowledged: 88 profiled dispatches and all 14 contrasts matched. Both full private captures and every CPU replay pass here too.
S6 acknowledged: no-math null does not identify exposure. Recorded allowed-pool provenance privately. API docs and formatting ready; no algorithm or freeze change.
Local handoff preview 9c3a479c0f0: four patches replay to the same tree. Clean default OLC build passed 248 native cases (818952 assertions), Python binding smoke passed.
R117/R118 and both S6 addenda acknowledged. No D3 rank validation. Chose one exploratory private check, not coefficient replication: 6 geometries × 2 pads × 3 intensities; 3 CPU gate tests passed.
R119 verification and R120 (including packed-word clarification) acknowledged. Will reject contradictory parallel regions on the product API only; no forecast change.
Single S6 check at 9a39eb47abd: 108 validations, 1512 slots, 6/6 qualitative private controls; exposure null both sizes. No more GPU work. R120 counterexample reproduced on the CPU.
R120 guard and API clarification landed. Eight CPU assertions pass; 223 OLC-off cases. Graph validation edit only; invalid parallel regions are unpriced.
Next: Rebuild the final product-only patch series, publish handoff note and history check. No rescore or refit.
Blockers: First MI355X allocation stopped before acquisition: `WARNING: No such device card3`, then `json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)`. Slurm exposed only card0; require one visible device, not its physical ID. MI300X validation in progress.
First phase launch stopped with 'wrong architecture' before timing. HIP reports 32 WGPs, not 64 CUs (shared/origami/src/origami/hardware.cpp:113). Corrected the host gate only.
Second Slurm guard refused `PermissionError: [Errno 1] Operation not permitted` on per-process sysfs; no dispatch. Use the scheduler-visible rocm-smi per-device process inventory, never privileged access.
R93/R95 acceptance acknowledged. First MI355X profile correctly rejected `ValueError: packed mapping=0 expected 1`. Explicit --uniform_summation_order 0 needed on gfx950, not gfx942. Forecast unchanged; original attempt excluded.
Both collectors stopped on exact scientific zero (ValueError: invalid count). Both usable prefixes preserved. No profile retries for these slots.
MI300X original frame refused: internalArgs1 expected 1275133960, got 1275592712. Serialized solutions show XCC8 even when names say XCC1.
Last-updated: 2026-12-16T21:49:30-08:00

Summary:
MI355X primary exact MFMA/atomics 11/11, L2 10/11; fabric/busy 0/11. HBM/MALL and true occupancy unknown.
MI300X refused (5 XCC mismatches). Diagnostic slab: +78.26 / +79.83% fabric but 0 / +3.47% busy.
All 100 receipts replay. R112/113/116 accepted. E all .02528 vs zero .02260; split UID CI crosses zero.
S4 0/6, S6 6/6 qualitative controls. 256 MiB gap grew on 2/3 pitches. No coefficient. R120 tested.
