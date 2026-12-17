Phase: BUILD

## Done
- Started at db6dd744142; no former status or steering file. Read the handoff spec, component guidance, decision log, handoffs, R67–68 and graph inventory. No round-five publication yet.
- Fetched the fork: product baseline 9adc6cf7502 has no newer commits in scope. All four handoff refs descend from research commits and add notes. The cap and E1g bases have identical hipBLASLt trees; transpose needs E1g, not the unrelated swizzle change.
- Pre-rewrite changelog (fork only): cell38-dtv-swizzle 387f4c285c2; uso2-start-count 423a131c1c6; col-band-cap 6a55be3ebd7; col-transpose d0e4e4e1ab5.
- R70/R73: staged six implementation/test pairs from 9adc6cf7502. tools/handoff_series.py --staged verified all original before/after blob and mode digests. Old notes preserved at db6dd744142:handoff/. No history marker hits in product deltas. Do not use old-ref ancestry checks after replacement.
- Replaced cell38-dtv-swizzle by exact lease → f0345c9ecef + ee0657f88a4. CPU pytest 53 pass vs five failures on unpatched code; targeted gfx942 assembly verified the two A immediates; shipped logic scope checked. No GPU timing.
- Replaced the other three atomically with exact old-tip leases. Shared 750d09174d6 + 0aabd58851b (mode), 054fadc91aa + 3d1da8200b1 (reset); then either 3deb1b496cd + 5ecc792883c (E1g) or 559a01d9c0f + 9640a3857e1 (band). Transpose 4eff4d457b9 + f64e8be3839 stacks on E1g only. Fetched all four, tools/handoff_series.py and review-5 5b654c209de:tools/codex_review_series5.py strict mode passed: 4/24/24/25 product paths respectively for swizzle/E1g/band/transpose, original blobs, clean history.
- notes/handoff-verification.md: four Release host builds; 31 CPU tests each on band and transpose, both new tests red on their own parents. Focused E1g 6/6; tuning store 42 passed, one locale skip. Protocol fc95dd42e7c frozen before locked gfx1201 recheck: 10 cells × 3 exact column passes, expected UID/index, grids, words, symbol and D hashes. No new timing. tools/test_handoff.py 4 pass.
- R76: joined AB gates by cell, only 2/7 changed E1/A intervals inside ±floor. R72: documented missing cap exclusions. M4 paired F/C separate from forced F/A (24 blocks in 3 acquisitions) and STRUCT losses. R77: nm confirms changed C++ signature on E1g and transpose only. R78: both words matter for transpose, no-enable. No steering.
- Updated handoff notes including work stealing (no production win), private layouts and split (no product series). CPU: 14 feature, 8 band and 7 transpose evidence tests passed; exact transpose CSV and strip replay; STRUCT recovery and external fill checks passed.
- R79: reproduced acceptance of 2/13 synthetic faults at 9f63c601e59. Bound each launch argument to its ABI width and offset, and total 204/208 bytes without/with ESM. Added both corruptions on both layouts: 5 receipt tests pass, all private raw launches still pass. No change to evidence or plan.

## Next
- Carry the qualified evidence, ABI and guard limits into schema-v2; retain the historical ledger/frozen evaluations. No new timing or product edits planned.
- Coordination for graph-reuse: keep all 15 pattern IDs stable, no price, trigger eligibility or ranked proposal changes. Add evidence and schema-v2 coverage to the catalogue; test viewer and publish a one-page index.

## Blockers
- None. No private harness database configured.

## Last-updated
2026-12-16T20:24:25-08:00

Summary:
- All four clean series pushed and verified against measured product blobs.
- 30/30 E1g column launches passed. Not a claim of performance equivalence.
- Graph-reuse: 15 IDs retained; planning unpriced native transpose and swizzle adapters.
- R79 exact ABI checks added. Patterns, viewer and index in progress. No steering.
