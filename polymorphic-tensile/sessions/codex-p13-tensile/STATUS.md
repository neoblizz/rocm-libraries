Phase: BUILD

Done:
- Track A on pt/p13-tensile (integration base bc8f6349532). Read component guidance; no newer develop changes in scope.
- ACK 11:07 steering: no new native build needed. Reused the CPU rocisa binding with masked devices; disk 50 GB (45 GB start / 40 GB stop).
- Executed the gfx942 loader on a real Equality row. Traced assignment, rejection and the runtime GSU/WGM paths in notes/codex-p13-tensile.md.
- M1 pushed: 75acbc23b77 scoped trace + oracle, 59203d8bd36 enumerator + grouping. 12 CPU tests passed; pre-commit, Black and Pyflakes passed. No change to normal derivation.
- M2 18e8191bfcb: duplicate labels resolved by the same table slot as TensileLite. 13 OptGraph and 76 adjacent CPU tests passed. Independent hash seeds, absolute/relative paths, byte-identical output.
- Checked all 72 YAMLs in gfx942/Equality: all 5,297 exact rows accounted for. 442 removals, 2,974 additions, 5,295 WGM changes. 1,877 runtime-auto splits not guessed. See notes for the two NoReject rows.
- 9bcf85fa511 cross-file fingerprint stream; 77ff5041a0b stronger tests. 18 OptGraph tests green, plus exact state, rejection stdout and return matches vs untouched bc8f6349532 in 186 replays. A/C plans byte-identical with Track C 8339d7a3cb0.
- ACK 11:31 steering and 11:33 review R182: 77ff5041a0b cleared. Observed edges, not causal closure or code identity. Local slots are not installed indices.
- B 8608a3ec478 + C 8339d7a3cb0 archive preflight: repeated real BBS plans through both backends and the mock produced identical reports (4 edits, 8 scores, 3 queued). CPU only, no cache or device claims. Targeted B build started with 75 GB free.
- c0443443c4b uses TensileLite's serialized argument support to exclude scalar WGM on implicitly packed mappings. New regression failed before the fix. 20 tests, Black, Pyflakes and pre-commit passed.
- ACK 11:37 R187, 11:40 steering and 11:43 R190: c0443443c4b integrated. Merged c63dcede76c and 85552ad114e, retaining ancestry. ACK 11:43 push rule: fetch and fast-forward push only, no pull --rebase after merging. E1b gave no verdict; E1c is separate.
- Full census: 859/859 YAMLs, 378,676 distinct UIDs checked in file order. 273,764 active groups and 82 unsupported; reverse ordering identical. Counts include CU-specific, experimental and non-exact data. See notes.
- Integrated A+B: 8/8 OK scores, two independent identical replays. Found two real zero-size table rows. 54f11f019e3 preserves them as unresolved, prevents boolean-slot aliasing. Both real files passed C's validator. 27 OptGraph tests green, 76 adjacent green on first integration.

Next:
- Merge candidate 54f11f019e3: preserve zero-size rows as unresolved and reject ambiguous slot types before lookup. Single delta since R187.
- Pick up further announced merges. M3 requires the integrated CLI with mock verification; C is not in 85552ad114e.

Blockers:
- None.

Last-updated: 2026-12-18T11:46:55-08:00

Summary:
Delta candidate 54f11f019e3: zero extents and slot safety. 27 CPU tests passed.
ACK R187/R190 and 11:40/11:43 integration and push rules. Integrated A+B green.
859 files, 378,676 unique UIDs, 273,764 active signatures, 82 unsupported.
Next: delta review, C integration and M3 dry run. No blockers.
