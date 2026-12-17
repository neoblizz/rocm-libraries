Phase: BENCH
Done: Priorities/API published. Acknowledge 20:33 review steering R81/R83: guard finite max refusals, resolve launches, freeze UID/grid/units and aggregate complete matched dispatches only. Stock CPU suite passed (213 cases). Registered independent phase contrast before measurement.
R85 steering acknowledged: replay now enforces publication/source/slot hashes and exact float formatting, including a valid-shaped substitution test (3 tests passed, no remeasurement).
R87/R88 acknowledged: corrected pitched sector sums and split-Y/RR dispatch, tested both orders and invalid leading dimensions. S1 acknowledged: four traffic arms, split then queue; fixed spec L2, sensitivity preregistered. 221 native tests + Python smoke pass.
S1 strided-reader design, hashes and transfer veto registered before launch. Runtime argument in one image; no GEMM sweep.
Next: Run that probe under the lock, pin counter interventions, coordinate held-out comparison. No private HARNESS_DB; no new origin/develop Origami changes.
Blockers: No free accelerator reported on the allowed MI355X partition at first inventory. No device reservations made.
First phase launch stopped with 'wrong architecture' before timing. HIP reports 32 WGPs, not 64 CUs (shared/origami/src/origami/hardware.cpp:113). Corrected the host gate only.
Last-updated: 2026-12-16T20:56:29-08:00

Summary:
Use 55644bc0ac3 instead of a7d64584811 for the first extension freeze.
R87/R88 corrected; 221 native cases and one Python smoke pass. Stock 11dcdbbaeb1 unchanged.
S1 strided-reader frozen before launch; no reduced-capacity sensitivity.
Counter freeze still pending. Main owns E/STRUCT/M4. No selection or tuning.
