# STATUS: uso-column-mode

Phase: BUILD

## Done
- Correction round 2 (orchestrator prompt and ORCHESTRATOR.md 02:15 PST, reviewer round 28): acknowledged. Work in progress:
  - Predictions P7a-d for the C++ preference-reset fix committed before building (`89a6b3fe832`, notes §5.9).
- Correction round (orchestrator, 2026-12-16T09:51Z, plus ORCHESTRATOR.md entries through 01:54 PST). All of it is acknowledged and addressed; the table is below.
- New library bug found and fixed (`3a99fa088af`), beyond the reviewer list:
  - With a default C++ GemmPreference (-1), `GemmInstance::algoGetHeuristic` passed the handle's mode, and `rocblaslt_algo_get_heuristic_cpp` wrote it over the descriptor's resolved mode.
  - Measured on gfx1201 before the fix: descriptor 1 with handle 0, and descriptor 1 with handle 2, both launched with rows not uniform (new gtest failed 2/2).
  - After the fix: the test passes, and 2/2 cases discriminate.
- Unit tests after all library changes:
  - USO, aux, tuning and grouped suites: 153 passed, 0 failed.
  - Ext-adjacent suites: 66 passed, 0 failed.
  - The rest skip. gfx1201 ships no grouped solutions, so every grouped launch test skips here.
- Earlier deliverables are unchanged:
  - uso=2 column-only mode, bitwise-gated on every timed solution (pins 24/24, heuristic 16/16). The device library is byte-identical.
  - Parity tables (§4) and option B (§5), with every number labelled measured `[M]` or predicted `[P]`/hypothesis `[H]` in notes/uso-column-mode.md.
- Merged the current origin/polymorphic-tensile (30cb77a58a1) into the branch. It was clean, and no force-push was needed. finalize-history output: see the Summary below.

### Corrections addressed (round 1)
| item | fix | evidence (commit) |
|---|---|---|
| Grouped C launch cache omits effective USO; heuristic got `!= 0` | Cache keyed on the effective int mode; heuristic gets 0/1/2 | `251ea463083`. `tools/uso_col_cache_probe.sh`: exit 1 at 4ab8978b482 (6/6 stale on each route), exit 0 from 251ea463083 (0/6 stale, 3/3 same-mode reuse, 0/9 changed index) (`3a99fa088af`) |
| Tests for 2->1, 0->2 without heuristic | `GroupedMatmul.smoke_UsoModeChangeRebuildsCachedLaunch`: 2->1, 0->2, 1->2, 1->0 on both the descriptor and handle routes, bytes vs a fresh launch. Skips on gfx1201 (no grouped kernels); the CPU probe covers this GPU | `3a99fa088af` |
| C++ mixed-mode overwrite / descriptor vs handle with an unset preference | **Bug, fixed.** A -1 preference now keeps the descriptor-resolved mode. `smoke_UsoExtDescriptorModeOutranksHandle` failed 2/2 before the fix and passes after; §5.8 corrected (it had said "intended") | `3a99fa088af`, `d4e9e1c4188` |
| gtest row failure under mode 2 | A row difference under mode 2 is a printed diagnostic, not a failure or a count | `251ea463083` |
| Mixed group [2,1] keeps SU16 | Strictest member wins | `4ab8978b482` (reviewer 9/9) |
| §4 CV .05 vs .20; KV128 own null; KV512 S 2->16, COL/map0 -1.61%; S-cap only for powers of two | Text corrected: own null 15.08/19.77%, exception and caveat recorded | `07c75f1a175` |
| §5.4 mixed frames; Llama b4 at .05 | One frame at .20. A .05 sensitivity frame (`USO_COL_CV_MAX`) was recomputed: SLOT 6/8, null 2.42%, llama b4 +15.05% | `d4e9e1c4188` |
| b8rt/b8 same-frame numbers | STRICT -0.269/-0.085%, SLOT +0.366/+0.199% | `d4e9e1c4188` |
| 26 singleton arm-pairs on 45 pin blocks | Counted (base 7, uso1 9, map0 6, col 4); 32 complete nulls | `d4e9e1c4188` |
| Warning fires 6/12; pin 10555 Q and 70B Q +3.22/+6.55% (slower) | Recorded in §2.1 and §4.2 | `07c75f1a175` |
| GSUC packed bit 15; wg1 adjacency is not co-residency | §5.6 and §5.4 corrected | `b531acd3b17`, `07c75f1a175` |
| Gate counts accept incomplete or mismatched trials | Reducer requires exact rep IDs, the pinned algo, each arm's expected uso mode, and the declared cell x arm x clause set. `uso_col_gate_mutation_check.sh` rejects 6/6 edits (drop, duplicate, rep 4, algo 730, uso 0, delete all 3). Published gate summaries are unchanged | `4b9c88e577f`, `d4e9e1c4188`, `6589816e8b2` |
| P5(d) bytes beyond g8; runtime b8rt output identity | **Measured:** regenerated gsuG vs control+setSplitK(G) give equal D bytes, kernels, args and workspace at g=4, 8 and 16 (12/12), with the prediction committed first. Caveat: llama row mode has the same D at g8 and g16 | `191ba2c6617` (prediction), `d4e9e1c4188` (result) |
| Row break not guaranteed (KV N128 10614, Qwen gateup N128) | §2.1 and §3.2 wording | `07c75f1a175` |
| Option B traffic 2x low; universal exclusion | Correction committed before timing; exclusion withdrawn (qwen K/N 148) | `c1574705419` |
| §5.7: STRICT 2/4 per cell, b4c/b4 numbers, doubling not quadrupling, qwen pitch 37,888 B, "equals reduction" unsupported, g2 one class | All corrected; the residual claim is now a hypothesis | `6589816e8b2` |
| Harness col0 breaks the uso_predictor parser; gate every repeat | Parser accepts both formats and exits on any unparsed ALGO line; SUMMARY's first-repeat scope is commented; gates read every repeat | `c1574705419`, `d4e9e1c4188` |
| PROMPT.md committed in bc22ec7b5f4 | Untracked since bc7b4815f29 and still untracked. History cleanup is the orchestrator's (no force-push here) | `bc7b4815f29` |

## Next
- Round 2: add the same-instance regression tests and a read-only test hook, and run them on the unfixed library (expect a fail). Then apply the fix, rerun, and run the reviewer's `codex_review_preference.py` (expect exit 0).
- Correct `kernel_launches` in `uso_col_optb_bytes` (9 -> 6) and verify split, arguments and workspace per arm.
- Make the gate reporter exit nonzero when a declared cell is missing.
- `uso_predictor.py`: accept `col0` before or after `name`, and gate every repeat. Same for the harness `SUMMARY`.

## Blockers
- None. For the orchestrator: bc22ec7b5f4 history still holds PROMPT.md identifiers; cleanup is yours.

## Last-updated
2026-12-16T04:05:53-08:00

Summary:
Phase BUILD (correction round 2): urgent C++ bug. A default preference after an explicit 0 or 2 on the same Gemm keeps the override (rows break).
Fix design and predictions P7a-d committed first (89a6b3fe832); next: tests on the unfixed library, then the fix, then the reviewer tool.
Also open: optb_bytes kernel_launches 9 -> 6; whole-cell gate rejection; uso_predictor col0 before/after name and every repeat.
Round-1 deliverables unchanged: uso=2 column mode gated bitwise, parity tables, option B (notes/uso-column-mode.md).
finalize-history pending for this round.
