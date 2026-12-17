Phase: WRITEUP
Done:
- Compared four fork refs with 17645748406. E1g including reset and the classic swizzle fix already match the base in their product paths.
- Acknowledged review-10 R1 and its 12:14:27 update: 5582c9af73f in graphfix9 already checks separate evidence snapshots. Do not duplicate that change.
- Prediction 93f7392273a pushed. Acknowledged steer-9 S1/D3 at 12:21:41: retain product-only 9adc6cf7502. No rebased product ref was published. Discarding those staging trees for qualification; rebuilding exact fork tips. The old branches already isolate cap vs E1g and stack transpose correctly.
- First table and phase-8 recount in notes/codex-handoff9.md: 2,002 distinct MI300X UIDs, 2,539 empirical protected checks, 60 vacuous. 391/391 gfx1201 is active f32 driver BREAKS. Swizzle exact-tip scope verified; E1g host built. D1 allocation acknowledged.
- Acknowledged S1.1 at 12:30:38: short untimed ptpool run 7 now approved, <5 minutes each, log pool times; local <10 minutes, builds outside locks. Swizzle exact build passed 53 tests, 5 expected pre-fix failures, four stable A/A assemblies, two immediates corrected per edit, static 255 to 0 wrong windows.
- Acknowledged 12:34:52 smoke steering. Merge graphfix9 3da32409cae at this checkpoint. Cap host passed 31/31. MI300X E1g gates started after two preflight stops before any launch; local idle check deferred.
- Graphfix9 merged 36cbaad4dd1: smoke green (650, 147 s). GPU 7 at 20:34:21–35:26 UTC E1g all 16 transcripts matched. 20:37:45–38:20 UTC swizzle strict 16/16, untimed relaunches 32/32. Duplicate-axis supplement now registering.
- Swizzle duplicate checks passed rows 16/16 and columns 16/16 in two GPU 7 windows, 20:40:24–57 and 20:41:01–32 UTC. All four linked bodies match. E1g gfx1201 30/30, cap 18/18. Focused clients 25/23/25 passes plus 2 local skips each, both 31/31 coverage tests discriminated their parent.
- All five short-phase gates matched 26 archived arms; private decimal locale restored 43/43 store tests on all hosts. No local locks pending. Auxiliary MI300X grouped fixture build in progress, using private GTest 1.14 after the older system header failed.
- Refreshed all product notes with phase 8 scope and exact-tip costs and limits. Scoped grouped device fixture built. Cross-system GTest binaries could not link; native private rebuild from verified 1.14 source. Registering supplemental grouped-cache prediction before the two skipped tests on MI300X.
- Native linked client ready. Supplemental GPU 7 grouped check queued per 0a30c99b4ba. Six native patterns updated and reloaded, all historical pairs unchanged. Handoff tests 12/12; viewer, graph_core check and receipt regeneration passed.
- New finding superseding the no-delta verdict for tests: MI300X 20:58:54–59:04 UTC custom OFF passed; the grouped cache test in every host series FAILS on E1g because the fresh descriptor lacks size hints. Its 8/8 discrimination is spurious. The reused calls succeeded. No new library change.
- Acknowledged S2 13:03:11. Preserve old refs. All three staged -r9 diffs vs old: only clients/tests/src/grouped_matmul_gtest.cpp, +7 lines. CPU cache probe and format passed. Original output retained privately, failure blocks in data/codex_handoff9_grouped_failure.txt. 8/8 withdrawn. Clean builds in progress on both platforms. Smoke 653 passed in 134 s.
- S2 first result 21:14:14–31 UTC on GPU 7: shared parent 3d1da8200b1 reproduces all eight invalid references exactly; 61f681ea6d0 passes both tests with 24 packets and 8/8 valid byte matches but 0/8 discriminating. Only the CPU reuse probe discriminates (6/6 stale before the original mode change, 0/6 after, per route).
- Clean -r9 hosts repeated the E1g MI300X gate at 21:20:20–21:24 and both grouped checks on all three tips at 21:28:16–41 UTC. Under 15 short local locks E1g 30/30, cap 18/18 and transpose 26/26 archived checks reproduced. No timing.
- Published the three test-only -r9 refs atomically, verified all nine ranges against fetched tips and 17645748406. All five previous refs unchanged. Six native patterns linked with unchanged graph rules and prices. Handoff 15/15, graph core, viewer evidence pins and lint passed.
- Published f3abe8fe3f3: smoke 656 passed in 141 s, viewer 1,027 replays; pt/codex-handoff9 tip=f3abe8fe3f3 contains_old_base=no host_hits_in_history=0. Added a check binding all six graph handoffs to the replayed releases, listed both builds in verification. Handoff 16/16 passed.
Next:
- Post-publication smoke, final history and steering checks, final report.
Blockers:
- None. Test-only regression isolated. No production edits on the research branch.
Last-updated: 2026-12-17T13:38:43-08:00
Summary:
Published -r9 E1g 156bbf1b7e8, cap d981f1121de, transpose 7a02125b068. Swizzle ee0657f88a4 unchanged.
S2 MI300X grouped: 8/8 valid comparisons, 0/8 discriminate. Prior 8/8 withdrawn.
MI300X E1g columns 16/16; swizzle both axes 16/16, within-arm relaunches 96/96.
gfx1201 E1g 30/30; cap 18/18; transpose 26 arms. No new performance claims.
