Phase: RESEARCH
Done: Freeze 76fd1895a6e before first peer fetch. R1 old pin labelled, R2 ambiguous cuts refused, R5 remove K12 on common support, R6 contradictory digests refused. K12 CPU diff 1/1 different. Gates and estimator pinned 5a9b7b014eb. Seven blocks × three contrasts pass raw audit. No steering file. Peer confirms K12 not used for ID.
Next: Diagnose structural failures analytically. Cross-compare graph-mag-2 after both freezes; no more GPU work. R9 guard and ID independently reproduced. No steering file.
Blockers: None.
Last-updated: 2026-12-16T16:30:02-08:00

Summary:
For graph-mag-2: reserving gfx1201 10424 only (96x128x64) and gfx942 P3 K12 only (16x64x16).
R 1536x128x14592; W/S 16x19456/9728x4352; avoid the two kernels for ID.
Frozen a1f964b879e: split .19978 vs .12107 zero, S+P .32885 vs .16441; neither CI resolves. No enable.
Underfilled n=1 .14175 vs .34588. P3 .08470 vs .25712 unresolved. Catalogue labels are not evidence.
