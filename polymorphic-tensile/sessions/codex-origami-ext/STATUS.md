Phase: BUILD
Done: Priorities/API published. Acknowledge 20:33 review steering R81/R83: guard finite max refusals, resolve launches, freeze UID/grid/units and aggregate complete matched dispatches only. Stock CPU suite passed (213 cases). Registered independent phase contrast before measurement.
R85 steering acknowledged: replay now enforces publication/source/slot hashes and exact float formatting, including a valid-shaped substitution test (3 tests passed, no remeasurement).
Next: Test new mechanisms; pin remote counter interventions; cross-check main session's per-switch scoring. No private HARNESS_DB; no new origin/develop Origami changes.
Blockers: No free accelerator reported on the allowed MI355X partition at first inventory. No device reservations made.
First phase launch stopped with 'wrong architecture' before timing. HIP reports 32 WGPs, not 64 CUs (shared/origami/src/origami/hardware.cpp:113). Corrected the host gate only.
Last-updated: 2026-12-16T20:47:47-08:00

Summary:
Native and Python switches at a7d64584811; see notes/codex-origami-ext.md §Interface.
Prior stock regression suite: 213 pass. Stock prediction freeze 11dcdbbaeb1.
Probe unresolved at both sizes. R85 replay hardened; ticket source recorded.
Next: targeted tests and per-dispatch counter freeze. Main owns E/STRUCT/M4.
