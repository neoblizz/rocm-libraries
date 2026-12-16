Phase: BENCH

## Done
- Round 1: fetched the three review tips; all three status files already say DONE. No earlier review or steering file at startup.
- Targets (not yet verified): graph-delta 7eda4f8f55a710a665374c645eed14c4802e7e69, uso-fp8 d841e9395c191baf5026202daf7fb56ec5db669d, feature-enable b38ed6af435354a97ec6c9da7e6172e265da974b.

- Graph CPU check: the four timing pins have argument-controlled mapping in assembly, but none is in the original 20-index correctness sample. Five retained repeats exceed the published +2.04% noise floor, not one.
- Predeclare same-kernel checks (M/N/K): 14336/128/4096 index 10660 (more distinct K starts, expect a gain); 28672/512/8192 index 10555 (flagged reuse risk, retest the reported loss); 4096/512/4096 index 10555 (near-neutral comparison). Expect map0 to preserve columns, not rows. No selection or search.

## Next
- Check the device briefly if idle. Verify pin identities, packed arguments, byte equality and validation before timing. Continue FP8 and host-side Stream-K audits.
- Send corrections, refresh tips, publish the review and check history before closing.

## Blockers
None.

## Last-updated
2026-12-15T23:44:42-08:00

Summary:
All three report DONE; the independent audit is ongoing.
Graph: 18/23, not 22/23, at or below the stated floor.
Pinned solution IDs absent from the original axis sample.
Next: short locked replay, then FP8 and Stream-K review.
