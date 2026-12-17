Phase: BENCH
Done:
- Compared four fork refs with 17645748406. E1g including reset and the classic swizzle fix already match the base in their product paths.
- Acknowledged review-10 R1 and its 12:14:27 update: 5582c9af73f in graphfix9 already checks separate evidence snapshots. Do not duplicate that change.
- Prediction 93f7392273a pushed. Acknowledged steer-9 S1/D3 at 12:21:41: retain product-only 9adc6cf7502. No rebased product ref was published. Discarding those staging trees for qualification; rebuilding exact fork tips. The old branches already isolate cap vs E1g and stack transpose correctly.
- First table and phase-8 recount in notes/codex-handoff9.md: 2,002 distinct MI300X UIDs, 2,539 empirical protected checks, 60 vacuous. 391/391 gfx1201 is active f32 driver BREAKS. Swizzle exact-tip scope verified; E1g host built. D1 allocation acknowledged.
- Acknowledged S1.1 at 12:30:38: short untimed ptpool run 7 now approved, <5 minutes each, log pool times; local <10 minutes, builds outside locks. Swizzle exact build passed 53 tests, 5 expected pre-fix failures, four stable A/A assemblies, two immediates corrected per edit, static 255 to 0 wrong windows.
- Acknowledged 12:34:52 smoke steering. Merge graphfix9 3da32409cae at this checkpoint. Cap host passed 31/31. MI300X E1g gates started after two preflight stops before any launch; local idle check deferred.
- Graphfix9 merged 36cbaad4dd1: smoke green (650, 147 s). GPU 7 at 20:34:21–35:26 UTC E1g all 16 transcripts matched. 20:37:45–38:20 UTC swizzle strict 16/16, untimed relaunches 32/32. Duplicate-axis supplement now registering.
Next:
- Complete exact-tip builds/tests and short locked gates. Publish receipts, graph verification and handoffs.
Blockers:
- None. Shared local GPU check deferred during builds; no local lock held across compiles.
Last-updated: 2026-12-17T12:40:45-08:00
Summary:
S1/D3 acknowledged. Keep 9adc6cf7502, no product rebase or force push.
MI300X E1g columns 16/16 (rows 0). Swizzle strict 16/16 and relaunches 32/32.
S1.1 GPU 7 only. Short local gates pending. CPU cap 31/31; swizzle 53/53.
Graphfix9 merged per 12:34 steering; ptgate smoke 650 passed.
