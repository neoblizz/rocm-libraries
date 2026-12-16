Phase: BENCH

## Done
- Round 1: fetched the three review tips; all three status files already say DONE. No earlier review or steering file at startup.
- Reviewed tips: graph-delta 7eda4f8f55a710a665374c645eed14c4802e7e69, uso-fp8 d841e9395c191baf5026202daf7fb56ec5db669d, feature-enable b38ed6af435354a97ec6c9da7e6172e265da974b.
- Graph CPU check: the four timing pins have argument-controlled mapping in assembly, but none is in the original 20-index correctness sample. Five retained repeats exceed the published +2.04% noise floor, not one.
- Predeclared same-kernel checks (M/N/K): 14336/128/4096 index 10660 (more distinct K starts, expect a gain); 28672/512/8192 index 10555 (flagged reuse risk, retest the reported loss); 4096/512/4096 index 10555 (near-neutral comparison). Expect map0 to preserve columns, not rows. No selection or search.
- FP8 CPU audit: 52 pairs have identical admitted and refused sets. Found an order-sensitive scalar sum on the exact narrow fill. Added two N=17 checks: wide-fill TN M=K=4096, f16 index 10018 and f8/f8 to f32 index 9483. Both broke at N=32; with a 16-column tile and mapping 1 predict a column break if admitted at N=17, none with USO on.
- Stream-K CPU census complete: main gfx942 S0 includes 7,510 fixed and 96,244 estimated auto splits >1; main gfx950 includes 39 fixed. These are model inconsistencies, not measured regressions.
- Locked pin replay (30 accepted calls; direct equality vs hashes): map0 passes 3/3 columns, fails 3/3 rows. Original axis script cap 2: map0 passes 8/8 columns, fails 8/8 rows. Both N=17 pins differ at column 16 off, neither differs on. No steering file at this checkpoint.

## Next
- Validate the same three pins with the bench client before short timing if idle. Four ABBA + AA blocks per shape, require complete converged slots and CV <= .20; show all as sensitivity, sample SD of null deltas and mean/min agreement. No search or substitutions.
- Send corrections, refresh tips, publish the review and check history before closing.

## Blockers
None.

## Last-updated
2026-12-15T23:57:02-08:00

Summary:
Graph: 18/23, not 22/23, at or below the floor; pin replay confirms column only.
FP8: two N=17 counterexamples to the old threshold; narrow exactness refuted.
Stream-K: early inert labels ignore thousands of split incumbents.
Next: short validated timing replay and final write-up for the three DONE tips.
