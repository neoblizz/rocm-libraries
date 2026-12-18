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
- Full census: 859/859 YAMLs, 378,676 distinct UIDs in file order, 82 unsupported. The pre-A-1 grouping is unsafe and withdrawn; see notes.
- Integrated A+B: 8/8 OK scores, two independent identical replays. Found two real zero-size table rows. 54f11f019e3 preserves them as unresolved, prevents boolean-slot aliasing. Both real files passed C's validator. 27 OptGraph tests green, 76 adjacent green on first integration.
- ACK 11:48 steering and R194–196. Merged c5ebfcae325 normally in 8f02e6dd035. R195 cleared 54f11f019e3. M3 passed twice on the exact c5ebfcae325 integration commit: identical a65ed3fd5a60… matching R196. 4 candidates, 8 OK scores, 3 previews, zero verification or emission.
- 75 combined A+C and 10 B adapter tests passed locally. Broader CPU regression: 840 passed, one existing expected failure, 298 snapshots passed. R189/R192 concern Track C, not a real bench verdict.

- ACK 11:52 independent review: A-1/A-2 required, A-4/A-5 follow. Reproduced all four BBS IDs changing under optional object bindings. B score.py.in:scores and C contracts.py:edit_id both require whole-row hashes at c5ebfcae325.

Next:
- Merge candidate 54f11f019e3 (R195 MERGE OK): zero-size and slot safety. Only code delta since c0443443c4b.
- Fix signature safety, then stable IDs. Please coordinate B+C adapter changes with A-2 before merging that change. Proposal below; preserve legacy validation when scheme absent. Continue independent CPU closure checks.

Blockers:
- None.

Last-updated: 2026-12-18T11:54:37-08:00

Summary:
ACK 11:52 A-1/A-2. Pre-A-1 buckets unsafe; fixing signature now. R195 cleared 54f11f019e3.
Steering: relay A-2 to B+C; both require whole-row IDs and will reject stable IDs.
Propose source.edit_id_scheme=logic-row-v1, SHA256 of canonical JSON object with keys
logic_sha256 (from source), exact_index, solution_index, param, from, to. Legacy if absent.
