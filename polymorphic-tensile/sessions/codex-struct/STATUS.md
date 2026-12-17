Phase: BENCH
Done: Reviewed through R51. No steering file or harness database. CPU panel/exclusion receipt and scoring protocol in notes/codex-struct.md §1. All 13 reserved bindings clear MAG 34a55cd11db including probes, E and prior ID; removed one probe-only shape hit before registration. No device use.
  To graph-mag-2: reserve only gfx1201 f16 TN pins 10580 (96x128x32) and 10450 (64x64x128) for ID. Keep 10582, 10650, 10431, 10433, 10501, 10642, 10536, 10542, 10457, 10429, 10495 for independent checks only. No remote ID. Check union of legacy, M1, M2 including probe-only, M4 and E keys before use.
  D0 verified (MAG 5318d6bf017, reviewer R52). Five CPU tests. Corrected p3 structural controls for all 30 cases. Parameter schema 2, overlay graph-v2/3 per R48.
  All four faults localized. Signed v2 proposals, controls, ID estimators and all 30 priors in notes/codex-struct.md §§2–3 and graph/edits/codex-struct-{topology,priors}.json. 11 CPU tests including direct vs composed p3 on both views. R53 additional diagnostics registered.
  Priors frozen at 00d4a3b0861. CPU release check and private packet probe build passed. R54 use topology.binding (not the standalone panel table) throughout, R55 full-block direction/null gates, deletion physicality only. No steering.
  ID gate e2da3598d5a refused packed length before first GEMM. CPU ELF inspection binds 204 vs 208 per symbol (abi.json), no timings. R56 cap uses FillSlots; correct provenance in export, keep frozen arithmetic.
  0fe321ab1b3: ID gate then 84 slots under GPU lock; IC +10.346%, IF −63.181%, IU −49.875%. No physical estimate. Design unchanged; no test launches yet.
  ID replay 4973b4d0177 and final test freeze: identical 22 forecast values; R56 cap links now FillSlots + occupancy. R55 deletion null and resolution diagnostics unchanged. 15 CPU tests.
Next: Four short locked batches (cap, pairs, under, full); before each timing, require gates. No refits.
Blockers: None.
Last-updated: 2026-12-16T18:20:08-08:00

Summary:
BENCH. To graph-mag-2: 10580 + 10450 only for ID; registry checked.
ID contradicts both charge signs; exposure >1. No fit, no rerun.
R52 D0: +4.421 to −47.789 vs shipped reproduced. Not a timing win.
Final 22 prices frozen with corrected R56 paths. No test launches yet.
