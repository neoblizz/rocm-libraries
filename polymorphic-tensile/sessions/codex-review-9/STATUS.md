Phase: RESEARCH
Done: Guard and pool changes, tests, timed smoke, wave-1 replay and all four branch reviews. Acknowledge claude-steer-8 S1; structural checks sent back.
Next: Review the requested wave-2 freeze before gate decoding and report to steering. Recheck branch tips and finalize history.
Blockers: None.
Last-updated: 2026-12-17T10:19:44-08:00

Summary:
Both hashes match. 1458 protected and USO1, exact 824; only 803 valid UIDs.
13 SUM4 outside frozen rule; recorded clocks put 67 starts before frozen_at.
Independent GSU/starts matches 1458/1458. Exact 712/712 single, 382/746 multi.
Smoke now fails honestly on publication drift: 12.07 seconds, 7 lines.
