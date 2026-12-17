Phase: BUILD

## Done
- Started at db6dd744142; no former status or steering file. Read the handoff spec, component guidance, decision log, handoffs, R67–68 and graph inventory. No round-five publication yet.
- Fetched the fork: product baseline 9adc6cf7502 has no newer commits in scope. All four handoff refs descend from research commits and add notes. The cap and E1g bases have identical hipBLASLt trees; transpose needs E1g, not the unrelated swizzle change.
- Pre-rewrite changelog (fork only): cell38-dtv-swizzle 387f4c285c2; uso2-start-count 423a131c1c6; col-band-cap 6a55be3ebd7; col-transpose d0e4e4e1ab5.
- R70/R73: staged six implementation/test pairs from 9adc6cf7502. tools/handoff_series.py --staged verified all original before/after blob and mode digests. Old notes preserved at db6dd744142:handoff/. No history marker hits in product deltas. Do not use old-ref ancestry checks after replacement.
- Replaced cell38-dtv-swizzle by exact lease → f0345c9ecef + ee0657f88a4. CPU pytest 53 pass vs five failures on unpatched code; targeted gfx942 assembly verified the two A immediates; shipped logic scope checked. No GPU timing.
- Frozen locked correctness-only checks in graph/edits/codex-handoff-qualification.json. No steering. R72 accepted as a guard limitation, to be documented in both forms; keep the measured cap source unchanged.

## Next
- Complete Release builds on the shared 3d1da8200b1 stack, focused checks and leased updates for the remaining three branches.
- Reconcile M4 paired F/C vs STRUCT forced-word losses, E1/OFF and the transpose parity miss. Audit other recoveries. No new speed prediction or timing run. Any local device work is a locked correctness recheck only.
- Coordination for graph-reuse: keep all 15 pattern IDs stable, no price, trigger eligibility or ranked proposal changes. Add evidence and schema-v2 coverage to the catalogue; test viewer and publish a one-page index.

## Blockers
- None. No private harness database configured.

## Last-updated
2026-12-16T20:06:01-08:00

Summary:
- Swizzle ee0657f88a4 published, CPU red/green and assembly checked.
- R70/R73: clean prerequisite stack staged. R72 cap limit accepted.
- Graph-reuse: two unpriced native adapters planned (transpose, swizzle); no IDs removed.
- Three host builds and evidence/catalogue work remain. No steering.
