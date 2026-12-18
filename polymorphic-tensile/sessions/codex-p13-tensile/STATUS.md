Phase: BUILD

Done:
- Track A on pt/p13-tensile (integration base bc8f6349532). Read component guidance; no newer develop changes in scope.
- ACK 11:07 steering: no new native build needed. Reused the CPU rocisa binding with masked devices; disk 50 GB (45 GB start / 40 GB stop).
- Executed the gfx942 loader on a real Equality row. Traced assignment, rejection and the runtime GSU/WGM paths in notes/codex-p13-tensile.md.
- M1 pushed: 75acbc23b77 scoped trace + oracle, 59203d8bd36 enumerator + grouping. 12 CPU tests passed; pre-commit, Black and Pyflakes passed. No change to normal derivation.
- M2 18e8191bfcb: duplicate labels resolved by the same table slot as TensileLite. 13 OptGraph and 76 adjacent CPU tests passed. Independent hash seeds, absolute/relative paths, byte-identical output.
- Checked all 72 YAMLs in gfx942/Equality: all 5,297 exact rows accounted for. 442 removals, 2,974 additions, 5,295 WGM changes. 1,877 runtime-auto splits not guessed. See notes for the two NoReject rows.
- 9bcf85fa511 cross-file fingerprint stream; 77ff5041a0b stronger tests. 18 OptGraph tests green, plus exact state, rejection stdout and return matches vs untouched bc8f6349532 in 186 replays. A/C plans byte-identical with Track C 8339d7a3cb0.

Next:
- Merge candidate 77ff5041a0b (supersedes 18e8191bfcb): live oracle, positional planner, streaming cross-file equivalence and 18 CPU tests.
- Finish CPU-only all-file fingerprint census started at 9bcf85fa511. Pick up review and announced integration merges; M3 is the integrated A→B→C dry run.

Blockers:
- None.

Last-updated: 2026-12-18T11:29:30-08:00

Summary:
M2 candidate 77ff5041a0b: 18 new + 76 adjacent CPU tests passed.
186 exact baseline/off/on comparisons passed; Track C 8339d7a3cb0 plan byte-identical.
All 5,297 Equality-directory rows checked. Cross-library fingerprint census running.
Next: review and integrated dry run. No blockers; ACK 11:07 disk steering.
