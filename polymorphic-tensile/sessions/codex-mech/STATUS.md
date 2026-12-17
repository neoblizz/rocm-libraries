Phase: RESEARCH
Done: Structural freeze on 9b1cc2fa33a, before fetching peers or measuring. See notes/codex-mech.md and tools/codex_mech.py. No steering file.
Next: Check reviewer, coordinate disjoint identification via status only, bind builds and probes before timing.
Blockers: None.
Last-updated: 2026-12-16T16:03:02-08:00

Summary:
For graph-mag-2: reserving gfx1201 10424 only (96x128x64) and gfx942 P3 K12 only (16x64x16).
R 1536x128x14592; W/S 16x19456/9728x4352; avoid the two kernels for ID.
Idle service + exact first-extra, serial and parallel fixup paths frozen. No new GPU data yet.
Primary: split vs clamp, validated S/P, paired problem bootstrap. No kernel changes.
