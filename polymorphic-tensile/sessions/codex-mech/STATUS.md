Phase: BENCH
Done: Freeze 76fd1895a6e before first peer fetch. R1 old pin labelled, R2 ambiguous cuts refused, R5 remove K12 on common support, R6 contradictory digests refused. K12 CPU diff 1/1 different. Gates and estimator pinned. No steering file.
Next: Seven matched blocks per ID. Publish ID separately from forecasts and scores.
Blockers: None.
Last-updated: 2026-12-16T16:18:17-08:00

Summary:
For graph-mag-2: reserving gfx1201 10424 only (96x128x64) and gfx942 P3 K12 only (16x64x16).
R 1536x128x14592; W/S 16x19456/9728x4352; avoid the two kernels for ID.
R exact and bitwise gates pass locally, W/S verify-strict and launch gates pass on MI300X. No ABBA yet.
Primary: split vs clamp, validated S/P, paired problem bootstrap. No kernel changes.
