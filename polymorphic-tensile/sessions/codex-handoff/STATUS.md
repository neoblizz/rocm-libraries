Phase: DONE

## Done
- Started at db6dd744142; read the handoff spec, component guidance, decisions, handoffs, R67–68 and graph inventory. Read the round-five reviewer at checkpoints.
- Product baseline 9adc6cf7502. All four original handoff refs descended from research commits and added notes. Cap and E1g had identical prerequisite hipBLASLt trees; transpose requires E1g, not the unrelated swizzle change.
- Pre-rewrite changelog (fork only): cell38-dtv-swizzle 387f4c285c2; uso2-start-count 423a131c1c6; col-band-cap 6a55be3ebd7; col-transpose d0e4e4e1ab5.
- R70/R73: staged six implementation/test pairs from 9adc6cf7502. tools/handoff_series.py --staged verified all original before/after blob and mode digests. Old notes preserved at db6dd744142:handoff/. No history marker hits in product deltas. Do not use old-ref ancestry checks after replacement.
- Replaced cell38-dtv-swizzle by exact lease → f0345c9ecef + ee0657f88a4. CPU pytest 53 pass vs five failures on unpatched code; targeted gfx942 assembly verified the two A immediates; shipped logic scope checked. No GPU timing.
- Replaced the other three atomically with exact old-tip leases. Shared 750d09174d6 + 0aabd58851b (mode), 054fadc91aa + 3d1da8200b1 (reset); then either 3deb1b496cd + 5ecc792883c (E1g) or 559a01d9c0f + 9640a3857e1 (band). Transpose 4eff4d457b9 + f64e8be3839 stacks on E1g only. Fetched all four, tools/handoff_series.py and review-5 5b654c209de:tools/codex_review_series5.py strict mode passed: 4/24/24/25 product paths respectively for swizzle/E1g/band/transpose, original blobs, clean history.
- notes/handoff-verification.md: four Release host builds; 31 CPU tests each on band and transpose, both new tests red on their own parents. Focused E1g 6/6; tuning store 42 passed, one locale skip. Protocol fc95dd42e7c frozen before locked gfx1201 recheck: 10 cells × 3 exact column passes, expected UID/index, grids, words, symbol and D hashes. No new timing. tools/test_handoff.py 4 pass.
- R76: joined AB gates by cell, only 2/7 changed E1/A intervals inside ±floor. R72: documented missing cap exclusions. M4 paired F/C separate from forced F/A (24 blocks in 3 acquisitions) and STRUCT losses. R77: nm confirms changed C++ signature on E1g and transpose only. R78: both words matter for transpose, no-enable.
- Updated handoff notes including work stealing (no production win), private layouts and split (no product series). CPU: 14 feature, 8 band and 7 transpose evidence tests passed; exact transpose CSV and strip replay; STRUCT recovery and external fill checks passed.
- R79: reproduced acceptance of 2/13 synthetic faults at 9f63c601e59. Bound each launch argument to its ABI width and offset, and total 204/208 bytes without/with ESM. Added both corruptions on both layouts: 5 receipt tests pass, all private raw launches still pass. No change to evidence or plan.
- R79 strict reviewer replay at 13aa4eeb6f3 rejects all 13 faults. R80: clarified null denominators. R72 guards and R73 current refs in live generators, not just JSON. No historical ledger pairs changed. All 15 IDs retained; added unpriced native transpose and cell38 adapters. 12 native + 5 legacy. Recorded STRUCT limits and separate M4 results.
- tools/test_handoff.py 9 pass, graph_core.py check passed, viewer suite 21 pass (existing unclosed-file warnings). Offline Chromium: all 17 core and 26 independent records, visible measurements and alias navigation, 1,027 replays, no external requests or browser errors. Local HTML only.
- Acknowledged 20:25 steering. Merged origin/polymorphic-tensile e10dc962140; read orchestration/specs/graph-origami.md. Origami now supplies performance/substitution edge estimates only, never selection. Structural graph unchanged. Continue handoff; future mechanism series only when explicitly requested by steering.
- Sync rebased the two shared specs before publishing 36a88144ba5. Retained their canonical ancestry via a9b5b44202f (no tree delta). All four fork histories still pass; exact raw gate export identical, both cap host panels replayed. notes/handoff-index.md covers all 11 native fixes (substitution is an inadmissible baseline); links checked.
- Index pushed at 4d9f5ca64a9. Replayed historical graph_mag_patterns.py with the original ten-pattern manifest in a clean archive of db6dd744142; output byte-identical. Documented this separately from live regeneration.
- Acknowledged 20:31 reviewer steering: R70–R80 rechecked, no pending handoff correction. All four fork tips and the index, native and legacy patterns, tests and viewer are published. No product default changed; use short guarded checks, not general enablement. The swizzle change fixes correctness, not speed.
- Verified origin/polymorphic-tensile e10dc962140 is an ancestor. git diff --check and viewer manifest pass. orchestration/finalize-history.sh codex-handoff output: pt/codex-handoff tip=52229816494 contains_old_base=no host_hits_in_history=0

## Next
- None for this handoff. Origami mechanism extensions are future candidates only upon a separate steering request.

## Blockers
- None. No private harness database configured.

## Last-updated
2026-12-16T20:31:58-08:00

Summary:
- Four clean fork series and notes/handoff-index.md published. No automatic enable.
- E1g 30/30 column checks passed; only 2/7 changed timing intervals inside tolerance. Do not enable transpose.
- All 15 IDs retained + two unpriced adapters; viewer, receipts and frozen replay verified.
- 20:25 and 20:31 steering acknowledged. Review clear; current base, zero history hits.
