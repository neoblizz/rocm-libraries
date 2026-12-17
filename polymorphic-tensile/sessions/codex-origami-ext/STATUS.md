Phase: BENCH
Done: Priorities/API published. Acknowledge 20:33 review steering R81/R83: guard finite max refusals, resolve launches, freeze UID/grid/units and aggregate complete matched dispatches only. Stock CPU suite passed (213 cases). Registered independent phase contrast before measurement.
R85 steering acknowledged: replay now enforces publication/source/slot hashes and exact float formatting, including a valid-shaped substitution test (3 tests passed, no remeasurement).
R87/R88 acknowledged: corrected pitched sector sums and split-Y/RR dispatch, tested both orders and invalid leading dimensions. S1 acknowledged: four traffic arms, split then queue; fixed spec L2, sensitivity preregistered. 221 native tests + Python smoke pass.
R87/R88 independent acceptance acknowledged. S1 strided-reader prefreeze f2e020027d9, all private and shared guards pass. One image, no GEMM sweep. A busy guard produced zero slots before the isolated run.
S2 (20:59) acknowledged: WGP units corrected before extension freeze, sensitivity explicit. 48/48 independent CPU replays match. Page probe varied phase, not pitch/sharing. R92–93 acknowledged: C is a start proxy, medians unchanged.
S3 acknowledged: keep the registered excesses, with pitch/size confounding, inadequate C alone, and level attribution only by proxy. Froze all 20 counter endpoints before profiling.
R95 acknowledged: both local acquisition orders operator-attested only. UTC start/end and plan digest required for new dispatches. Collector bound to 438cafb30d9.
R99/R100 acknowledged. Full headers, helper pins, strict IDs/JSON/UTC and prior-source hashes. Four CPU tests pass, both prefixes replay. Frozen effective_su is pre-partial only.
Next: Complete only the unacquired slots; verify against the bound prefixes and publish counter evidence. Cross-check main freeze 009712c7438. Prepare product handoff.
Blockers: First MI355X allocation stopped before acquisition: `WARNING: No such device card3`, then `json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)`. Slurm exposed only card0; require one visible device, not its physical ID. MI300X validation in progress.
First phase launch stopped with 'wrong architecture' before timing. HIP reports 32 WGPs, not 64 CUs (shared/origami/src/origami/hardware.cpp:113). Corrected the host gate only.
Second Slurm guard refused `PermissionError: [Errno 1] Operation not permitted` on per-process sysfs; no dispatch. Use the scheduler-visible rocm-smi per-device process inventory, never privileged access.
R93/R95 acceptance acknowledged. First MI355X profile correctly rejected `ValueError: packed mapping=0 expected 1`. Explicit --uniform_summation_order 0 needed on gfx950, not gfx942. Forecast unchanged; original attempt excluded.
Both collectors stopped on exact scientific zero (ValueError: invalid count). Both usable prefixes preserved. No profile retries for these slots.
Last-updated: 2026-12-16T21:19:20-08:00

Summary:
371a329f7b6: 48/48 CPU replays, 222 native cases; main freeze 009712c7438.
R99: correct DD helper and Agent 2; first 22 calls archived. Only 35+43 missing slots to collect.
R100: SU metadata pre-partial; no expected steals. gfx950 defaults USO ON; explicit off for planned probes.
Stock unchanged. gfx1201 phase excesses admitted with S3 limitations.
