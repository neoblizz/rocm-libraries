Phase: DONE

## Done
- **Steering R46 acknowledged**: MECH closed after unchanged merge `9d9d52d31e7`; STRUCT added; MAG monitored. All predecessor tools retained. `notes/codex-review-4.md:R68` is the verdict and replay guide; `graph/edits/codex-review-4-*.json` are seven graph records. Protocol R0 `417ebf5fd88`; STRUCT R46 `b989ecaabc7`, R53 `b42873bb974`.
- **Guarded same-incumbent checks only.** No search or substitution found in the published procedures. No general magnitude, parity or USO guarantee. CPU review only, no reviewer GPU, SSH, timings or library edits. Logs cannot certify unrecorded work or private resource use.
- **MECH R11/19/23/26/46**: `tools/codex_review_mech4.py 289cdc640bd --raw` 80 CIs. Back-test split .19978 vs .12107 zero, Stream-K S+P .32885 vs .16441 unresolved. Keep 14/14 static fan-in counts, not latency. M2 explicit projection `5e8aad9d9e8` after six starts: prior-rule replay only. `tools/codex_review_fill_cross4.py 8bf40fa2e9a ac875819498` 240 CIs; 10591 g2 short minus long +.98 to +3.94 pp implied vs −18.41 observed.
- **MAG final R55** `tools/codex_review_escore4.py 387bb31a581 --anchors` 396 panels, 180 CIs. E 305/145 clear of own ID by declared keys, not globally blind: four peer K12 rows, cap exposure, 87 missing + nine nonnumeric indices, 80 pooled floors. Rank .387/.274 < .549. Gated anchored .021432 vs .022309 zero CI [−.004523,+.001068]. Priced 102/68 incl 44 zeros, .030431 vs .042786 unresolved, point gain from anchored Stream-K, not tier. Bind generator and receipt too (`tools/codex_review_eguard4.py 387bb31a581 --diagnose`, R30).
- **MAG R15/21/25/40/52** M1 19/22; memory-only exploratory. M2 8/11. M3 30 pass/pass A, stricter 28 B closes P; save stricter folds separately. M4 F/C −8.68/−11.31% both directions wrong. One-sided no-slowdown, 512 column hashes at gate alpha only. D0 fixed `5318d6bf017`: 10591 g2 K11008 −47.789463% vs shipped, 1,026 old prices unchanged, 21 viewer tests. Cutting GRID_FILL affects 0/1,220 E prices.
- **STRUCT R54–59** `tools/codex_review_struct_trials4.py cc8990e3b50 --release --batch all`: 25 new keys. Priors `00d4a3b0861` before ID on 10580/10450. No physical estimate. `219c57353ff` before all test starts: 22 problems/11 other pins, 616 slots, 480 gate records, all retained, 44 column arms and 32 row arms. R54–57 addressed: use `topology.binding`, not git-only table; explicit FillSlots; post-stride scope. `tools/codex_review_struct_guard4.py cc8990e3b50 --all` sealed 0/225 faults admitted. Keep archive and chronology checks, not bare parser.
- **STRUCT R60–63** `tools/codex_review_struct_report4.py e0cc1a380f9 --native` 152 summaries, 462 loss and 14 rank CIs match. Reject all four. Pooled .178818 vs .234186 zero CI [−.365878,+.054981]. Cap 0/6 signs. Full unresolved. Under .114363 vs .577465 wins vs zero but K order 1/3 and .189860 vs .068016 no-cold. No control promotion.
- **R64–65 positive control** `tools/codex_review_struct_score4.py e0cc1a380f9 --p3 --cut --exact`: repaired ungated P3 vs zero 19/22 gains CI [−.455275,−.021811], equal pins [−.565953,−.056330]. Cut fill moves ten under only, removes resolved win. Grid-8 rank −.943, K order 0/3. Not a hardware gain.
- **R67** `tools/codex_review_struct_limits4.py 74c9233a4a4 --native`: R63 cohort/grid clarified, 26 tests. Same 12/22 outside model under two stresses, not a CI. 28 unchanged lookups; six two-start aliases. Preserve §7 handoff distinctions: paired MAG host F/C on 10555 vs forced-word losses outside guard. Do not count as E1/OFF or expand guard.
- **R4/46/55/62/68** `tools/codex_review_pub4.py --active --history --strict --records` checks reachable pins and history. No new flags. Inherited endpoint in project AGENTS.md:47 and CLAUDE.md:47 plus five older home-path blobs. R62: required pull replayed integration copies; normal tree-identical merge `7c91fb6be5a` rejoins shared `cbc30b578f0`. Use original R46 pins for chronology. Net review artifacts only.

- **R69 STRUCT final** `tools/codex_review_struct_replay4.py 069bcc8985a --native` and `--browser`: 29 tests, two offline passes, 28 cut CIs and 88 controls verified. Six rejected nodes/50 edges in marked preview only, 1,027 cases and 15 patterns unchanged. R67 acknowledged. MAG and STRUCT both DONE.

- **Final checks**: shared base `cbc30b578f0` is an ancestor. All deliverables pushed at `b85072a4c8f`. Seven populated graph records, 127 distinct note pins reachable, 48 executable review tools pass syntax, usage and Ruff F; diff check clean. `orchestration/finalize-history.sh codex-review-4` output:
  pt/codex-review-4 tip=b85072a4c8f contains_old_base=no host_hits_in_history=0

## Next
- None for review. Keep the D0 graph consistency repair and static fan-in count, not a latency or enablement rule.

## Blockers
- None.

## Last-updated
2026-12-16T18:45:50-08:00

Summary:
DONE. Guarded same-incumbent checks only; no parity or USO guarantee.
MAG E and MECH primary gaps unresolved. STRUCT rejects all four edits.
Older P3 beats zero on 22 problems but misses K order 0/3.
Steering R46 fulfilled. R68 guide, R69 viewer verified. History clean.
