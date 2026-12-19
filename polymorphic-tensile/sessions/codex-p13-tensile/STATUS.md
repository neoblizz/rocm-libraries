Phase: DONE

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
- ACK R203–205, R214. Product integrated 2b48acd7ec2 (R195). A-1 fixed at 6d573c3dcfd: nine red-to-green regressions, 84 A+C tests passed, Black, Pyflakes and hooks passed. Same BBS report for seeds 13 and 37.
- Checked all 72 Equality files: 3,927 supported controls, 3,924 groups, three pairs, no mixed stored/regenerated kernel or stored solution names. Full 859-file replay started. No index inferred from installed artifacts.
- Merged f4280703f7c in 848b11d9d50. ACK R217, merged 0862701f84d. 6f18ac3f1ac fixes A-4 plus library mode and generator-only scope; 48535b15f1e fixes remaining A-5 proxy/retry nits. 93 A+C tests and 11 B adapter tests passed at f4280703f7c + fixes. CLI without Git exits 2.
- Completed closure audit: 368 default GridBased + Equality files, 35,595,928 rows. 326 generator refusals despite argument support; 151 legal additions without runtime support. See notes; no launch claims.
- ACK 12:07 R218: 6d573c3dcfd MERGE OK. Reconciled counts: two within-file pairs plus one across files. All 3,927 controls matched loaded state. 186 untouched/on/off comparisons matched after proxy fixes.
- A-2 e9f0d7c6602 opt-in ready: 0/4 IDs changed on binding, 4/4 legacy IDs changed. Both plan hashes changed. Current B/C refuse new IDs so retained legacy default pending their updates. See notes for canonical vector.
- A+C 100 passed, adjacent suite 840 passed plus one expected failure, B adapter 15 passed. Product 0862701f84d M3 repeated identically: 72a440e670ed…, four stock abstentions, four OK Formocast scores, three previews, no verification or emission.
- ACK R220 (48535b15f1e MERGE OK), R222 (e9f0d7c6602 MERGE OK WITH FOLLOW-UPS as opt-in only). ACK 12:18 E1c pool exclusion: no pool, HOLD or other-session data access. Only CPU work here.
- A-1 census complete: 378,594 supported, 375,170 groups. Zero mixed kernel names or CU counts; 1,600 groups have different stored solution labels. Checking all 5,512 grouped controls against full states and prepared symbols.
- CPU-only object checks: three Equality pairs built separately all match both assembly and main objects within each pair. Two-kernel BBS matched untouched bc8f6349532 on assembly, main .co and metadata. Helper .hsaco text matched but HIP CUID metadata differed. No timings or launches.
- ACK R226–229. Merged product 30d00df08cd (includes A at 9f5a0c346e7), then 2593c1b45b4 (B logical ID reader). M3 on exact 30d00df08cd repeated identically (53faa06c747e…); 16 B adapter tests passed.
- 397909412f6 fixes missing-symbol fallback on a private prepared kernel. 106 A+C passed. 7,748/7,748 match native naming over 60 files; zero prepared-name differences in all 2,088 non-singleton groups. Checked full-state differences in notes.
- ACK 12:24 R232. Merged ed8b45d3883 with both reviewed readers. Before switching, verified BBS same IDs with/without real object bindings; C accepted matching scores and rejected stale scores with exit 5. All three residual sample pairs matched main assembly and ELF. The real unnamed fixture now matches its built symbol.
- A-2 default 3787888eb58: 109 A+C passed, three separate real-logic tests passed, B adapter 18 passed. Default BBS reports identical on seeds 13/37 (558f436f88c6…), legacy input still accepted, no verification or delivery.
- ACK 12:27 R234 MERGE OK, R204 closed. 48 OptGraph tests, 96.01% package statement/branch coverage. Both readers validated all 72 Equality-directory plans, 8,711 distinct logical IDs and 17,422 scores (5,735 Formocast OK; others unsupported, no errors).
- ACK 12:30 steering: D37 E1c passed at a205a691ac7, 265/272 signs matched on recount of steering's published rows. Retain C's dispersion gate. Not fresh prediction accuracy, overlay speedup or proof of C++ apply.
- ACK 12:32 R237–239: A c9b9e87fe21 integrated at 2adc28632ff (R238 MERGE OK). Fast-forwarded to product 04ea93860a3. Code unchanged since 3787888eb58. No outstanding Track A review findings.
- M3 on 04ea93860a3: 129 A+C and 4 real-logic tests passed. Identical reports on seeds 13/37 (0183be0c4b3f…), 4 candidates, 3 previews, no verification or emission. Bound and legacy scores passed; stale scores refused (exit 5).
- All 72 plan digests matched between relative/absolute paths and two seeds at c9b9e87fe21. Independently recomputed 8,711 IDs. Evidence in notes/codex-p13-tensile.md. Removed session builds and detached scratch checkout.
- Final evidence pushed at 6e3f1e81866. Pre-commit and diff checks passed. Verified origin/polymorphic-tensile e08c461685e is an ancestor. finalize-history.sh codex-p13-tensile checks this worktree's HEAD and prints the session label, not the branch name:
  pt/codex-p13-tensile tip=6e3f1e81866 contains_old_base=no host_hits_in_history=0

- ACK R243, R246–248 and 13:02 steering: reopen at baa1a6eb514 for R255. Exact-key auto-GSU only; CPU masked, merge-only, review-13 then steering. No CONTRACT edits.
- ACK 13:05 R256: include both GA2 and GA3 main-stage geometry. Fetched develop: no overlap. No harness database set. Planner changes do not emit assembly.
- Feasible on the fixed gfx942 profile (shared/origami/edit_delta/bindings.cpp:18, 304 CUs), ordinary GEMM. Contractions.py:SizeMapping.FromOriginalState binds sync use; include/Tensile/ContractionSolution.hpp:106,113 bind capacity. Resolve per exact row, not per solution.
- Integration caveat for steering: at 04ea93860a3, shared/origami/edit_delta/score.py.in:102-119,145-146,209-232 returns unsupported for new derivations AND positive from != raw -1, regardless of marker. C ranking.py:rank still queues removals. Different YAML hashes require different logic-row-v1 IDs; incumbent signatures must also stay source-bound.
- ACK 13:09 marker and 13:22 integration. Merged 576edb032b6 (B 4539530d2a8, R260) normally at 72344ef04b1. A uses derived_changes.AutoGSU = [-1, from], with the effective split in WorkspaceCheck. No CONTRACT changes by A.
- d8f0a96013f pushed. Red before: two per-row planner tests and witness row 169. Green: 71 masked A tests, 152 A+C, 4 separate real CLI with OPTGRAPH_SCORER set, 20 B adapter. Black, Pyflakes and pre-commit passed.
- replay_autogsu.py: matched 269/269 automatic E1b splits (191 GA2, 78 GA3) and 3 explicit controls. All 8 unspecialized E2 inputs rank legal runtime 2 -> 1 first. With R260, all 8 Formocast scores match the specialized controls, stock abstains. Only AutoGSU and source-bound id/active_signature differ on the edit bytes. CPU fixtures only.
- M3 on clean d8f0a96013f, seeds 13/37: identical full reports versus the 04ea93860a3 planner loaded in the same checkout, SHA-256 869aad1dcf0165f48ac05e8e2a419f4aafdef249f50bc64756c5bfe220c1e902. Four candidates; three previews; no verification or delivery.
- ACK R262 MERGE OK (closes R260), R263–264 and R267. Steering merged f5ee702e54e at e1980cbd111. R267's 113/113 is CPU coverage only: 111 removals by default, two additions opt-in. No timings or delivery by A.
- All 72 Equality-directory plans reproduced across seeds and paths. All 8,711 prior edits byte-identical; 1,877 new automatic GSU edits (267 removals, 1,610 additions), four unresolved entries. Native C++ matched Python for all 1,877 plus 269 E1b automatic rows and 14 edge cases. Adjacent suite: 840 passed, one existing xfail, 298 snapshots passed.
- ACK 13:38 steering: fast-forward merged 32a5273a57d with C d75dbea0fa8 (R265/266/268). CONTRACT.md:85 matches legal automatic GSU edits: [-1, from], effective WorkspaceCheck, no WGM marker. R268 addresses R264 for the declared key. E1b row 2 gives 2 at 304 CUs but 1 at 228 in both native and Python. E3 must check the live 304-CU profile separately.
- Clean 32a5273a57d: 159 A+C and four separate real CLI tests passed. Replayed all 272 splits and eight E2 comparisons. M3 seeds 13/37 identical 2ea6f06f6279…, candidates unchanged from 04ea93860a3, no verification or emission.
- ACK 13:55 R269 integration PASS at 32a5273a57d: independent M3 digest, 159 + 4 pytest and 261 CTests, R267 replay and R268 negative control confirmed. No E3 timing assignment.
- Evidence pushed at 7a3da789ce7; removed session build trees. Read-only finalize-history.sh codex-p13-tensile (origin/polymorphic-tensile e08c461685e is an ancestor):
  pt/codex-p13-tensile tip=7a3da789ce7 contains_old_base=no host_hits_in_history=0
- ACK 14:17 steering: R278 cleared the documentation at b965fb56ee2. Fast-forwarded to 60fb4ce7879, which includes it via e3bf2ef1421. No changes in projects/ or shared/ relative to the tested 32a5273a57d.
- ACK 15:40 closeout by 16:30 and R302 (a12130a6ee1 MERGE OK). Product code frozen at 32a5273a57d. This closeout changes only Track A notes and STATUS.
- Review-13 F3 replays (e290262b927:polymorphic-tensile/notes/codex-review-13.md:4357-4378,4565-4589): on gfx942/304 CUs the CPU split matched all observed automatic splits, E3 200/200 (R290) and E3R 149/149 (R300). E3R index 31: the untimed bench witness found no solution, so no split was observed. Not a discrepancy; no cause inferred. Another 50 were unattempted.
- ACK R305. Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.
- Split equality only; no timing or prediction accuracy claim. Track A ran CPU checks only.
- Pushed the E3/E3R evidence at c4e72fb2c47. Diff and pre-commit checks passed. Verified origin/polymorphic-tensile e08c461685e is an ancestor. Finalize-history output for the pushed evidence:
  pt/codex-p13-tensile tip=c4e72fb2c47 contains_old_base=no host_hits_in_history=0

Next:
- No Track A work remains. Steering merges the notes and STATUS after review-13 checks the final tip.

Blockers:
- None.

Last-updated: 2026-12-18T15:43:54-08:00

Summary:
DONE. R262 integrated, R269 PASS. Product unchanged since 32a5273a57d. History clean at c4e72fb2c47.
gfx942/304 CUs: 349/349 observed automatic splits matched, E3 200/200 (R290) + E3R 149/149 (R300).
Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.
E3R index 31 had no observed split. No timing or accuracy claim. 159 A+C + 4 real CLI tests passed.
