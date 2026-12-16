# STATUS: uso-column-mode

Phase: DONE

## Done
- Correction round 2 (orchestrator prompt; ORCHESTRATOR.md 02:15 and 04:06 PST; reviewer `pt/codex-review` round 28 and `pt/codex-review-2` round 3): every item is addressed (table below). Predictions P7a-d were committed before building (`89a6b3fe832`), and all four hold (notes §5.9).
- Library fix (`6cc68261afc`): a default C++ GemmPreference (-1) now restores the mode `setProblem` resolved (descriptor, else handle; per grouped member) and the tuning key's mode, after any explicit override on the same instance.
- GPU, gfx1201 RX 9070 XT, ROCm 7.2.0, all under gpu-lock, correctness only (no timing):
  - The two new same-instance tests fail on the unfixed library (50 failures; grouped members stay [X, X]) and pass on the fixed one (12/12 cases discriminate).
  - Round-1 suites: 155 passed / 0 failed and 66 / 0.
  - The reviewer's `codex_review_preference.py` exits 0. Library sha256 prefix `6c8c27f4daf964f2`, unchanged after clang-format on the changed lines.
- Evidence tools: byte replay launch counts (`2cf0c830ec8`), gate reducer declared frame (`d9ad0ab3d21`), scorer completeness (`1127052eb8c`). CPU checks:
  - gate mutation check 13/13;
  - scorer self-test 28/28;
  - the reviewer's `codex_review_repeats.py --repeat-flag=--reps --gate ...` reports 0 failed checks at `6cc68261afc` and after the merge.
- Merged the current origin/polymorphic-tensile (`0327e72904d`) into the branch as `fb387ceb802`. It was clean, with no force-push. finalize-history (2026-12-16T04:30:51-08:00): `pt/uso-column-mode tip=fb387ceb802 contains_old_base=no host_hits_in_history=0`.
- Earlier deliverables are unchanged:
  - uso=2 column-only mode, bitwise-gated on every timed solution (pins 24/24, heuristic 16/16);
  - parity tables (§4) and option B (§5), labelled `[M]`/`[P]`/`[H]` in notes/uso-column-mode.md.

### Corrections addressed (round 2)
| item | fix | evidence |
|---|---|---|
| URGENT: on one C++ `Gemm` (handle 1, descriptor 1), -1 -> 0 or 2 -> -1 kept `0x01200001` (384 unequal row elements) | `setProblem`'s per-problem mode and tuning-key mode are recorded; -1 restores them (each grouped member, never from the handle); applied for every preference value | `6cc68261afc`. Reviewer tool exit 0: words [1, 0x1200001, 1, 1], reset D = fresh D (hash `1fa8b23e042da383`) |
| Regression test: -1 -> 0 -> -1 and -1 -> 2 -> -1 on one instance, bitwise rows/columns | `smoke_UsoExtDefaultPreferenceRestoresSetProblemMode` (3 handle/descriptor pairs x 2 overrides x tuning file on/off; mode, key, D) and `smoke_UsoExtGroupedDefaultPreferenceRestoresEachMember` | Fail unfixed (50 failures), pass fixed; suites 155/0, 66/0 (notes §5.9) |
| 24 wrong launch counts in the g=4/8/16 replay (9 -> 6) | Whole-frame parser; split, config, packed word and workspace checked per arm | `2cf0c830ec8`; `--check` 12/12 equal bytes, 6 launches each |
| Gate reporter accepts a lost whole cell (exit 0, 10/10) | `--expect-cells`/`--expect-arms` required; a frame mismatch exits 2 and writes nothing; an incomplete triple exits 1 | `d9ad0ab3d21`; mutation check 13/13; four published summaries byte-identical |
| [-> uso-fp8-r2] `uso_predictor.py`: col0 format; gate every repeat (12 corruptions passed) | Both formats parse; each log is validated before scoring (syntax, one SUMMARY matching the file name, extents, declared `--reps` per solution, SUMMARY vs first repeats); every repeat is scored | `1127052eb8c`; self-test 28/28; reviewer checker 0 failed (13 at `e11426ea53a`); legacy numbers unchanged |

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
| PROMPT.md committed in bc22ec7b5f4 | Untracked since bc7b4815f29; closed by the orchestrator (no history rewrite) | `bc7b4815f29` |

## Next
- Nothing open for this round.
- For uso-fp8-r2: use `tools/uso_predictor.py` from `1127052eb8c` or later, and pass `--reps N` for logs run with `--repeat N`. The default of 1 matches the harness default.

## Blockers
- None.

## Last-updated
2026-12-16T04:31:31-08:00

Summary:
Phase DONE (correction round 2): C++ preference-reset bug fixed in the library (6cc68261afc); -1 restores setProblem's mode and tuning key, per grouped member.
New same-instance tests fail unfixed (50 failures) and pass fixed (12/12 discriminate); suites 155/0 and 66/0; reviewer codex_review_preference.py exits 0.
Tools: replay launch counts 9 -> 6 with per-arm checks; gate rejects a lost cell (exit 2); scorer validates every repeat (reviewer checker 0 failed).
Round-1 deliverables unchanged: uso=2 column mode gated bitwise, parity tables, option B (notes/uso-column-mode.md).
Merged origin/polymorphic-tensile 0327e72904d; finalize-history: tip fb387ceb802 contains_old_base=no host_hits_in_history=0.
