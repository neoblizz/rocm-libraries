Phase: WRITEUP

Done:
- Original P6 merged at 9c3ef857160. S1/S2/S4 contracts, A1 (545 archived WGM receipts), B1 (public-only gfx1260 descriptor, native tests, CPU mock and portable handoff), C1 (620 USO receipts). Notes and reproduction: notes/codex-cpu11.md. Original finalize-history: pt/codex-cpu11 tip=d957e5c87d2 contains_old_base=no host_hits_in_history=0.
- S9/S12 relaunch, W0/W1 741ad03b52a → 642b61c0efa: 837 single-start keys, 439 path proofs, 236 independent matches. Multi below 96. E22, G1 and GF exclusions, all 443 private sites checked. No tuning, substitution or deployment.
- S13/S14 W controls: 3a1b9fb43ac forecast, seven contrasts and W2a 410a0f6dbe3 reader. S15/D22 W1 interruption preserved and unscored eaadb0c85d6. W1b separate 88ff1d4daac → 6d660d813b5, including all ledger receipts and public control decision.
- S17/D23 GF terminal. W3a E46/E49 blind replay CLI: draw 1201120, bootstrap 11020. 11008 only for original wire order. W2b 2c7b74e7d14, W2c byte check ddf5c2d6383, W2d public R48 ledger and cache disposition c0cc5087ba0. Earlier Linux timing values unread.
- S18/D24 and S19/D25c final: E56 5cdc9e09275 alone governs qualification. 2bbb9c1f54f concurrent proposal withdrawn bf0bc17df3c; criterion is a replay only. B12–14 admission chain checked through 9bb679f4a4e, six no-op seals. First four guard records concern product, fifth concerns missing batch startup, not hardware. No timed trial yet.
- 23:58 steering acknowledged: >=50 GiB free, 73 GiB at check. No large captures. W1 incident hashes, W1b ledger and sealed score replayed intact; no missing CPU11 deliverables. Peer branches have independent post-incident commits d301f376971 and a40b245bfa3; no inspection of others' private state. L11 already queued and released by eval11. No pool use here.
- Base 18690473d08 merged at 5c005010ee8 with 11 ledger entries and 6 seals retained. Aborted a pull that tried to replay the merge; pushed the original merge unchanged with --rebase --ff-only. Masked smoke at untouched e3c3c8c5368: exit 0, 212s, 36 suites, 1095 tests. A1, C1, W0, W1b and W2b/d replayed.
- W4c frozen scale vs .035 minimum checked on 7 × 5 cells. Eight consecutive admission seals through 9bcca11b57a, rechecked at B19 4e7c73224bd. Index 5 is scheduler evidence only. L9 frozen 430f4fb55be. S22 seen.
- W4d: scratch first-touch audit dd8db1c897d6 reproduced, 439 roster sites and four controls. Traversal s11 still open on indirect paths. Full masked support replay after merge, 63 focused tests, Ruff clean. E75 noted, no label access.
- D25d at 00:40 acknowledged. W4e warns burst11/eval11: DEVICE name check in frozen offline decoder too. E56 unchanged. D25c through 3afe61b3c92 checked in each seal commit. Masked smoke at b2d1e067d24: 147s, 36 suites, 1100 tests. 64 focused tests, Ruff.
- S24 D27 seen. W5 complete-roster predicate check proposed (offline only, no exclusions). E77 closed L12; E78 P7 L13 open.
- W5a mock 2491b9684fda reproduced. 32,064 native problem terms plus 841 XCC implications; no change to eligibility. All 12 table hashes checked. 66 focused tests, Ruff, clang-format. E80 L13 still open.
- W4f adapter matches B21 and selector 9. SHA-256 8620344597fe0dfeddd04fb02a52b0a6ee35d48a473abf888b57903481da4d44. Synthetic full wire and malformed witness tests. L13 frozen 1c3a8ab478b.
- S25 D25d. W4g B22–24: first eligible allocation 68905707 and gate 68905712. All raw and reader hashes reproduced. Trial command seal f3299b8c97cf, not a trial result. E83 noted. 71 focused tests, Ruff.
- 01:01 steering acknowledged. W3b venue authority bfd0f90171f8, B25 commitment verified before reading B26. 4d432f8fe8e masked smoke 176s, 36 suites, 1108 tests. 72 focused tests. Unchanged three pilot seals replayed. L14 P7 E85/E86.
- E88 700da730c44 01:07:36, W3c D24 forecast frozen on all 96 × 7 × 5, both ptq seals in this commit. B23 only. No substitutions, label access or launches.
- E91 fce8dfd0999 confirms b841f74aa34 on origin 151 s after registration, both seals reproduced. W3d forecast shape, W4h joint Linux exposed descriptions 2c1e91175d25. B25 checked first. D25d qualifies B23 only. Ten focused tests, Ruff.
- W3e public preflight 2caa327a88b6, exact B28 images, B29 commands, E88 and E91 reproduced. E92 L14 disclosed. 76 masked tests, Ruff.
- Masked smoke at clean 042967b63c9: 191s, 36 suites, 1,113 tests, zero failures. B30 48 gates reported, two public pairs verified. E93 noted. W5b offline continuation contract.
- W5c 81ae0fd6ab70 all 443 sites: no s11 first source assuming generated PC targets and returns. W4d still reproduces. 79 masked tests, Ruff. B31 all gate jobs, B29/30 exact freeze parity verified; E95 40597fc501a release seen.
- W3f 6a49470b7b00: E94/95 all 96 gates, 480 packet bindings, 1,920 output checks, full B31 audit reconstructed. Exact job 68905874 only at B30; no timing exception. 82 masked tests, Ruff.
- W3g B34 timed seal 3db8db431afb checked against W3c, E95, 196 gate files and B29. Independent arithmetic verified on synthetic slots. Fixed an unmocked timestamp lookup in a new test. 85 masked tests, Ruff.
- W3h E96 public-only reader. Refused before publication as intended. Three B34 job pairs replayed at 0dfce0718fb. Masked smoke 38e097f9d1b exit 0, 144s, 36 suites, 1,122 passed. 88 focused tests, Ruff.
- First pass complete, four pairs checked through a106ec7cd10; R87. At bddd182587d, all eight CPU11 ptq hashes, A1–C1, W controls and W3c reverified. All 96 headers tested with synthetic slots. Masked smoke exit 0, 142s, 36 suites, 1,125 passed. Precheck: pt/codex-cpu11 tip=bddd182587d contains_old_base=no host_hits_in_history=0.
- B40 dbdee98bad8 all eight public B34 job pairs verified, repeats 68905993, 68906001, 68906004, 68906032 after first barrier. Last exit 01:52:36 PST. Transport dd4625feca03 is not the E98 label commitment ae0e4e353fce at c77fdd7c51c. R94 seen. No labels before E99.
- Merged base df34e2249c6. Verified ledger union 1,717 lines (13 unique to this branch) and 101 seals (8 unique).
- W3i E99 ca1942c3d26 verified by unchanged W3h reader. 27,648 slots, all 1,344 contrasts, label bytes and two paired intervals matched. Score 2b9e0ddf066b, result edit e2ff863cf55e. R95 acknowledged. No pricing or dispatch change.
- W3i pushed ee522f7e36f ahead of E101. R96 and S34 reproduced it. Masked smoke exit 0 in 176s, 39 suites, 1,227 tests. Preliminary history clean.
- W2e B41 refusal digest reproduced from B11, all eight silent stream hashes verified. B19 and B39 command changes checked. 91 masked tests and Ruff clean. E101 L15 P7 acknowledged.
- At e94663710ef masked ptgate smoke exit 0 in 169s, 39 suites / 1,230 passed. Rechecked all eight ptq forecasts, W3i and W2e. S35 confirms CPU11 replay. E103 and L15 freeze 64281460328 seen. B39 follow-up handed to burst11 under W2e; no counter inference.

Next:
- Verify the current base, finalize history, publish status. No CPU11 analysis outstanding.

Blockers:
- None. Remaining B8 profiling belongs to burst11; it is not used to score W. No new timing by cpu11. DONE due 06:00 PST.

Last-updated: 2026-12-18T02:16:31-08:00

Summary:
W3c b841f74aa34 → E99 reproduced. B23 single only: native −2.83%, repeat −2.81%.
All 96: total − zero −.01851, total − issue −.01286, both pass, veto clear.
Setup only −2.98%, order only +.11%. Three losses also slower on order. No L2 share.
33/96 gain precision, 0 S9.4. B41 cache refusal verified. B8 EA pending. D22a.
