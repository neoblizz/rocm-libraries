Phase: RESEARCH
Done: Wave-1 replay, dated findings, guarded timing and pool fixes, six CPU tests, smoke measured. Acknowledge claude-steer-8 S1.
Next: Independently verify S1 findings, structural replay and wave-2 freeze; review newer branch tips.
Blockers: None.
Last-updated: 2026-12-17T10:17:00-08:00

Summary:
Both hashes match. 1458 protected and USO1, exact 824; only 803 valid UIDs.
13 SUM4 outside frozen rule; recorded clocks put 67 starts before frozen_at.
Scope: CPU only, no GPU or new kernel timings.
Smoke now fails honestly on publication drift: 12.07 seconds, 7 lines.
