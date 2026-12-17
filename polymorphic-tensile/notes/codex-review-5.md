# Can a graph predict a recovery without seeing the answer?

Review of `pt/graph-reuse` and `pt/codex-handoff`. Numbers continue
`notes/codex-review-4.md:R68–69`. Paths relative to `polymorphic-tensile/`
unless they start with `projects/`; `T/` = `projects/hipblaslt/tensilelite/`.
**V** repository fact, **R** independent CPU check of committed data,
**D** inference, **P** predeclared check, **H** hypothesis. A negative
result is acceptable. This is a review, not a product patch or a merge gate.

**Final verdict and replay guide: R126.** R81 extended the scope to the
Origami backend. Earlier findings are chronological; the later checks
describe which fixes and limitations survived to the four final tips.

## Review contract [P] — 2026-12-16

Base `db6dd744142`, including `orchestration/specs/{graph-reuse,codex-handoff,codex-review-5}.md`
and `notes/decisions.md`. Initial graph publication `584fc066983` is status
only. No handoff audit branch yet. The prior verdict is **guarded check on
the same incumbent only**, not automatic enablement. No reviewer timing,
GPU work, parameter search, substitution or refit.

* Trace the graph edit, regimes, ID list including rejected attempts, priors,
  fit, forecasts and scorer by Git ancestry and exact blobs. Verify identity
  and source pins on the shared branch. Existing outcomes remain retrospective
  even with a new freeze; distinguish seeing a result from fitting on it.
  Check disjointness against E by both declared kernel keys, physical
  problem and where available library-specific UID/index. Keep unknowns
  separate. Check that M4 is a test, not a source of constants.
* Check positive controls and corrupt copies in scratch storage. Missing or
  mismatched identity, path, invalid validation, partial repetitions,
  duplicate, malformed and nonfinite records must not be admitted. Require
  bitwise evidence on the promised axis at that launch. Keep direct pairs
  separate from ratios over different passes, different libraries, A/A
  variation, and derived estimates. Apply `projects/hipblaslt/harness/PROFILING.md`
  to the evidence, not to this CPU-only review.
* Replay the registered rank, signs, coverage, gates, magnitude errors and
  confidence intervals (CIs). Independent control: ratio = edited/reference
  latency, positive delta = slower. Compare median absolute natural-log
  error against predicting ratio one; take the median within physical
  problem first, then across problems. For model minus zero, resample whole
  paired problems with replacement, sorted keys, NumPy default_rng(5105),
  10,000 draws, linear 2.5/97.5 percentiles. Also inspect family, anchor,
  abstention and activated-only slices, ties and concentration on individual
  kernels. A constant has undefined Spearman correlation. No control can
  replace a failed primary. Success needs the stated M4 signs **and** the
  registered error interval below zero; accuracy is not performance parity.
* For recovery, distinguish a structural proposal from matching a table.
  Check a held-out pattern, its adapters, aliases, labels, evidence and
  derived answer fields are not inputs. Count matching **action and
  parameters**, requirements met, rank, ties, price and misses. Check
  native and catalogue inventories, controls and viewer against both tips.
* For patches, compare each commit with the exact product prerequisite,
  test behavior and guard boundaries, not just final paths. Check source
  equivalence to evaluated code, build/test instructions, costs, noise,
  non-goals and confidentiality including messages. Local checks cannot
  establish shared CI or undisclosed activity. Use the component testing
  expectations (`projects/hipblaslt/TESTING.md:1187`, `T/TESTING.md:535`).

## R70 — handoff: clean bases, not just clean last commits [resolved R77]

**V/R.** The four initial series all add `handoff/*.md` on research
parents (also see `db6dd744142:handoff/{col-band-cap,col-transpose,uso2-start-count,feature-enable-p3-cell38-dtv-swizzle}.md`
opening sections). Product-only patches from `git diff <parent> <tip> -- projects/hipblaslt`
checked via `git read-tree <target>` and `git apply --cached --check` with
a temporary index. Historical tip names here are observations **before**
the requested branch cleanup, not data pins.

| pt/handoff- suffix | initial tip / parent | applies to product `9adc6cf7502` | applies on USO2 + reset `6cc68261afc` |
|---|---|---|---|
| cell38-dtv-swizzle | 387f4c285c2 / 2ee83fea517 | yes | yes |
| uso2-start-count | 423a131c1c6 / 2ee83fea517 | no | yes |
| col-band-cap | 6a55be3ebd7 / 565a7044fb6 | no | yes |
| col-transpose | d0e4e4e1ab5 / 5c170e12a33 | **text only** | yes |

**D.** Textual application is insufficient. Transpose calls
`T/src/ContractionSolution.cpp:useShortColumnStagger` →
`uniformSummationOrderColumnsOnly()`. `9adc6cf7502:T/include/Tensile/ContractionProblem.hpp:189`
rejects 2 and lacks that method; `6cc68261afc` there accepts it and
defines the method at line 209. Its intended *control* includes E1g,
not just a header change (`handoff/col-transpose.md:3`). Keep cell38
independent. Declare the clean USO2 and reset dependencies and the
alternative cap vs start-count order. Keep notes off product branches,
verify each series including prerequisites, name runnable tests, and
update consumers of any replaced tips without relying on unreachable
hashes. This is a baseline correction, not a claim about work in progress.

## R71 — graph: leave out the answer, not one filename [scope accepted R117]

**V.** `db6dd744142:graph/schema-v2.md:309,382` distinguishes native
patterns and catalogue records. Of 15 files under `graph/patterns/`,
ten use `polymorphic-tensile/graph-v2-pattern/1`. The native
`graph-core-{col-band-cap,uso2-keep-start-count,streamk-ws}.json` have
counterparts `col-band-cap.json`, `uso2-keep-start-count.json`,
`feature-enable-p3-ws-enable.json`. The start-count catalogue ID is
not its filename. `notes/graph-core.md:9` also documents two different
rules producing the **same word** on overlapping inputs. Transpose and
cell38 start as catalogue-only. `graph/schema-v2.md:360` distinguishes
removing StaggerU from adding USO1.

**P.** Freeze the inventory and truth keys separately from candidate
generation. Hold out all representations of an answer or demonstrate
the proposer cannot read any of them. Include a no-pattern/poison
control, count every record including unpriced correctness cases and
forbidden baselines as explicit dispositions, and reconcile any adapters
added concurrently. Distinguish recovery of a known edit primitive from
discovery of a new rule. No double credit for equivalent settings or
partial hits on a node name. Preserve the trigger, the cost and the axis.

## R72 — handoff: distinguish tested default words from the cap predicate [accepted R82]

**V/D.** `de3ada37302:sessions/codex-handoff/STATUS.md:Next` has the
right dependency plan for R70. One scope trap before declaring coverage.
Start at the positive case in the original cap's
`T/tests/ContractionSolutionCoverage_test.cpp:1618,1670`, on which the
packed value is `0x02020001`. Change only
`problem.setParams().setGSUC(true)` or `setGSUWGMRR(true)` (public host
parameter setters `T/include/Tensile/ContractionProblem.hpp:64,74`).
`T/src/ContractionSolution.cpp:useTwoTileColumnBand` (original cap lines
1612–1657) does not inspect either bit. It still selects two. Version 3
packs these flags at bits 15 and 14 (`calculateInternalArgs:2112,2134`),
giving `0x02028001` or `0x02024001` by substitution. Also, the predicate
checks the second strides of A/B/D, not first strides or C. Contrast
transpose's `useShortColumnStagger`. This is a host-level counterexample
to *default-only filtering*, **not** evidence of an exposed frontend
path, a bitwise failure or a latency difference at GSU 1.

**Correction.** Do not infer that everything outside the measured packet
falls back. Either tighten and test the guard or explicitly accept this
limit in the handoff and graph. Record what is not checked. No change to
the three measured cases, no recommendation to broaden eligibility.

## R73 — handoff and reviewer: preserve evidence through branch replacement [resolved R82]

**R.** `tools/codex_review_series5.py --original` checks the original
R70 object IDs and all four handoff note hashes. Each note has a
byte-identical, reachable copy at `db6dd744142:handoff/`. Initial net
product changes vs the fork (including prerequisites): swizzle 27 paths,
cap 24, E1g 24, transpose 29. Zero differences vs the expected blobs,
including inherited changes. No marker hits in 5/3/9/4 new blobs or
messages and paths respectively (`tools/codex_review_pub4.py:history`).
The ordinary strict command correctly rejects the original product
histories for non-product files. `--original` is a historical diagnostic
only. The strict command does **not** need the old tips.

**V/D.** Replacing the refs will invalidate some former checks by design:
`tools/codex_review_struct_limits4.py:91,102` requires the original
cap/E1g ancestors at the current product refs. `tools/codex_review_pub4.py:166`
uses those origins too. Keep those tools, not a fake passing ancestry
check. For reproduction use the shared note copies, verify the *new*
product ancestry independently, and cite the replacement tips in the
live index and **generator** (`tools/graph_core_patterns.py:189,227,261,296`),
not only generated JSON. Keep any original hashes explicitly historical.
The strict series replay checks the root, every parent and changed path,
the USO2 + reset tree, the E1g dependency, published file modes and blob
IDs. A changed source or test needs separate examination; text equality
is a transfer condition, not proof of a matching runtime library.

## R74 — graph: E cannot test split K-dependence [accepted R89, S7.1]

**R.** `tools/codex_review_frame5.py 584fc066983` reconstructs E with
`tools/codex_review_holdout4.py:holdout` and replays edits via
`db6dd744142:tools/graph_core.py:apply_edit,mechanism_state`. The data
are `graph/measurements.csv`, `graph/eval/graph-mag2-split.csv`,
`data/graph_mag2_m4_set_gfx1201.csv:2–4`, `graph/codex-struct/panel.json:cases`.

* Every one of the **253** gfx1201 E rows has *modeled* g=1 both before
  and after. This is not a statement about an unlogged launch. The
  other 52 are Stream-K/stealing, not tests of this split term. All 12
  `option_b` split rows are on 10613, already matched by retained camping
  ID. A new term only for g>1 cannot change those 253 forecasts. Do not
  interpret better pooled error or a zero change as testing that term.
* STRUCT has 25 non-design cases on disjoint keys and problems (seven
  cap, seven full, 11 under including its original ID). **Not** all 30
  entries are ID candidates. D1–3 overlap E and the M4 kernel. D4–5
  are design examples too. Three M4 problems on 10555 already have 36
  rows in E: 8 removal, 17 column, 6 ring, 5 cap. Do not treat the M4
  test as three additional independent kernels or pool it with E.
* E has 305 rows, 145 problems. 33 problems also occur among rows excluded
  by kernel; 209 indices numeric, 87 missing, nine other. Retain the old
  scope warning. A frozen retrospective benchmark is not a new validated
  launch panel. `tools/codex_review_holdout4.py db6dd744142 --faults`
  kept the original decision on six damaged inputs (refusal or no effect).

**Correction.** Freeze a **separate** non-ID split test if available,
with disjoint keys, fixed g and control, or report D2 unsupported on E.
Do not use a design example for ID or a fitted sample as corroboration.
Keep E unchanged. Show the changed-row count and split-edge cut.

**R.** R68 replay controls, no new prices. `tools/codex_review_escore4.py
387bb31a581 --anchors` reproduces 1,220 prices and the unresolved anchored
vs structural gap [−.001024,+.001884]. `tools/codex_review_cap_score4.py
387bb31a581` confirms four repeats per M4 pin, one-sided C4 only, not
equivalence on all three. `tools/codex_review_struct_score4.py 069bcc8985a
--controls --p3 --cut --exact` confirms all six adverse cap signs and that
cutting fill removes the resolved pooled P3 win. Use the named publication
commits on the shared branch. The `--full-history -m` check in
`tools/codex_review_id4.py:timeline` refuses the integrated `db6dd744142`
for the first two commands: a merge also lists the additions. No blob
change in the M4 inputs, split, P3 constants or E forecasts
(`git diff 387bb31a581 db6dd744142 -- graph/graph-mag2-p3-constants.json graph/eval/graph-mag2* graph/edits/graph-mag2* data/graph_mag2*`).

## R75 — handoff: swizzle is a correctness fix [verified]

**V/R.** `fc95dd42e7c:sessions/codex-handoff/STATUS.md:Done` accepts R72
as a limitation and addresses the old-ref warning. Recheck the actual
notes and generator at completion. `tools/codex_review_series5.py:inspect_chain,blobs`
verifies `9adc6cf7502` → `f0345c9ecef` → `ee0657f88a4`, exactly four
regular product blobs equal to `db6dd744142`. No new history flags.
`T/tensilelite/Components/GSU.py:GSUOff.graIncrements` and
`Components/StreamK.py:StreamK._preShuffleRows` change the K advance and
start. `T/tensilelite/Tests/unit/characterization/_codegen/test_r7_gsu_reduce_char.py:TestGSUOffGraIncrementsSwizzlePath`
and `test_r9_preshuffled_char.py:test_r9_stream_k_start_offset_scales_classic_swizzle_by_mi_rows`
exercise the multiplier; a return to one fails both tests. No production
edit or test waiver by reviewer. A/B operand tests do not establish
device behavior on B, MI32 or every affected architecture.

**V.** `fc95dd42e7c:handoff/feature-enable-p3-cell38-dtv-swizzle.md:21–42`
correctly distinguishes norms from bits. `db6dd744142:data/feature_enable_p3_measured_gfx942.csv:33–35`
has three distinct edited UIDs, pass/pass, norm .00019338 on each side,
272.654 µs incumbent vs 277.252/273.169/273.707, all keep incumbent.
No valid pre-fix performance denominator. The earlier K sweep relies on
archived evidence (`notes/codex-review-2.md:2276`), not raw logs in git.
The 53 CPU passes and five unpatched failures are the handoff author's
report, not a new reviewer run or evidence of shared CI.

## R76 — handoff: seven favorable point checks are not seven equivalences [resolved R80]

**R.** `tools/codex_review_transfer5.py fc95dd42e7c` runs without local
builds or private logs. `check` compares historical inputs to their
integrated copies at `db6dd744142`; data paths below use that pin.
`e1` checks `908e3dc289a:graph/edits/uso-col-parity-e1-keep-start-count.json:predicted.cells`
and the six **additional** exact-ratio annotations at `46c50f5723a`.
It does not backdate the annotations. Join the AB gate by cell, **not**
row number: the fifth lines already differ. `data/uso_col_parity_ab_summary_gfx1201.csv:2–11`
reports gate digests, not raw per-launch bytes. Its earlier AB timings
are not the in-process results. Neither table can independently certify
the UID of every run; require that in the fresh correctness receipt.

**R/D.** `data/uso_col_parity_inproc_runs_gfx1201.csv:2–181` →
`tools/codex_review_inproc.py:reduce_runs` matches every reported central
statistic within .0011 (source runs rounded to three decimals).
`data/uso_col_parity_inproc_{summary,intervals}_gfx1201.csv:2–11`: ten
cells, nine processes per library, 15 rounds each. Three unchanged
words, seven changed. The changed-set geometric mean vs StaggerU-on
moves from +2.720% to −.521%. E1/COL is a 9×9 cross-library median,
**not** 81 independent or time-matched comparisons.

| E1/on on the seven changed inputs | at the point | whole process interval |
|---|---:|---:|
| no slower than +tolerance | 7 | 5 |
| inside ±tolerance | 4 | 2 |

**Correction.** Preserve the original four `HELD` labels for E1/off,
not a new pass definition. Label 7/7 as one-sided **point** only. Ranks
2–8 of 9 (nominal 96.09% assuming independent processes) have three
strictly faster, two strictly slower, two crossing zero. In particular,
the upper ends +.670% (bf8/bf8) and +.743% (f8/bf8) exceed +.665% and
+.595%. These are checks against reported tolerances, not confidence
intervals for the tolerance or multiplicity-adjusted decisions. The
unchanged 10132 at N8192 remains +5.62%. Do not pool away this loss.

**R.** `tools/codex_review_transfer5.py:cap,transpose,cell38`:

* `data/codex_col_square_gfx1201_controls.json:cells` has 24 mirrored
  blocks per input, grouped into **three** acquisitions. Physical C here
  denotes F. The cap/on medians in order M=14336,8192,28672 are
  −1.480/−1.297/+.034%; null SD .956/.703/.862 pp. At 28672 the
  acquisition medians are −1.042/+.098/+.236%, so do not call 24 blocks
  24 independent device sessions. Nine eligible host probes match the
  fixed-argument packet and gate digests (`data/codex_col_band_host_cap.json:2–25`);
  q512 is an unqualified control. Keep R74's direct M4 F/C separate.
* `data/codex_col_transpose_gfx1201.json:cells` →
  `data/codex_col_transpose_{gates,summary,sensitivity}.csv`: 26 gate
  arms, 160 distinct acquisitions; all 46 contrasts and 34 non-alias
  sensitivity rows reconcile. Independently verified geometry, index,
  UID, packet and integer checks, three fills × three repeats, comparison
  to the earlier square controls (`data/codex_col_square_gfx1201.json:cells`),
  completion and slot order through `tools/codex_review_transpose_log.py:gate`
  and `tools/codex_review_transpose_time.py:acquire,summarize`. 10132
  patch/on +.562% [+.308,+.786] vs ±.479 pp, even though patch/E1g
  −5.061% [−5.245,−4.837]. The interval **fails containment**; it does
  not establish a loss beyond the floor. No enable.
* R75 means give +1.686/+.189/+.386% vs guard floors 2.39/2.39/2.82%.
  Check fractions vs percent in adapters. This replays summary arithmetic,
  not pre-fix validations or reassembly. No cross-platform generalization.

## R77 — product history passes; a default argument is not an ABI shim [IMPORTANT]

**V/R.** R70 **resolved** on the following fork tips. Unqualified
`tools/codex_review_series5.py` passes, including the separate implementation
and test commits below, linear parents, every intermediate path, whitespace,
history checks and identical final product blobs vs R73. The common stack
at `3d1da8200b1` matches the entire `projects/hipblaslt` tree at
`6cc68261afc`. No retired commit required. No inference of CI success.

| Increment | Parent | Implementation | Tests | Net files vs product |
|---|---|---|---|---:|
| cell38 | `9adc6cf7502` | `f0345c9ecef` | `ee0657f88a4` | 4 |
| USO2 | `9adc6cf7502` | `750d09174d6` | `0aabd58851b` | prerequisite |
| reset | `0aabd58851b` | `054fadc91aa` | `3d1da8200b1` | 23 |
| cap | `3d1da8200b1` | `559a01d9c0f` | `9640a3857e1` | 24 |
| E1g | `3d1da8200b1` | `3deb1b496cd` | `5ecc792883c` | 24 |
| transpose | `5ecc792883c` | `4eff4d457b9` | `f64e8be3839` | 25 |

**V/D.** Keep the warning in `db6dd744142:handoff/uso2-start-count.md:146`
and carry it over to **transpose**, not cap. Relative to `3d1da8200b1`,
`5ecc792883c:T/include/Tensile/ContractionSolution.hpp:523,1218`
replaces the four-argument exported `calculateAutoStaggerU` with a
five-argument method. `T/src/ContractionSolution.cpp:1611,1808` defines
only the new signature and uses `false` for grouped. The default `true`
helps recompiled direct calls, not a binary expecting the former symbol.
The shared host build still uses `rocm_set_soversion(... "1.0")`
(`T/CMakeLists.txt:43,141,151,244`). No claim that the public C API
lost a symbol. **Correction:** document rebuilding C++ consumers of that
method (or preserve the old overload and verify it before adoption).
Zero new device instructions do not mean zero host cost.

**V.** Test scope matters. At the table pins, in
`projects/hipblaslt/clients/tests/src/`, `row_uniformity_gtest.cpp:UsoColumnOnlyKeepsTheShippedStartCount,UsoGroupedColumnStaggerIgnoresMemberOrder`
test host triples, not D bytes. `grouped_matmul_gtest.cpp:2708,2884`
distinguishes the single-device preference reset with output copies
(can skip without a solution) from per-member **state** restoration;
`tuning_store_test.cpp:277` exercises serialization of 2. At the transpose
tip `T/src/ContractionSolution.cpp:2545` applies the two edits in
`generateSingleCall` under `useUniversalArgs`, not in the generic stagger
helper. `T/tests/ContractionSolutionCoverage_test.cpp:1212` compares the
packed words. Do not present a helper-only check, a skip or a grouped
state check as new device equivalence. R73/R76 still require current
notes, graph and receipts.

## R78 — graph: distinguish template retrieval, settings and word aliases [accepted R117]

**R.** `tools/codex_review_menu5.py 584fc066983 9f63c601e59` checks
both inventories against `db6dd744142`. In `graph/graph-v2.json:edges`
eight edges already carry `proposal.ops`. Seven of the ten native
`graph/patterns/graph-core-*.json:compensation.edit` strings match an
edge **verbatim**, including the inadmissible substitution. Six of eight
potentially priced performance templates match (all except cap and E1g).
This is menu coverage before checking a trigger, requirement, contract,
regime, price or rank. Removing JSON cannot undo that prior knowledge:
`tools/graph_core.py:candidate_compensations` reads the proposal templates.
Existing edges are legitimate for a graph lookup, but not evidence of
discovering an unseen compensation. Separate those claims. Show results
with the answer-bearing templates cut, or mark any untested discovery
claim unsupported. Keep generic primitives and their costs separate from
instructions recommending one for the trigger.

**R/D.** A real alias trap for R71. `data/codex_col_transpose_gates.csv:26–27`
P and V on UID 366143595750346751 both have `01200001`, identical D
digests in all three fills and pass the column check. Only P has second
word `08010001`; V has `08010008`. On that geometry (`graph/measurements.csv:mid=m6efb93ad76`),
`tools/codex_review_menu5.py:alias` reproduces identical
`tools/graph_core.py:final_action` keys under WGM 1 and 8 at shift 1;
the shift-2 control differs. WGM isn't in the key. The two settings
are **not** equivalent launch packets or demonstrated equal in latency.
Do not use this key alone to credit transpose: check both fields, or
keep it an explicit unpriced miss. This counterexample is to a potential
scoring rule, not a claim that a published phase-four score used it.

## R79 — handoff: malformed ABI layouts pass the raw log reader [IMPORTANT, resolved]

**V/R.** `fc95dd42e7c:graph/edits/codex-handoff-qualification.json:predicted_delta`
precedes `9f63c601e59:data/codex_handoff_columns_gfx1201.csv:2–31`
in Git (20:06:01 → 20:16:51 PST, Dec 16); the plan is unchanged.
This establishes publication order, not the execution clock. The latter
commit also adds the `memcmp` loop in `bench/gfx1201/uso_r2_gate_harness.cpp:583`
and the reader, not a new speed result. `tools/codex_review_receipts5.py:inspect`
confirms the digest and all 30 rows, including grid, historical word and
full-D hash by cell, UID converted to base 62, symbol **prefix** vs
`db6dd744142:tools/codex_review_e1raw.py:PANEL`, `gate128` resolved to
10475. Native `tools/handoff_{series,columns}.py` pass and
`tools/test_handoff.py` 4/4 pass. No independent replay of private raw
logs or binary hashes. Single/grouped test counts are reported in
`9f63c601e59:notes/handoff-verification.md:109`, not device results I ran.

**R.** `tools/codex_review_receipts5.py 9f63c601e59 --witness`.
Synthetic **parser** fixture: the `ff512` E packet at
`db6dd744142:data/codex_col_transpose_gfx1201.json:cells.ff512.gate.probes.E.lines`
with its own names and loaded paths, repeated with the new receipt
trailers; `log_rows` first three plus 27 committed rows through `verify`.
Clean control passes. Eleven of thirteen corruptions rejected (including
UID, index, path, validation, repeats). Two accepted in the first packet:

* Change the last 8-byte `[200..207] batchOffsetB` to `[200..200]` with
  one zero byte. **201 instead of 208 bytes.**
* Keep 208 bytes but make `gemm_count` three bytes and `internalArgs`
  five, preserving both printed integers. The word starts at byte 3.

**Correction.** `9f63c601e59:tools/handoff_columns.py:check_layout`
checks contiguity, names and selected values, and
`tools/uso_col_parity.py:_packet` checks bytes against **self-declared**
widths. Bind each name to its ABI offset and width, including the
variant with no ESM field. Check the end and add negative tests for
both faults. Re-run without `--witness` to require zero acceptances.
This is not evidence that actual submitted packets were corrupted.

**R, resolution.** `13aa4eeb6f3:tools/handoff_columns.py:check_layout`
now binds each extent to the expected 4/8-byte field, and the total to
208 or 204 bytes. `tools/codex_review_receipts5.py 13aa4eeb6f3` accepts
the positive control and the unchanged 30 rows, rejects **13/13** faults.
`tools/test_handoff.py` now 5/5, including both shapes of the ABI in
`test_packet_abi_with_and_without_esm`; native receipt and series checks
also pass. No change to measured values.

## R80 — handoff: the updated notes separate the controls [verified]

**V/R.** At `11496675920`, `handoff/col-band-cap.md:13–23` accepts
R72, including both actual bit positions' consequences; check graph
copy at completion. `handoff/uso2-start-count.md:32–67`,
`handoff/col-band-cap.md:25–71`, `handoff/col-transpose.md:7–11,26–63`,
`notes/handoff-verification.md:50–65,109–138` address R76 and R77,
including the two inherited C++ ABI cases and the V/P distinction in
R78. R73 is acknowledged at `notes/handoff-verification.md:14–20`;
updated pattern bindings still pending. R79 is separate from those
numbers. Offline replays below use `db6dd744142` inputs, unchanged at
this publication. They do not certify access to private archives.

* `handoff/column-mode.md:30–44` matches
  `bench/gfx1201/results/uso_col_gate_{pin,heur}_summary_gfx1201.csv:2–193,2–97`:
  `arm=col`, three repeats, `uniform_all_reps` on columns 24/24 and
  16/16, rows 1/24 and 1/16. Hash checks only. For
  `bench/gfx1201/results/uso_col_ab_heur_summary_gfx1201.csv:2–65`,
  geometric mean of `1+col_mean_pct/100` minus one over **repeat-cells**
  gives +.7466% (strict 39 rows, 14 cells) and +1.6408% (slot 64, 16).
  Sample SD of nonempty `null_pct` 4.6039/7.7479 pp, n=39/**57**.
  Neither estimator is an equally weighted comparison over problems.
  `notes/uso-column-mode.md:369–378` reports identical launch words on
  that heuristic panel, not evidence for changing the driver elsewhere.
* `python3 -B tools/col_ring/hostcheck.py` and with `COL_PANEL=square`
  pass all nine unqualified and nine eligible calls respectively
  (`data/codex_col_band_host_{unchanged,cap}.json:2–25`). Only six are
  C/columns. `tools/col_ring/test_evidence.py` 8/8,
  `tools/col_transpose/test_checks.py` 7/7. All four CPU commands at
  `handoff/two-axis-recoveries.md:55` pass, including the 17 archive
  rejections and the separate external fill score. Panel and strip are
  prototype evidence **without** product branches; split is a launch
  control. Not additional shippable fixes.
* `tools/test_fe_guard.py` 14/14; `tools/codex_review_p3records.py db6dd744142`
  reconciles `data/feature_enable_p3_measured_{gfx942,gfx950}.csv:2–41,2–31`:
  69 measured arms, six static picks, S/Q **zero** production wins,
  16 means inside floor, six losses, one unresolved. Four of the 16
  have a different metric outside. The isolated grid-cap fingerprint
  at 14/15/16 is −15.94/−31.58/−.11%, not three production wins
  (`data/feature_enable_p3_fingerprint_measured.csv:2–4`,
  `handoff/feature-enable-p3-work-stealing.md:52–105`). Do not assign
  static wins to stealing or include a missing cell as a pass.

## R81 — scope change, 2026-12-16 20:25 PST [P]

Steering acknowledged. Shared base `e10dc962140` in published merge
`8b408b458dc` (the pre-push pull linearized the first local merge).
`orchestration/specs/graph-origami.md:Scope and roles`,
`orchestration/specs/codex-origami{,-ext}.md` and
`notes/decisions.md:2026-12-16 20:22–20:25` supersede reference-only
Origami. `pt/graph-reuse` now steers, not the implementing branch. Keep
the handoff review. R71/R78 are controls on any **new** proposal claim,
not a demand for a structural redesign or an abandoned test. R74 remains
a constraint on the new evaluation. No new backend or extension tip was
available when registering this review.

**Scope of the check** (`graph/edits/codex-review-5-origami.json`).
Stock model first. Change **only the weights** of performance and
substitution edges. For the same incumbent, verify edit closure before
mapping, before/after parameters, time units and denominators. No
selection, internal reoptimization, defaults masquerading as measured
configurations, substitution or outcome-dependent eligibility. A missing
mechanism is not a measured zero. Preserve unsupported, projected, gated,
zero-price and genuinely changed cases separately, including by family.
Compare all models on common support and report the size lost. Check
that cutting an extension restores stock. Require versioned source,
frozen predictions, executable model and mapping **before** scoring;
earlier measurements remain retrospective. Do not credit an updated
design after seeing results as the initial test.

**Leakage and metrics.** Apply the opening contract to stock, switched
extensions and the previous graph, alongside each registered metric.
Inspect whole-kernel keys, aliases, pre-exposed design data, contributors
to constants including rejected attempts, and leave-one-case-study-out
coverage. Predicted or measured ratios require positive finite times.
For the reviewer sign check: use only measured `abs(delta_pct) > floor_pp`
with a valid per-case floor, score predicted ties as not correct, show
abstention separately, and cluster by physical problem. Do not infer
magnitude resolution from direction alone. A pooled rank, large family
contrast or one dependent block per arm does not establish generalization.

**Mechanism evidence.** For each extension require frozen quantities,
independent sources (public specifications or disjoint microbenchmarks),
per-architecture counter semantics, units and aggregation, matched
UID/index/dispatch/shape/launch counts and complete validation. Keep
ratios of sums distinct from means of rates. Require numerator and
denominator, normalization, exposure and uncertainty; distinguish an
unsupported event or failed profiler from zero or agreement. A timing or
an unrelated archived run is not a counter check. Review is CPU only.

## R82 — handoff: current refs and qualifications survive regeneration [verified]

**R/V.** `tools/codex_review_menu5.py 584fc066983 a9b5b44202f`:
all 15 old IDs retained plus two native adapters (cell38, transpose).
Now 12 native, five legacy, still eight potentially priced. No active
old-tip matches in `graph/patterns/`, `handoff/` or
`tools/graph_core_patterns.py:PATTERNS`. R72 is accepted explicitly at
`a9b5b44202f:graph/patterns/graph-core-col-band-cap.json:104–106,184`
and in `graph/patterns/col-band-cap.json:247`. R73 resolved: the current
generators and `4d9f5ca64a9:notes/handoff-index.md:9–36` point to the
product-only stack and separate branchless prototypes. The continuation
at `52229816494` changes only verification notes and status. The data
pins, old paired observations and graph structure are not new evidence.

**R.** From an isolated `git archive a9b5b44202f` of the project:
`tools/test_handoff.py` 9/9 including `PatternChecks` regeneration,
historical joins and branch links; `tools/graph_core.py check` passes;
`tools/graph_viz/test_graph_viz.py` 21/21 with resource warnings.
`tools/graph_viz/generate.py -o <scratch>.html` emitted 1,027 replays.
`tools/graph_viz/check_browser.py <scratch>.html` (offline, GPU disabled)
sees 17 core records, no browser error or outside request. `graph/schema-v2.md:382`
correctly treats qualification as supplemental, **not** a new training
row, score or substitution. `tools/codex_review_pub4.py:history` found
no new marker in the product-review publication. No outstanding handoff
correction. Dated R74/R78/R81 guidance sent to steering and main; R70–80
dispositions sent to handoff. No release or deployment decision implied.

## R83 — stock: a finite number does not imply a valid launch [P/V]

`O/` = `shared/origami/` at `e10dc962140`. In estimation mode,
`O/src/origami/gemm.cpp:3401–3436` returns **max double** on invalid,
heuristic-refused or infeasible inputs. Positive and finite is not
enough: max/max is 1. `O/include/origami/types.hpp:config_t` defaults
to `stream_k=5`, not grid. `gemm.cpp:598–683` starts with one WG per
tile on ordinary non-cluster DP; assigning `tensile().global_split_u`
alone does not set `num_wgs` (compare the simulation path at `:3539`).
On SK, it can internally choose reduction and grid via
`O/src/origami/streamk.cpp:149,535` and snap an order-constrained grid.
This is not itself **kernel** selection. It can still model the wrong
launch. Inspect the context actually used, including the WGM calculated
at `gemm.cpp:169,391` and fixed mapping branch at `:380`.

**P.** `tools/codex_review_stock5.py STOCK_BUILD` calls the analytical
API directly, no rank APIs, device properties, measurements or evaluation
rows. Synthetic gfx942 fixture (not hardware calibration), FP16 TN
2048×1152×4480, MT128×128 DU32, single cluster, DP. Expect 16×9=144
modeled workgroups and split 1; changing **only** explicit GSU 1→4,
WGM 8→1, or the USO boolean should each change predicted cycles by
**zero** in stock. This is model blindness, not a performance prediction
for a real four-way split. Invalid occupancy 0 should return the finite
refusal sentinel (`O/include/origami/types.hpp:754`). Build clean
`shared/origami` with `cmake -S shared/origami -B "$build" -G Ninja
-DCMAKE_BUILD_TYPE=Release -DCMAKE_PREFIX_PATH=/opt/rocm
-DCMAKE_CXX_COMPILER=/opt/rocm/bin/amdclang++ -DORIGAMI_ENABLE_FETCH=OFF
-DORIGAMI_ENABLE_OLC=OFF -DGPU_TARGETS=gfx1201 -DAMDGPU_TARGETS=gfx1201`
then `cmake --build "$build" --target origami -j 3`. Do not use an old
installed library. These controls are not tests of an unpublished adapter.

**V.** `3ec5a93ff00:notes/graph-origami.md:1` registers separate E,
22 STRUCT tests, diagnostic M4, no winner selection, explicit rejection
and projected support, prior P3 and paired problem uncertainty. `98c2bec42ae:notes/codex-origami-ext.md:4–62`
distinguishes existing terms, proposed new observables and testable
limits. R74 protocol response accepted pending replay. R83 sent to both.
Handoff `3957e17864a` is DONE; no data change since R82.

**R, after `861d3c52fc8` freeze.** Direct C++ control above, stock tree
`91bfe996544b72b842a65f42cbd88fe2457da146`: DP base, GSU4, WGM1 and
USO all report 144 WGs, split 1, context WGM **3** and exactly
189441.61694117647 **model cycles**. All three deltas 0 as predicted.
Invalid occupancy returns finite max. Thus even a valid stock estimate
can represent neither requested WGM. Use this as a mapping regression
test, not an accuracy test, a benchmark or a latency equivalence claim.

## R84 — distinguish calibration from a hardware validation [P/V]

**V.** `c637941e54d:graph/edits/codex-origami-ext-phase.json:identification`
is a separate gfx1201 page reader, not a GEMM or calibration on E. Both
arms clear and check their own result (`tools/origami_ext/phase.cpp:42–54`).
`4f0a24a7ebe` corrects the host guard (32 WGPs rather than 64 CUs),
not `page_read` or its design. `sessions/codex-origami-ext/STATUS.md:Blockers`
reports rejection before timing. That is not a timing sample.

**D/P.** `phase.cpp:15–40,55–77`: 256 threads × 32 lines × 4 bytes per
WG. 32 and 256 MiB give 1,024 and 8,192 groups. At a common loop step
mask 31 covers all 32 offsets equally, mask 0 one offset. The normalized
concentration `C` thus goes 0→1 for this **lockstep, whole-grid**
histogram. It is not a measurement of concurrent service, cache hits,
HBM bytes, hashing or the selected channel. Every lane sums a permutation
of the same words; identical results alone cannot identify the mask.
Check binary/source and order evidence, not just the reductions.

**P.** For each size require the committed 9×4 slot order (outer spread
on even blocks, outer aligned on odd). Compare aligned mean / spread
mean minus one within each block; use the median, sample SD and median
absolute later/earlier spread ratio minus one. Apply the registered
threshold as a calibration rule, **not** significance. Report ranks 2–8
of 9 as sensitivity (nominal 96.09% only under independent continuous
block contrasts); inspect order strata. One run is not nine sessions.
Require a frozen, dimensionally consistent transfer from these two
probe sizes to predicted GEMM services before any scored use. Do not
infer an RDNA address map on CDNA or set missing counters to zero.

## R85 — extension: enforce phase slot syntax and binding [IMPORTANT, resolved]

**R.** `tools/codex_review_calibration5.py 76e4cc12c0f --witness`
after `c7ca578f89c`. Plan `c637941e54d`, corrected host `4f0a24a7ebe`,
submission `76e4cc12c0f`: source and slots hashes match; masks, sizes,
order and summaries agree. Binary and disassembly hashes are reported,
not independently rebuilt. `graph/origami/phase.txt:1–79` → R84:

| MiB | aligned vs spread % | SD / null pp | ranks 2–8 % | even / odd medians % |
|---|---:|---:|---:|---:|
| 32 | −10.585 | 20.300 / 10.530 | −36.522 to +7.809 | +5.585 / −34.104 |
| 256 | +1.954 | 3.487 / 3.694 | −2.339 to +6.029 | +5.864 / −.317 |

Neither passes. The order strata even disagree on direction. Keep
`graph/origami/constants-ext.json:address_phase` increments **excluded**,
not measured zeros. `ticket` independently recovers .458401133078125 µs
per 38-worker round as `median((mean(pop128)-mean(pop64))/64)` across
nine blocks from `e10dc962140:graph/codex-2/service.txt:1–103`. This is
a separate probe (`tools/codex_graph2_device/service.cpp:tickets`),
not the joint GEMM fit. The conversion at the reference clock is 25.333
cycles per ticket **if serialized**, not an observed queue latency on
both architectures. No evidence of calibration on E in these constants.

**R/D.** `76e4cc12c0f:tools/origami_ext/phase.py:reduce_slots`
accepts `3_4.450750798` and `34.45` in place of the first `34.450750798`;
neither can come from `phase.cpp:71`. Six other corruptions do fail.
It does not compare slots to the record digest. Doubling all 18
aligned 256 MiB slots, still formatted to nine decimals, returns
`admitted=1.0390758259` in the synthetic control. This is **not** a
change to the actual estimates. Enforce the producer grammar, bind the
published replay to `slots_sha256` and the source pin, test valid-shaped
tampering, and segregate any unbound exploratory parser. Verify no
extension consumes unverified constants.

**R, correction verified.** `6cdda2429cf:tools/origami_ext/phase.py:parse_time,reduce_slots`
enforces ASCII fixed-point producer syntax and checks the publication,
source and raw bytes. `tools/codex_review_calibration5.py 6cdda2429cf`:
unchanged admissions; 8/8 malformed events and all three changed inputs
(valid-looking event, source, publication) rejected. Target's
`tools/origami_ext/test_phase.py` 3/3. Sent clearance to extension.

## R86 — stock publication: 26 changes, only five on matching grids [verified]

**V.** Main chain: registration `3ec5a93ff00:notes/graph-origami.md:8` →
panel `c2e60383af6` → model `05f09ec9d01` → forecasts `11dcdbbaeb1` →
scores `e9856fc6182`. Stock freeze precedes the native extension commits
`f2cacf0d411`, `a7d64584811` by publication timestamps, **not** a cross-branch
ancestry claim. The calibration-only probe in R84–85 predates the stock
freeze, not a held-out GEMM run. All E/STRUCT/M4 outcomes pre-exist; this
is forecast-before-**scoring**, not prospective validation. No observed
change through the freeze to `O/`, `bindings/python/rocm-origami/`,
`tools/graph_core.py`, `graph/graph-v2.json` or `graph/measurements.csv`.

**R.** `tools/codex_review_freeze5.py 11dcdbbaeb1` checks both stock tree
IDs, nine recipe digests, 37 input digests (29 source logics), history,
panel/receipt binding, exclusion keys, endpoint math and support. The
46 local ID pins correctly exclude `m2-probe-only`: those five are
previously exposed E probes explicitly refused, not fitted observations
(`tools/graph_mag2_sets.py:214,300`; `graph/eval/graph-mag2-sets.json:rule`).
M4 and STRUCT design overlap remain as in R74. Empty training is not a
claim of globally unseen kernels. Pinned references ≠ proof of dispatch.

**R.** From a clean Git archive with the 29 logics, matching local
release, read-only Git revision access and a separate static build using
`tools/graph_origami/build.sh`, `tools/origami_eval.py panel --release <release>`
and `freeze` reproduced SHA-256
`628b3a706f1bf27a9aba6e528777a908310b744898949962fe1f5f88030343c1` and
`8890da127bf88916b287c74be14e7ff917a0bc881ed1b8a4d44401b3432abf2f`.
Local binary digest differs; replay checks the source trees and every
forecast byte, not bit-identical builds (`tools/graph_origami/freeze.py:55`).
With `GIT_DIR` and `GIT_WORK_TREE` pointing to this checkout and the isolated
build's `py` on `PYTHONPATH`, add `--native <archive>/polymorphic-tensile`
to the reviewer command: 330/330 reproduce in reverse, one kernel at a
time with eight Python selector APIs trapped, no row pool, outcome file
or prior score passed. This checks the stock call path, not every possible
future API. `pytest tools/graph_origami/test_backend.py`: 16/16.

| cohort | finite | identical inputs | exact ties | compatible grids | moving on compatible grids | strict |
|---|---:|---:|---:|---:|---:|---:|
| E | 204/305 | 72 | 178 | 127 | 5 | 0 |
| STRUCT | 22/22 | 6 | 22 | 6 | 0 | 0 |
| M4 | 3/3 | 3 | 3 | 3 | 0 | 0 |

**D.** Of 178 E ties, six are unchanged `env_map1` endpoints, 172 changed
graph coordinates with identical cost (`graph/origami/stock.json:rows`;
`tools/graph_origami/backend.py:181,227`). All 26 movers are Stream-K or
queue; 21 carry explicit grid qualifications. Of 101 E refusals, 87
unidentified, six synthetic, two substitutions (none priced) and six
stock max-double. No local ranking signal; do not sell 204 finite
projections as verified prices. The 49 auto-GSU references and queue
workers are excluded from grid matches; a strict discrepancy such as
XCC 0 vs 1 need not change actual addressing.

## R87 — extension: stride must reach the traffic edge [IMPORTANT, resolved]

`a7d64584811:O/src/origami/gemm_extensions.cpp:operand_t::access,trace_panels`
and `O/include/origami/heuristics.hpp:48`: the sector model uses the **first**
row's offset for all rows, although phase prediction advances the row stride.
Re-use R83's synthetic TN dense layout on one incumbent, set `reuse=true`,
256 MiB last level, no swizzle, panel gap or strip. With 144 tiles × 140
steps × 256 A+B rows × 64 B, predict 330,301,440 requested bytes. Add
eight half elements to LDA only: A row starts now cycle through offsets
0,16,32,48 in a 64-byte sector, so a per-row sector **sum** should rise
by (3/4)/2 = 37.5%, to 454,164,480. Predict the current code will instead
tie, because each A tile begins aligned. Also check refusal below K,
and equality of all-off to stock. This tests internal byte accounting,
not physical coalescing, DRAM transfer, applicability to the E pitches or
a claim that padding is beneficial. No device work or parameter search.

**R after `2244e34b86d`.** Build `a7d64584811` as in R86, changing
only `rev` in the isolated build script. With the runtime library on the
loader path, `tools/codex_review_stride5.py <build> --witness` reproduces
330,301,440 B for **both** pitches and a finite price for LDA=4472<K.
All-off agrees exactly with R83. Correct per-row accounting on both
operands (period `64/gcd(stride_bytes,64)` suffices on full panels) or
refuse/label the unsupported projection. Reject invalid pitch; test tails.
Preserve old forecasts and document any impacted support. Sent to both
targets. Neither a fit nor a measured penalty.

## R88 — extension: split-Y is not K-fast dispatch [IMPORTANT, resolved]

**V.** Nonpersistent ordinary DP: `T/src/ContractionSolution.cpp:2326,2417–2422`
expands **Y** by `g`. `T/tensilelite/KernelWriterAssembly.py:5055–5072`
applies GSU before WGM. For `y = floor(rank/m)` within a batch, with `m,n`
the tile counts before GSU, `T/tensilelite/Components/GSU.py:386–396`
computes `(unsplit_y,split) = divmod(y,g)` for RR0 and
`(split,unsplit_y) = divmod(y,n)` for RR1. WGM then permutes the **2D**
tile (`T/tensilelite/Components/WorkGroupMappingAlgos.py:414–436`).
`a7d64584811:O/src/origami/gemm_extensions.cpp:164–191` instead passes
`{parts,m,n,batch}` to `O/src/origami/gemm.cpp:wgm_to_grid:783–790`:
`split = mapped_rank % parts`, independent of RR. This is a difference
in the trace's assumed logical order, **not** proof of device issue order.

**R/D.** Filter `c2e60383af6:graph/origami/panel.json:rows` to STRUCT
non-cap and join `kernels[uid].size`: all 16 have `M > MT0`, WGM 8, XCC
1 and RR0; 13 request g2, three g8. K1s geometry (m=8, n=1) with g2:
rank 1 maps to `(m_index,n_index,split)=(1,0,0)` under X-fast indexing
but `(0,0,1)` in that estimator. Correct **DP** split decoding before
2D WGM or explicitly exclude/qualify incompatible traversal. Do not
replace persistent schedules by this formula. Check static and queue
separately; preserve any earlier freezes. Sent to main, extension and
steering.

**P.** Synthetic cold prefix only: MT128×64 DU32 FP16, g2 GSUC0, WGM8,
XCC1, zero stagger, dense, same cache domain with room, no bypass. Two
workers' first reads share B under the corrected Y split (2 A panels +
1 B = 20,480 B), not the K-fast split (2 A + 2 B = 24,576 B). Predicted
miss-byte delta −1/6, **no whole-run latency or counter claim**. Total
requested bytes are identical; an order-insensitive test cannot tell.

**R/V, R87–88 correction verified.** `75661cfe6f7:O/src/origami/gemm_extensions.cpp:89–96,129–136,165,209–212`
counts per-row sector offsets, validates pitch and applies `gsu_rank`
for ordinary DP, not Stream-K. `55644bc0ac3:O/tests/test_gemm_extensions.cpp:73,145`
includes the stride witness, tails and an order-sensitive 4×2×2 case.
`tools/codex_review_stride5.py <build> --revision 189b95f50bd` on an
independent build: LDA 4480→4488 now 330,301,440→454,164,480 B, 4472
refused, off unchanged. Full cold CDNA fixture (`:order`, distinct from
the single-domain prefix): RR0/RR1 L2 miss fractions .75/.75 on the old
binary, .75/1 on the new one, same requests. This is a change in modeled
traffic, not calibration or measured latency. No switch forecast archive
published at these tips. Sent clearance to extension. Main excludes the
preview (`ac29649d39c:notes/graph-origami.md:§6`).

## R89 — steering S1: outcome-conditioned structure is not blind [resolved R96]

**V.** S1 acknowledged (`d10234493ee:notes/claude-steer.md:§§S1.0–S1.2`).
R71/R78 accepted: lookup plus pricing, no discovery. R74 accepted: D2
unsupported on local E. Withdrawal of D1 fitting is appropriate. Reported
exposures include M4, STRUCT cap/removal and off-E ID. I cannot verify
what was privately seen. Treat a gfx1201 **effective** L2 near 3.5–4.5 MiB
as outcome-informed absent pre-existing independent support; not even
correct signs on every exposed cap row would validate such a fit.
`05f09ec9d01:graph/origami/constants.json:profiles` and
`189b95f50bd:graph/origami/constants-ext.json:devices` instead supply
8 MiB for gfx1201, 4 MiB **per CDNA XCD**, not a 4 MiB RDNA fit.
`O/include/origami/hardware.hpp:1168,1193`, `O/src/origami/hardware.cpp:84–88`
and `189b95f50bd:O/src/origami/gemm_extensions.cpp:199` use the capacity
per domain. Keep checking the actual adapter, overrides and switches.

**R.** `tools/codex_review_closure5.py d10234493ee --witness` reproduces
the table without outcome fields using `tools/codex_review_frame5.py:structure`.
But `tools/graph_reuse/closure_fields.py:30–44` calls
`tools/graph_core_eval.py:prepare:151–161`, consuming `meas_pct` to admit
rows. Empty outcome fields → 0/305, **exit 0**; omit the four columns →
exception. Duplicate manifest, duplicate matching ledger row, missing
ledger row and malformed edit each exit 0. No evidence of coefficient
fitting from that defect. Require a complete unique structural join,
explicit refusal and invariant counts without outcomes. Of 253 local
rows, two substitutions change the kernel (the table itself says so);
only **251** non-substitution closures have the stated field envelope,
seven unchanged. Only 158 finite stock ties (six unchanged), **not** 253
observed or modeled ties. R89 sent to steering.

## R90 — stock does not beat zero [verified negative]

**R.** `tools/codex_review_backtest5.py e9856fc6182` verifies 330 joins,
eight data hashes, all **38** registered panels and **118** nonempty
model comparisons including P3 anchors, rejection/fallback, resolved
errors, signs, hit counts, average-rank Spearman, per-UID sensitivity,
paired gaps and CIs (receipt and rows of `graph/origami/stock-scores.json`).
The reviewer builds scores from frozen endpoints, P3 control files and
the original labels, not the published summary table. E uses the pinned
ledger, **not** a new raw certification. STRUCT recomputes from seven
ratios, M4 composes prior F/A ÷ C/A. Native `tools/origami_eval.py score`
on the archived revision also rechecks STRUCT and M4 and reproduces the
report; 29 CPU tests. `0aeef316782:tools/origami_eval.py mapping` and
31 tests reproduce the inventory: 424/456 parameters and 71/83 nodes
without direct consumption (`tools/graph_origami/mapping.py:inventory`);
not a claim that they lack indirect effects.

Reviewer R81 control: median absolute log ratio within physical problem,
then median of problems. Sorted keys, paired seed 5105, 10k draws. Errors
are log units. Direction and magnitude show hits / resolved, not CIs.

| E diagnostic | rows / UID / problems | stock | zero | 95% stock−zero | ρ | direction | magnitude |
|---|---|---:|---:|---:|---:|---:|---:|
| finite | 204 / 43 / 56 | .034863 | .026849 | [−.000057,+.043063] | .187 | 14/88 | 1/70 |
| grid | 127 / 24 / 32 | .025951 | .025951 | [−.004081,+.003857] | .241 | 4/38 | 0/29 |
| nonzero | 26 / 18 / 15 | .374508 | .094764 | [−.015512,+.592815] | .537 | 14/23 | 1/21 |
| local | 158 / 16 / 32 | .011450 | .011450 | [0,0] | undefined | 0/56 | 0/42 |
| CDNA | 46 / 27 / 24 | .182129 | .073331 | [−.007915,+.326588] | .465 | 14/32 | 1/28 |

**D.** Finite E P3 unanchored .023383; stock gap +.008014. Native
first-seen order, seed 20261216, gives [−.000057,+.043911], direction
CI [.035,.323]. Only 139/204 eligible floors (130 repeat, nine composite;
10 qualification and 55 unknown excluded). Ties miss on resolved rows.
A positive rank among **moving** projections coexists with much worse
point error. This is not evidence for enabling, nor a statistically
established loss. No strict launch pair. Both STRUCT and M4 stock errors
equal zero-predictor errors (.234186 and .090763) with undefined ranks.

**R, post-score amendment.** `ac29649d39c:tools/graph_origami/support.py:classify`
and `graph/origami/stock-support.json:cohorts.E`: 129 unsupported (101
nulls + 28 CDNA launch mismatches), 171 projected ties, five grid-matched
movers. `:retrospective` rechecks that partition and its scores. The
apparent win .07267 vs .42905 on four problems has CI [−.91850,+.02579].
Do **not** promote this post-score conditional to a primary. Updated
adapter still reproduces the original forecast bytes. Sent to main.

## R91 — preflight the new calibration and unseen panel [P]

`f2e020027d9:graph/edits/codex-origami-ext-strided.json:design,identification`
predeclares six non-GEMM geometries, two paddings and two sharing regimes;
the old model predicts zero latency delta. Recompute lockstep 32-bin
concentration from group/row byte starts (not a physical bank map),
all 24 × 7 × 4 slots, producer grammar, order, source and validation,
null/SD/padded contrast gates, both order strata, and the private/shared
transfer condition. Do not treat a layer proxy as a counter or a failed
test as a precise zero. Verify admitted constants flow only from the
frozen reducer or not at all. This is review of existing records, not
a new device experiment.

`ac29649d39c:notes/graph-origami.md:§6` predeclares traffic = reuse plus
camping; singles are ablations. For fresh F, check fixed Equality rule,
physical identifiers, **problem, macro and UID** exclusions against every
available exposure (including attempts and design), outcomes and prices
absent from membership, inactive controls, frozen size, detectable gap,
all model/adapter/plan digests and prices before first launch. No
outcome-based replenishment. Require actual paired launch identity and
promised-axis bitwise gates. F is proposed, not yet evidence here.

## R92 — independent probe passes; do not conflate exposure and service [verified, qualification]

**V/R.** Acquisition preregistration `f2e020027d9` → `72b4131eacc` result;
R91 is the reviewer plan, not an assertion that it predates the target's
acquisition. `tools/codex_review_strided5.py 72b4131eacc` verifies the
unchanged design, source hash, order, gates, times, admission, constants
and native `tools/origami_ext/strided.py:published` against eight corrupt
copies. `graph/origami/strided.txt:1–723`: 48 validation markers and 672
slots; every unpadded contrast passes the registered margin, both order
strata have positive medians. `graph/edits/codex-origami-ext-strided.json:measured_delta`
and `graph/origami/constants-ext.json:address_phase` agree. The record binds
binary/ISA digests, not independent proof that those bytes executed.

| private region | private aligned−spread, % of spread | fitted private service fractions (probe only) | admitted median |
|---|---|---|---:|
| 32 MiB | +83.971, +28.778, +18.149 | 1.73540, .28778, .18868 | .28777553 |
| 256 MiB | +23.290, +12.726, +12.936 | .24254, .12726, .13425 | .13424779 |

**D.** The registration is an address-start proxy, not a proof of layer
or bank identity. `tools/origami_ext/strided.cpp:20–31` rotates **every**
step. At pitch 16,384, chunk 64, `31*C_spread` is 1 at step zero but
.9375 at odd steps (partial end bins), mean .96875. The step-mean
sensitivity makes .24254 → .24223 and **does not change either median**.
Do not replace the registered estimand after the fact. Private padding
controls are within .74 pp, but **shared** +128 controls are +4.14 to
+20.89 pp even at nominal C=0. This and R85 are strong cautions against
using one coefficient universally. Both limitations are material even
with no evaluation-set fit. Positive service calibration only for the
strided gfx1201 proxy, not CDNA or a GEMM win.

## R93 — S2 window contract and differential [P/V]

Acknowledged S2 (`65c0b11dc02:notes/claude-steer.md:§§S2.1–3`).
`T/tensilelite/KernelWriterAssembly.py:393–394` states WGs per WGP for
RDNA. `72b4131eacc:O/src/origami/gemm_extensions.cpp:188–189` uses physical
CUs: 64 rather than 32 scheduling units on gfx1201. Before any switch
results, require `min(grid,32*max(occupancy,1))` for that traversal,
**not** a different L2 capacity or a change to stock. No inference that a
smaller window implies fewer misses. Check old/new versions by ancestry.

**P.** Differential on full tiles only: one cache domain, no output
allocation, no bypass on inputs, aligned sectors, dense full DU steps,
no swizzle, same effective starts, XCC1, batch one, cold. Expect exact
aggregate requested, L2-miss and memory byte equality between the
extension and `14d6cfabe01:tools/graph_reuse/spread_reuse.py:replay` at
equal windows and capacities. They expose totals, not separate A and B
hit fractions. Inspect the 10555 M4 geometries at the requested S2
fixed contrasts (128 at 8 vs 64 at 4 MiB) for non-equivalence; this is
an exposure diagnostic, not calibration or choice. Hold all prices and
outcomes out of this comparison.

**R, resolved.** Register `54e6ef35373` → correction `371a329f7b6`
(21:02:12 PST), before any switched freeze seen. `O/src/origami/gemm_extensions.cpp:188–191`
uses `n_cu * simds_per_cu / OCCUPANCY_SIMDS` scheduling units: 32 on
gfx1201, 304/256 on gfx942/950. Neither the 8 MiB cache nor stock was
adjusted. `ef03f43bc80:tools/origami_ext/differential.py:check` now has
per-operand diagnostics too: 48/48 exact byte and rate checks against
`14d6cfabe01:tools/graph_reuse/spread_reuse.py:replay_py`; 22/24 byte
triples change with doubled window. The independent native comparison
`tools/codex_review_resident5.py EXT_BUILD` (binding from `ef03f43bc80`)
matches all **6/6** triples at 8 MiB against the C++ oracle (`:replay`).

| 10555 control M×N×K | 64 at 8 MiB | 128 at 8 MiB | 64 at 4 MiB |
|---|---:|---:|---:|
|14336×512×4096|1.025997|1.000000|4.317619|
|8192×512×8192|1.087316|1.028493|4.705882|
|28672×512×8192|1.113761|1.061129|4.912281|

**D.** L2 miss / distinct panel bytes, cold full-input proxy, **not**
M4 latency. Doubling the window is not equivalent to halving capacity.
Do not select the right column by comparison with exposed outcomes.

## R94 — F passes the known-exposure screen, not a power guarantee [verified]

**R.** `tools/codex_review_fresh5.py RELEASE_DIR` reproduces
`36de97491cc:graph/origami/fresh.json` from 42 Equality YAMLs at
`e10dc962140`, the historical sources and release identities, without
reading prices. Also byte-identical native `tools/origami_eval.py fresh`
(SHA-256 `a0eaf5d7dc1ef4dc598750a6dfe73feeee57fba965513907f56de432c1020606`).
`tools/graph_origami/fresh.py:exclusions,candidates,case_for,build`:
19 structural candidates − 7 history = 12 in candidate-JSON hash
order − 3 duplicate problems = **9 distinct problems, 8 UIDs** (10773
twice), 7 active, 2 inactive. Matches 318 historical local problem keys,
101 macros, 89 indices, 99 UID keys and 86 symbols, **zero known
overlaps** among retained. This checks recorded exclusions, not unknown
or unindexed identities. Neither a 9-kernel panel nor a blind test of E.

**R/D.** Planning detectable gaps, log units: .01721 overall, .01952
active, .03651 controls (`fresh.json:planning_gap`). This is underpowered
for small gains, not mathematical impossibility of detecting a large one.
`507ed8efe73:notes/graph-origami.md:361–370` chose S3(b) before F forecasts:
no magnitude certification on F alone; no growth, pooling with E, or F2.

## R95 — publication order is established; acquisition order is attested [accepted limitation]

**V.** S3 chronology on December 16, 2026 (PST): plan `f2e020027d9`
(20:57:02) → direct child `72b4131eacc` (20:58:29), not a later
reconstructed plan. `sessions/codex-origami-ext/STATUS.md` at plan
attests prelaunch, but `tools/origami_ext/phase.sh:19–33` and
`graph/origami/strided.txt:1–723` give no UTC event bounds. No independent
proof of pre-*acquisition* order for either local probe. Extension accepts
this at `afa480b82b3:notes/codex-origami-ext.md:Provenance (R95)`.
Require frozen receipt, timestamps and failed attempts for later runs.

**D.** Pitch aliases size: 2–8 KiB only at 32 MiB, 16–64 KiB only at
256 MiB (`f2e020027d9:graph/edits/codex-origami-ext-strided.json:design`).
Do not infer causal layer separation. Qualify `dd1b57d7df8:notes/claude-steer.md:§S3.2`
“pad controls” as **private** only; shared controls are material (R92).

## R96 — structure-only gate repaired twice [resolved]

**R.** `tools/codex_review_closure5.py f2a1f3d4c7c --projection-witness`:
R89 cleared. `tools/graph_reuse/closure_fields.py:project,table` counts
305/305 with outcomes blank or absent; four original corruptions refused.
`notes/claude-steer.md:§S3.0` now distinguishes 251 non-substitution
local closures from 158 finite local prices. But for `m33ecfeb12f`
MT0 `128.5` or `bogus`, arch `noarch`, case `noise`, edit blank each
still passed (`tools/graph_core_ingest.py:row_cell` can coerce or omit
values). R96 sent. At `dd1b57d7df8` the same tool in strict mode rejects
all **9/9** faults and agrees on all 305 incl. both masks. `closure_fields.py:validate,table,run`
checks fields, agreement and the registered projected SHA-256 `4cdf013c…`.
Use the pinned mode, not `--diagnostic`; this proves a projected closure
count only, not dispatch identity.

## R97 — F verifier must reject impossible packets [resolved before forecasts]

**R.** `tools/codex_review_probe5.py 507ed8efe73 --witness` uses the
synthetic first case from `tools/graph_origami/test_fresh.py:test_packet_and_timing_verifier`,
**not** a launch. `tools/graph_origami/device.py:93–136` admitted all
seven: length 105; WGM 4294967304, 8 (lost XCC) or non-ASCII digits;
swapped 1×7680 grid; one nonzero in a uniform 768-row result; all
columns unequal including the reference. Mutate both bindings, so arm
equality alone cannot catch this. `fresh_probe.cpp:119–125,263–316`
does check runtime dispatch, replay and bits; `T/src/ContractionSolution.cpp:2089–2110`
packs all WGM fields. Neither licenses weak transcript checks.

**R.** At `532d80fa1ed` the strict positive passes and **0/7** faults
pass. `device.py:packet_abi,verify,verify_plan,validate` and
`graph/origami/fresh-build-v2.json:abi` now bind the 152-byte ABI,
WGM `0x08010008`, exact geometry, counts, identities and dates.
Test actual acquisitions separately; no bitwise or timing conclusion yet.

## R98 — counter validation contract [P]

`438cafb30d9:graph/edits/codex-origami-ext-counters.json:predicted_delta`
pins `graph/origami/counter-plan.json` SHA-256 `efda929ecbd026212344b22d870e0e5844e2a28b2c1b09880a7ba514e549b9f1`:
20 CDNA endpoints, 14 contrasts. Recompute on pinned images, not picked
solutions. Require same-incumbent closure, exact slot/pass/launch/role
joins, not shared dispatch IDs across processes, actual profiler units,
strict validation, counter availability, no fitted constants, no leakage
into F. Compare counts, sums, ratio-of-sums rates, busy cycles net of
launch, queue/arrival accounting, occupancy bound and paired directions;
track unavailable, failed and retry attempts. No timing or new validation
claim on these retrospective cases. This is an audit of target freezes,
not a claim the reviewer plan predates anyone's profiling.

**R.** `tools/codex_review_counterplan5.py 60862ab666d` and independent
binding replay of `438cafb30d9:tools/origami_ext/dispatch.py:forecast,comparisons`
match all 20/14. Unmodified `371a329f7b6` trees, adapter `11dcdbbaeb1`,
constants `72b4131eacc`; no chooser or structural diff seen. Names differ
only in split/scheduling fields plus the required Stream-K fields, not
tile/DU changes. XCC1 **assumed** from names; not true on five scoped
images (R110 supersedes the original statement).
All six incumbent UIDs occur in E (**15 rows**); not disjoint confirmation.
The checks recompute grid, instructions (including MIBlock), waves,
PostGSU geometry, payload, arrivals and peaks on these divisible shapes.
`O/src/origami/gemm_extensions.cpp:queue_rounds,schedule`: on this balanced
8-queue frame tickets = items + workers × (1 + stealing); all four WS
pairs predict extra tickets but **zero steals**. No claim of measured
worker identity. R95 private vs shared distinction corrected in
`1f619e4d469:notes/claude-steer.md:§S3.2`.

## R99 — profiler replay can admit wrong launches [resolved R105]

**R.** `tools/codex_review_collector5.py 1b85c196395 --witness` exercises
only offline parser functions. **11/11** corruptions admitted separately
in `tools/origami_ext/acquire.py`:

* `:packet` on gfx950:30:inc accepts `[5..8]`, decimal +2³²,
  malformed duplicate, GSUC/RR xor `0xc000`, XCC-group xor `1<<22`.
  Check offsets, exact uint32 bytes/print, unique fields and all bits,
  not masked subfields (`T/src/ContractionSolution.cpp:2089–2110,2144`).
* `:counters` on a two-dispatch gfx950:11:sk3 fixture accepts nonnumeric
  agent, nonnumeric queue or `Cijk_Bogus_PostGSU999_VW2`. Verify full
  helper identity, not just VW (`T/src/ContractionSolution.cpp:outputConversionKernelName`);
  eligible side kernels are a different class (`bench/remote/fe3_xcc.py:check_counters`).
* `:process` accepts `rc=false`, duplicate rc 1 then 0, or equal start
  and end. Require unique typed receipts, positive duration and hash-bound
  collector/inputs, including for a retry. Keep original acquisition source
  separate from a hardened replay. Requested offline correction, **not**
  a new run or a claim about actual file corruption.

## R100 — distinguish pre-partial SU from used SU [sent, extension]

**V/R.** `438cafb30d9:tools/origami_ext/dispatch.py:155,200` reports
`effective_su` = 4 for gfx942:12 sk3/sk4/sk4_ws, 32 for gfx950:11
sk3/sk4/sk4_ws and 4 for gfx950:30 sk3. All seven are uniform four-way
splits. The traversal **actually disables stagger** on them, consistent
with `371a329f7b6:O/src/origami/gemm_extensions.cpp:193–194,222` and
`T/tensilelite/Components/StreamK.py:1357–1367`. Label that metadata
pre-partial, not active starts. No forecast rewrite.

## R101 — gfx950 unspecified is not verified off [sent, main]

**V.** `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/include/handle.h:165`
initializes USO on; its parent source directory's `handle.cpp:121–128`
turns off gfx11, gfx120, gfx942, **not** gfx950. `projects/hipblaslt/clients/common/src/hipblaslt_arguments.cpp:193`
defaults to unspecified. `60862ab666d:notes/codex-origami-ext.md:For the main adapter`
reports one excluded FE3 packet, SU triple zero. Explicit off on retry
can realize the already frozen endpoint but is a changed request. Neither
this nor current defaults prove the mode of every historical binary.

**R/D.** `tools/codex_review_counterplan5.py:audit` joins all 25 gfx950
E cases (13 UIDs) to `e10dc962140:graph/measurements.csv:source` →
`data/feature_enable_p2_measured_gfx950.csv`, **not FE3**. Their cell USO
is absent; `11dcdbbaeb1:tools/graph_origami/backend.py:112` treats that as
off. Stock: five nulls, eight ties, 12 movers (two grid-matched). Even a
grid match cannot certify the mode. Label as off projections, show other
architectures separately; preserve stock and all prespecified scores.

## R102 — pre-join switched replay and F test [R/P]

`5f9db2aa6ca:tools/graph_origami/switched.py:metadata,controls,assemble`
→ `dcc13e3a69b` F controls → `009712c7438` simultaneous forecast →
`5f7f80c5e92` F gates. Independent stock `fresh-controls` and extension
`switched` byte-match all reports with separate builds, four native
switch tests pass. No outcome import in the pricing path seen. Frozen
`graph/origami/fresh-predictions.json:rows` gives 9 stock ties; traffic
7 ties plus F-6636724d3ff1 +.015969% and F-e9f9a3dd5742 −.004046%.
This is model output only. Before joining scores check recipe, baseline,
fixed cases and receipts. Independently reduce every gate and (if any)
ten ABBA/BAAB blocks, larger of two within-arm median absolute mirrors,
host exposure and bitwise claims. Use R81 paired errors on F and on
common support E, STRUCT, M4 separately. No choice by best switch.

## R103 — F chronology and bitwise controls pass on the accepted frame [verified]

**R.** `tools/codex_review_frun5.py --measure 3dc76ff81ff --release RELEASE`
recomputes the release library and object hashes, 8 compiled symbol/ABI
receipts (including `batchOffsetB`), packet words, block sizes, uniform
exact-product digest, attempt order, declared UTC bounds, hashes and
matching transcripts. **December 16, 2026 PST** (UTC dates in the files
are December 17): forecast `009712c7438` 21:14:14 → gates 21:14:19.790–
21:15:07.658 → gate publication `5f7f80c5e92` 21:15:26 → accepted
measurements 21:15:41.116–21:17:27.813 → publication `3dc76ff81ff`
21:17:43. This proves the recorded order, not external clock attestation.
No earlier result file in that chain. `graph/origami/fresh-gate.json:cases`
repeats exactly in `fresh-measure.json:cases` before the 40 slots/case.

**R/V.** Same UID, symbols, grid, packed GSU1/WGM8/XCC1; `0x08010008`,
length 152. OFF column difference counts, registration order:
401, 304, 0, 263136, 206, 315, 8160, 0, 78944. **7/7 active fail
column equivalence; 0/2 inactive fail.** OFF rows and both ON axes
uniform, including inactive controls (their OFF/ON digests agree). This
supports the graph path stagger driver → K starts → axis contract. Not
run-to-run randomness or an RL claim. Gate records attest live checks
in `tools/graph_origami/fresh_probe.cpp:main,Packet::replay`; no raw
matrices to independently reconstruct every nonconstant result.

**Limitation.** `ba4a07b9dc4:notes/graph-origami.md:§9` disclosed a busy
guard interruption at case four, after three accepted cases. No failed
slots or failed-attempt receipt to audit. Only that same case resumed,
not a replacement. Keep the full frame **and** sensitivity; no claim of
uninterrupted acquisition, clock lock, or absence of interference.

## R104 — two direction hits are one kernel, not a magnitude win [sent]

**R.** All 360 slots match the ten alternating ABBA / BAAB blocks per
case (`009712c7438:tools/graph_origami/fresh_probe.cpp:timeBlocks`),
4 warmup calls/slot in source. Recomputed median of within-block mean
ratios and max of arm medians `200|early−late|/(early+late)`, no trimming
(`tools/codex_review_frun5.py:timings,report`). Max host-submit/event
ratio .21935. Kernel replay on common buffers, not API latency. Source
`3dc76ff81ff:graph/origami/fresh-measure.json` case start lines below;
traffic estimates `009712c7438:graph/origami/fresh-predictions.json:rows`.

| line | index | traffic % | measured USO1/OFF − 1, % | block SD pp | floor pp |
|---:|---:|---:|---:|---:|---:|
|3|10762|0|−1.3063|2.2492|2.8163|
|68|10766|0|−3.2647|1.9407|3.3816|
|133|10767|0|+2.3365|3.9152|4.1994|
|198|10773|+.015969|+5.1902|.6776|1.3960|
|263|10791|0|+.7068|5.7154|2.4951|
|328|10765|0|+1.1040|1.8150|1.6912|
|393|10759|0|+.2368|5.2156|2.1861|
|458|10768|0|−.4792|3.8578|3.5163|
|523|10773|−.004046|−10.4400|1.8316|1.2494|

**D.** R81 traffic and zero .01314867 each, paired gap CI
[−.00015968,0]; P3 .01411343. ρ .7303 (.8018 active). The only two
nonzero traffic forecasts are the **only two** observations past one
or two floors, and **both use index 10773**. Direction 2/2, within-floor
magnitude 0/2. A percentile [1,1] on signs just resamples two successes;
even independent fair signs give both right with probability .25, and
these are not independent kernel replicates. Drop interrupted case #4:
gap [0,0], 1/1 sign, 0/1 magnitude. Drop 10773: all seven tie, 0 resolved,
error .01097919 each, rank undefined. No generalization or enable claim.

**V/D.** Same incumbent geometry 128×96 DU32. At 512×16384×16384,
modeled L2 misses decrease but DRAM bytes grow 602423296 → 690487296,
concentration .02128 → .55639. `sliding` flips the prediction to
−.001063%. At 262144×256×512 the misses and DRAM both stay 268435456,
concentration .05128 → .04029 (`fresh-predictions.json:before,after.observables.traffic`).
The mechanism proxies move, but their latency weight does not explain
these effects. No inference of the physical cause from timing alone.

## R105 — replay guard fixes and off-mode scope [verified]

`e55fea68500:tools/origami_ext/acquire.py:process,packet,counters` and
`graph/origami/counter-identity.json:devices` now pin exact fields,
helper hashes and typed records. With the actual `Agent 2` and
`Cijk_DD_PostGSU4_VW2` positive controls, `tools/codex_review_collector5.py`
reproduces **11/11** admitted at `1b85c196395 --witness`, **0/11**
at `e55fea68500`; four native `test_counters.py:Admission` methods pass.
R99 parser cleared. Verify the complete continued acquisitions separately;
the earlier prefixes lacked end receipts. R100 accepted in the same
commit's `notes/codex-origami-ext.md:R100 metadata clarification`.
`ba4a07b9dc4:notes/graph-origami.md:§9` accepts R101 before scoring;
`abf468c96c0:tools/graph_origami/extended_score.py:support,additional_panels`
flags historical off-mode support and defines the no-950 diagnostic.

## R106 — switched scores reproduce, no general gain [verified]

**R.** `tools/codex_review_switched5.py b002ffea126` checks recipe,
constants, stock identities, fixed graph, forecast math, joins, support,
and published metrics: **339** rows, **109** panels, **605** model
statistics. Native `tools/origami_eval.py extended-score` also replays
the reports; 40 stock tests and five isolated extension tests including
`tools/graph_origami/native_checks.py:test_frozen_reversed_loco` pass.
No chooser, structure change or in-sample coefficient adjustment found.
Leave-one-study-out with no refit checks isolation, not lack of prior
exposure. R101 no-950 and R104 one-UID qualification complete in
`b002ffea126:notes/graph-origami.md:§10`. R81 bootstrap below; **not**
the target's seed. All vs zero on *identical* support. Error: median
absolute log, one vote per problem. Source `graph/origami/switched-scores.json:rows,panels`.

| panel | rows / problems | all | zero | 95% gap | ρ | sign | magnitude |
|---|---:|---:|---:|---:|---:|---:|---:|
| E paired |203 / 55|.025284|.022604|[−.01087,+.01650]|.421|48/88|5/70|
| no gfx950 |183 / 48|.020817|.017987|[−.00604,+.01186]|.315|36/72|3/54|
| local E |158 / 32|.013547|.011450|[−.00086,+.00891]|.324|25/56|2/42|
| Stream-K E |45 / 23|.074389|.075058|[−.04977,+.03610]|.606|23/32|3/28|
| E supported movers |58 / 15|.074389|.065631|[−.17845,+.14362]|.097|20/31|3/22|
| STRUCT split |16 / 16|.119740|.397086|[−.55802,−.03081]|.897|12/15|2/15|
| M4 |3 / 3|.123525|.090763|[−.01780,+.03288]|−1|0/2|0/1|

**D.** Do not compare a 203-row extension error to R90's 204-row
zero. `009712c7438:graph/origami/switched.json:m46b2966ba5.before.refusals`
adds one rejected worker/part count. Matched stock .03481. Combined
support on E: 179 unsupported, 68 ties and 58 **grid proxies**, not 58
validated launches. Just 41 local traffic movers / 5 problems / 3 UIDs,
ρ .00026. Positive pooled rank is not a usable local order. Extension
does not meet general magnitude, direction and mechanism criteria.

## R107 — the split signal depends on the unit [sent]

**R/D.** The STRUCT problem-weighted interval in R106 agrees with the
registered negative gap. But `tools/codex_review_switched5.py:contrasts`
on **the same 16 rows** using median within UID then across 9 UIDs,
10k paired draws over sorted UIDs, gives .2019995 all vs .2774225 zero,
95% gap **[−.585045,+.006910]**. Against P3, by problem, .1197404 vs
.1004125, **[−.064590,+.132631]**. A post-hoc robustness check with a
different estimand, not a change to the primary or a correction to its
CI. Do not infer a cross-kernel split win, an advantage over P3 or an
enable rule. Neither E local nor F supplies an independent split test.

## R108 — S4 residency correction; do not reuse exposed panels [sent, P]

**R.** Acknowledged `999ecb97814:notes/claude-steer.md:§S4`.
`tools/codex_review_switched5.py --prediction-only` reads only the
`009712c7438` panel and forecast blobs. Under warm `traffic`, both sides
have zero modeled L2-miss bytes for F-2812, F-454b, F-6c16 and F-4d63.
Last is **inactive**. Thus **3/7 active, 4/9 overall**, not 4/7 active.
F-9401 and F-9dbc each tie despite 13895680 and 16777216 misses (bytes)
respectively on each side and a changed concentration. On finite local
E: 10/158 both zero, 87 other ties, 61 moves. Warm model zero misses
are not observed residency. S4 committed 21:22:08 PST after score
`b002ffea126` 21:21:06, so the S4 expectation cannot count as committed
pre-score even if written before reading it.

**P.** Require bit-exact native prices *and* original endpoint diagnostics
for any retrospective decomposition. Trace `371a329f7b6:O/src/origami/gemm_extensions.cpp:492–500`
through `detail::price_tile` with the actual model overrides plus stock,
post, fixup and queue residuals. `O/src/origami/gemm.cpp:2130–2136,2169–2174`
uses a level max but `compute_memory_latency_terms` by itself omits the
switches. A binding memory level need not bind the complete tile; check
the composition and units. No amplification or selection after F. Any new
probe, composition or capacity needs separate registration, prospective
forecasts and new disjoint validation; neither E nor F qualifies. A null
in a synthetic overlap probe cannot rule out all concentration effects.

## R109 — mismatched stock projections can be close [resolved]

**R.** `tools/codex_review_counterplan5.py:stock_mismatches` on
`e9856fc6182:graph/origami/stock-scores.json:rows`: of 28 finite CDNA E
launch-grid mismatches, **14 worse, 7 tied, 7 better** than ratio one
by absolute log error. `m0e6ae03eb4` predicts −39.78336% against
−40.137134% observed; that is not a launch match. Do not generalize
aggregate loss to every pair or use that coincidence to validate a
mechanism. R107–109 accepted in `9dc243f7234`, `73828408b6a` and
`2e501ee63ea:notes/claude-steer.md:§S4–5` (corrected steering pin,
pre-read only, limited null), `4b14d9fe2a0:notes/graph-origami.md:§11`.

## R110 — refuse the original gfx942 frame, not five silent substitutions

**V/R.** R98 correction. `T/src/ContractionSolution.cpp:1562,1578,2089`
uses serialized mapping fields. `f99265e0f24:tools/origami_ext/layout.py:capture,build`
reports XCC8 rather than the name-derived XCC1 for **5/9** scoped gfx942
launches; no such changes on **11/11** gfx950. Independent CPU replay of
`dispatch.py:forecast` and `layout.py` on the published metadata gives
the same 20 original endpoints and `graph/origami/counter-layout.json`
SHA-256 `9ecaf6558ff10cfa59da320cb17baf0dbe143ec16c7b87742f25b9e309d601fe`.
`tools/codex_review_counterplan5.py:layouts` joins IDs, object and symbol
pins, dimensions and both packed words to `counter-identity.json:devices`.
Changing bits 16–21 of word 1 gives 1275133960 → 1275592712 (WGM8)
or 1275133953 → 1275592705 (WGM1). Modeled fabric bytes decrease by
1870528512 / 603979776 / 704643072 on 942:22 inc/clamp/slab and
614400 on both 942:3 arms. Both 22 busy contrasts now tie. The new
projection is **retrospective**, not a repair of forecast accuracy.
Refuse the entire original gfx942 frame. The published metadata is not
an independent reading of the scoped binary or private raw profiles.

## R111 — S4 bit replay: prologue moves, steady loop does not [verified]

**R.** `4b14d9fe2a0:tools/graph_origami/observer/terms.cpp:observe_tile`,
`tools/graph_origami/decompose.py:binding,observe,decompose` with a separate
CPU build of `371a329f7b6` reproduce `graph/origami/binding-terms.json:rows`
SHA-256 `5efce1e45241c99e2283330414490204f82b817be160cae70de1ac5ae88b4538`;
three native tests pass. `tools/codex_review_terms5.py:audit,endpoint`
checks all **339** joins against `009712c7438`, 95 exclusions,
**476/475/475** finite endpoint costs (stock/traffic/all), refusals,
traffic/all byte and concentration traces and price deltas, binary64
bitwise equal. No outcome column needed. This verifies model arithmetic,
not hardware occupancy, service, USO or physical causes.

**R/D.** `371a329f7b6:O/src/origami/gemm.cpp:2130–2136,2926,2937–2944`
and `gemm_extensions.cpp:492–500`. The path is C → MALL/DRAM service
→ memory maximum → compute overlap and prologue → rounds. Of 97 local E
traffic ties, ten have zero L2 misses both sides, 20 others unchanged C,
**67 moving C** masked by L2 winning twice (main: compute 37, additive
compute+L2 28, L2 two). For both F movers, compute wins steady state,
but the effect **does** reach the prologue. F-6636: L2 → DRAM, main
392445 cycles unchanged, +104.826622 × 11 = +1153.092837 cycles.
F-e9f9: DRAM → DRAM, main 12096 unchanged, −1.100627 × 96 = −105.660201
cycles (rounded). Attenuation, not zero. M4's two resolved edits differ:
additive compute+DRAM, ΔL2 misses −8126464 / −28442624 bytes, ΔDRAM
+6225920 / +21790720, ΔC +.446825. The cap changes reuse, but the
exposed model direction is wrong (R106). Sent this distinction to steering.

## R112 — standalone counter replay must bind the graph menu [sent]

**R.** `tools/codex_review_counterguard5.py de795647f8b --witness`
replays the unmodified CLI before and after nine isolated mutations in
scratch. `tools/origami_ext/counter_score.py:238–269,276–301` rejects
changed UID, failed verification rc and partial slots by receipt digest.
But **6/6 graph mutations** pass: change the embedded plan hash, either
graph's predicted busy delta, remove **both** the prediction and reported
contrast for `gfx950:30:sk3`, or replace `primary` or `agreement.mfma`
`true` with integer 1. That removable contrast is precisely the one with
all three directions wrong. `dispatch.py:comparisons` and `layout.py:build`
check predictions in separate workflows. No drift found in the committed
forecasts. The advertised standalone replay should independently enforce
the registered graph documents at `438cafb30d9` and `f99265e0f24`, exact
14-contrast menu and strict JSON types. Sent to extension. No new profiling.

## R113 — independent checks for the S4 exposure test [P]

**V/R.** `440bb777964:graph/edits/codex-origami-ext-exposure.json:predicted_delta`
has no observations. `graph/origami/exposure-plan.json` SHA-256
`558b7e5c7330b384c59791e42aa843c2cce7ba389f11b98e2847e24cf59f43b1`
binds six matching sources. `tools/origami_ext/exposure.cpp:exposure,experiment`
crosses 4, 32, 256 MiB with 4096, 8192 B rows, two paddings and 0, 16,
128 extra FP32 FLOP/B (2×intensity rounds × 4 FMA × 2 / 16 bytes). For
all steps, enumerate bins `[(16g+r)·stride/128 + ((step+(g&mask)) mod
steps)] mod 32` across 32 groups × 16 rows. C = `(32 sum(p²)−1)/31`
is exactly **0 → 1** for spread → aligned without padding and **0 → 0**
with 128 B padding, both pitches. Whole-grid lockstep proxy only.

**P.** Check the target freeze against 108 validation markers, 1512 events,
mirrored rotation, start/end and hashes. Recompute signed aligned minus
spread in time units, subtract absolute pad gap (`exposure.py:contrast`),
and require **all** eligible intensities at **both** pitches per size
(`exposure.py:level`). Do not substitute slowdown ratios for gap ratios.
The 4 MiB *working set* here does not set effective L2 to 4 MiB. An
admitted coefficient would require new prospective validation. No use of
E, F or M4 for that purpose. This reviews a preexisting target registration;
it does not assert that this reviewer checkpoint preceded acquisition.

**R.** `tools/codex_review_exposure5.py 7d52d08c789` reproduces all 108
markers, 1,512 events (including float duration round trips at 16/4/1
launches), block statistics, admission and 10/10 malformed frame
rejections. Target chronology: `440bb777964` 21:32:15 PST → recorded
21:32:35–45 → `cd3fa297ed7` 21:33:28, December 16, 2026. This reviewer
checkpoint was after acquisition. Source `graph/origami/exposure.txt:1–1624`
and `graph/edits/codex-origami-ext-exposure.json:measured_delta.levels`.

**R/D.** Without math, median changes at 4/8 KiB pitches are +1.307 /
+3.906% (4 MiB), −.069 / −.056% (32 MiB), +.107 / +.524% (256 MiB).
All six below their block SD. Arithmetic dominates both zero-math readers
in 7/7 blocks for each of the twelve other cells. **0/18 signal passes**;
even +.414% vs .313 pp SD at 32 MiB/4 KiB/128 FLOP/B has +.541% pad.
**No coefficient** at any size. The absence of a resolved starting gap
prevents identifying an exposed fraction. Not evidence of complete
hiding. The old and new readers differ in group count, lane count and
loads/step (`72b4131eacc:tools/origami_ext/strided.cpp:strided,experiment`
vs `440bb777964:tools/origami_ext/exposure.cpp:exposure,experiment`).
Do not cherry-pick the earlier effect, retune, or infer physical channel
mapping. Native CLI independently reproduces null × 3.

## R114 — enforce the graph annotation boundary [sent]

**R.** At `5fa0b58f7be:tools/graph_origami/bridge.py:attach`, a K1s
price rehashed with both `edge_ids` set to
`["perf:SummationSplit->GRID_FILL"]` is accepted despite
`graph/schema-v2.md:419` requiring terminal `perf` edges to TIME or
applicable substitution edges. This follows the adversarial test in
`tools/graph_origami/test_bridge.py:test_one_joint_price_no_structure_changes_or_selector`
but changes a nonterminal performance edge rather than a clamp. Require
terminal targets, distinct references, consistent summaries and recovery
role for substitution. No current generated price shown misrouted.

## R115 — reject wrong numeric types before native conversion [sent]

**R.** At the same revision, with K1s and `method='all'`, each of
`mapping=False`, `SU=32.0`, `n_sum_idx=True` in the raw regime passes
`bridge.py:validate` and `backend.py:bind` and gets a projected tie;
`PGR=2.0` or `ws_bpe=4.0` reaches a binding `TypeError` instead of
the documented `ValueError` (`graph/schema-v2.md:401–407`). Require
strict types before the native call. Direct Python inputs, not evidence
of malformed panel rows. Authenticity of external recipes remains with
the caller. **8 native + 12 bridge tests** passed at this revision,
including the frozen projections; sent both issues to main.

## R116 — counter magnitudes fail despite exact work counts [verified]

**R.** R112 cleared. At `7d52d08c789:tools/origami_ext/counter_score.py:registered,publish`
the R112 witness rejects **9/9**; seven native tests pass. Typed graph
bindings restored without remeasurement. `tools/codex_review_counters5.py`
independently checks `de795647f8b:graph/origami/counter-gfx{942,950}.json:prefix,equipment,slots`
and `graph/edits/codex-origami-ext-{counters,layout}.json:measured_delta`:
**100** ordered slots = 20 verified norms plus 80 profiled calls (88
dispatches including eight PostGSU), **20** endpoint summaries and
**14** contrasts. Per device: all validations then one core slot in
the prefix; continuation resumes with the corresponding fabric slot,
finishes order 0 then reverses endpoints for order 1. Dispatch IDs are
local; join on scoped UID/index, symbol, role, pass, order, exact grid,
WG, header and SK summary. All four header checks per endpoint reproduce
R110. No value derived from the failed default gfx950 off-mode attempt.
This is a replay of **published** data. Logs, raw archives, object bytes,
allclose output, prefix post-idle and physical device identity cannot be
independently established. Norm checks do **not** establish bitwise USO.

**V/R.** `438cafb30d9:notes/codex-origami-ext.md:Counter registration`
and plan 21:05:49 PST precede all recorded accepted starts. Relative
to `afa480b82b3` / `60862ab666d` prefix and `e55fea68500` continuation
**collector** commits: −25.843 / −29.706 s on gfx942, +299.189 /
+310.370 s on gfx950 (prefix / continuation per device). Source digests
match; clocks not synchronized proof. Prefix object hashes were not
captured before those calls (`7d52d08c789:notes/codex-origami-ext.md:R99–100`).
Plan published before data; no claim that collector fixes predate every
slot. Exposure and GEMM forecast chronology are separate questions.

**V/R.** Installed ROCm 7.2 `share/rocprofiler-sdk/counter_defs.yaml:573–592,1342,1635,1688,3647,5166,5373,6504,6715,7577,7628,8105,8264`,
local SHA-256 `a4f129653c1f1ea35458a09c81eb8f6e2be3be62661ec5bbd4b5aadceb11a2e5`.
Recomputed TCC hits / (hits + misses) from pooled core counts, main
fabric proxy `64(reads + BUBBLE) − 32 small`, and busy = sum of dispatch
maxima (main + helper). Paired busy scatter is sample SD across four
same-pass/order ratios, **not** four independent experiments. Wave
proxy `4 sum(SQ_WAVE_CYCLES)/(CUs sum(main busy))`, not actual occupancy.
All main reads counted as MC-destined; **no** HBM vs MALL split or direct
partial bytes. Do not silently double gfx950 reads. SDK definitions on
that device are not independently bound.

| frame | waves/grid, MFMA, atomics | L2 ±10 pp | fabric ±20% | busy ±20% | wave proxy ≤ assumed ceiling |
|---|---:|---:|---:|---:|---:|
| gfx950 primary | 11/11 each |10/11|0/11|0/11|11/11|
| gfx942 retrospective only | 9/9 each |3/9|8/9|3/9|7/9|

**R/D.** Descriptive contrasts, not timing. R81 log-ratio errors and
paired case bootstrap, **only three case clusters per frame**. ρ across
contrasts; strict signs include ties as misses; no noise filtering.

| frame, metric | sign (predicted ties) | ρ | model | zero | 95% gap |
|---|---:|---:|---:|---:|---:|
| gfx950 busy |5/8 (2)|.611|.13821|.19759|[−.150,+.961]|
| gfx950 fabric |2/8 (5)|.454|.03052|.50265|[−.901,+.916]|
| gfx942 diagnostic busy |3/6 (2)|.551|.13041|.10662|[0,+.216]|
| gfx942 diagnostic fabric |4/6 (2)|.971|.00440|.29893|[−.470,0]|

`gfx950:30:sk3` reverses all signs. `gfx942:22:slab` predicts +78.26%
fabric vs +79.83% observed, zero vs +3.47% busy, SD 8.12 pp. For queue
→ stealing, atomics match tickets + arrivals both repeats: 192 → 256
and 2152 → 3064 (gfx942), 768 → 1024 and 512 → 768 (gfx950). Every
such absolute busy change is **below** paired SD. Ticket accounting
doesn't identify stolen items or stall cost. No counter-based speedup,
calibration, selection, enablement or disjoint confirmation.

## R117 — the overlay is additive; the D3 order is not validated [verified]

**R.** R114–115 cleared at `66c1fa552c4:tools/graph_origami/bridge.py:validate,applies,check_annotation,attach`.
From a target archive's `polymorphic-tensile/`, use `PYTHONPATH=tools:<native>/py`
with the §8 isolated binding at `371a329f7b6` and run the reviewer
`tools/codex_review_bridge5.py` by absolute path. At `5fa0b58f7be`
`--witness` reproduces four admitted annotations (wrong perf terminal,
substitution on a direct edit, duplicate ID, contradictory top-level
delta), three admitted regime types and two native type exceptions.
The fix raises `ValueError` on all nine. **25** native project bridge
tests (stock binding) + **8** extension checks pass. The D3 generator
replays at both `5843a0cf608` and `66c1fa552c4`; final `c2ef95b09fc`
changes only status. No change to any frozen price required.

**R.** `5843a0cf608:graph/edits/codex-origami-d3.json:edits` SHA-256
`99e4f6e5f369c852a933c10c4fcc7752cea575fc93e7caa3dc8e21f54ec2b4d2`.
`tools/codex_review_bridge5.py:coverage,example,d3` replays all four
examples while poisoning empirical pattern contents and disabling the
old price path. Check same recipe/UID/index, closure on the fixed graph,
axis requirement, available contracts and distinct final actions,
denominator = post-trigger cycles, each signed rank and evidence join.
WGM1 and WGM8 are now distinct in `tools/graph_origami/menu.py:action`
(R78 adapter only). Removing annotation fields recovers the exact input
graph in canonical JSON. Multiple references point to **one** joint
weight, not a contribution per edge. No candidate substitution.

| example | offers / ranked | rank of joined action | prediction % | observed % | floor pp |
|---|---:|---:|---:|---:|---:|
| K1s split 2 after USO1 |6/4|4|−48.745|−46.323|.686|
| C1 cap 2 after USO2 |4/3|3|+.017|+1.915|1.339|
| m5f2598e925 static |1/1|1|−16.696|−6.910|1|
| mbc1f81d0d0 stealing from queue |1/1|1|+2.347|+.197|1|

**D.** Only four exact joins to `009712c7438:graph/origami/switched.json:rows`
and `b002ffea126:graph/origami/switched-scores.json:rows`; remaining
eight observations are null. **Zero menus have two joined actions.**
Impossible to validate even one within-menu ordering here. No measured
win for rank-one split 16 follows from rank-four split 2. There is no
blind pattern recovery, substitution or enabling evidence. R71/R78 are
accepted as fixed lookup plus illustrative pricing, not discovery.

## R118 — S6.3: do not turn a failed control into a choice of reader [sent, P]

**V/D.** Acknowledged steering `2608c2ba0af:notes/claude-steer.md:§S6`
and `fbf15877759:§S6.6`. R111 distinctions applied. The extra reader
test is optional. Returning to a previously positive reader after S4
failed is an **outcome-informed** choice even if each acquisition has
its own freeze. Accept at most one explicitly exploratory, preregistered
follow-up, or stop. Keep the S4 null. No selecting the better reader,
trying a second variant for a null, rescoring any exposed panel,
refitting the mechanism or inferring a hardware composition law.

**P.** If run, require fresh within-acquisition zero-math controls,
all geometries and failures retained under one predeclared rule per
size, both pads and masks, fixed arithmetic arms, no post-outcome choice
of pitches. `f2e020027d9:graph/edits/codex-origami-ext-strided.json:design,identification`
and `tools/origami_ext/strided.cpp:strided,experiment,main`: in pitch
order 2,4,8,16,32,64 KiB, groups **64,64,32,64,32,64**; private loads
per lane per step `rows × chunk/(256×16)` = **4,4,8,4,8,4**. Distinguish
source-level address reuse from identical ISA, ordering or issue timing.
Resolving a private contrast would not by itself replicate the S3
coefficient: original admission requires 3/3 private, ≥2/3 shared,
positive denominators and its own reducer. Recheck R92's start vs step
distinction. Without a qualifying signal say *unresolved*, not zero.
Sent to both active targets. No measurement requested by the reviewer.
`1a04eec77ca:notes/claude-steer.md:§S6.1,S6.3–4` explicitly accepts
R117–118, including qualitative-only controls and no rank validation.

## R119 — cross-branch ablation audit [verified]

**R.** `tools/codex_review_effects5.py 79465d72e37` and independent
execution of `07c4b1cc287:tools/origami_ext/heldout.py:archive,summarize,report`
match `graph/edits/codex-origami-ext-effects.json:measured_delta`.
Six inputs by digest and ancestry, **15 panels × 9 methods**, rebuilding
membership and prices from R106. Matched-row estimates, ties, strict
sign/magnitude floors, ρ and 10,000-draw paired gap intervals using
first-seen problem order (seed 20261216), sorted UID sensitivity (5105).
No data refit. All-method E vs zero UID gap [−.09655,+.02323], no-950
[−.05070,+.04360]. STRUCT split R107 unchanged. M4's degenerate UID
interval is not independent replication.

**D.** The incremental `ws_SQ` contrast is only three historical rows:
`mbc1f81d0d0`, `mcf75b74273`, `m01683b15b5`. Error .02508 standalone
stealing, .02123 all vs .00197 zero. All vs zero UID gap
[−.00545,+.01926]. Just one resolved, correct sign but magnitude missed.
The nine-row queue family (.04636 all vs .06563 zero) includes DP
references and does **not** isolate stealing. No recommendation to
enable this feature.

## R120 — a parallel split cannot have an empty SK region [resolved R123]

**R.** Built the product candidate at `79465d72e37` from the two trees
in isolation (CPU model, §8 build recipe). The Python extension test
and R83/R87/R88 controls pass, stock unchanged on the witness. Run
`tools/codex_review_product5.py 79465d72e37 BUILD --witness` with
that build directory. `setup` from `tools/codex_review_stride5.py`;
gfx942 half TN 128×128×256 MT64×64 DU32 MI16³ occupancy 1, static SK3,
grid 8, parallel reduction, fixup enabled. **Four** semantic SK tiles
(also the implicit setting) give 8 partial writes + 8 reads, 262144
bytes, 17298.371262 modeled cycles. Each of `sk_tiles=0`, `dp_only=True`
or both is accepted at **zero** reads/writes/bytes, 16535.424627 cycles.
Not a device performance claim. DP-only with tree and grid 3 remains a
coherent positive control: two rounds, zero partial bytes.

**V/D.** `79465d72e37:O/src/origami/gemm_extensions.cpp:382–395,416–430`
checks grid divisibility but sends a zero region down the unsplit path.
`O/src/origami/streamk.cpp:launch_partials` accounts for parallel parts
first. `T/src/ContractionSolution.cpp:8321–8336` chooses the dedicated
parallel packing; `T/src/StreamK.cpp:27–43` stores **grid/tiles = 2**
in `split.args.skTiles`, *not* the count of tiles being split. Never
copy this raw word to the `sk_tiles` **region** field. Reject conflicting
DP-only/empty metadata in the opt-in product API; do not alter frozen
results. All 38 `parallel` historical endpoint descriptions (including
DP) omit those overrides (`009712c7438:graph/origami/switched.json:rows`,
`tools/graph_origami/extensions.py:resolved_launch`). The static parallel
counter case uses all tiles (`79465d72e37:tools/origami_ext/dispatch.py:171–183`).
No change to measured evidence indicated. Sent, acknowledged in
`9a39eb47abd:sessions/codex-origami-ext/STATUS.md`.

## R121 — preregistered high-demand follow-up [P]

**V.** `9a39eb47abd:graph/origami/replication-plan.json:cases,scope`
SHA-256 `7be58991c24c7b70cab545f0b8ab8d603ce86be084e88731e96e326789101b03`.
`graph/edits/codex-origami-ext-replication.json:predicted_delta` freezes
isolated service +13.92, +28.78, +27.59, +12.94, +13.42, +12.94% in R118
pitch order, padded and compute-dominant predictions zero. This is the
one exploratory follow-up. `tools/origami_ext/replication.py:design,level`
retains S4 `contrast,level` with all three pitches per size. Private
traversal, not unchanged ISA. `replication.cpp:private_reader,experiment`
retains four timed calls per slot including at 256 MiB. Require the twelve
source pins, unchanged service priors, six zero-math signal gates for
the qualitative control and separate per-size exposure eligibility. No
new coefficient, GEMM price or selective exclusion. R118 precedes this
review; target freeze, not reviewer timestamp, governs acquisition.

## R122 — six new private controls resolve; neither exposure estimate does [verified]

**R.** `tools/codex_review_exposure5.py 8501dd8690b --replication`,
then the same command without the flag for S4. Target registration
`9a39eb47abd` at 21:45:48 PST → recorded 21:46:05–19 → `5525990ef7f`
at 21:47:37 on December 16, 2026. `graph/origami/replication.txt:1–1624`
binds the UTC interval, plan digest, device, **108** validation markers,
**1,512** slots and final idle status. All twelve source digests match.
Checked float round trips using **four** launches even at 256 MiB,
block/arm order, SD, within-arm repeat floor, signed gap less absolute
pad gap, dominance and admission against `graph/edits/codex-origami-ext-replication.json:measured_delta`.
The native `tools/origami_ext/replication.py:reduce_slots` and S4 reducer
each reject 10/10 corruptions. Native CLI agrees, three target
`tools/origami_ext/test_replication.py:Admission` tests pass. No reviewer
acquisition or independent attestation of the local image or clocks.

**R.** `tools/codex_review_exposure5.py:replication` reconstructs all
six S3 geometries, start-bin priors (R92, not step averages), padded
zeros and unchanged `371a329f7b6:graph/origami/constants-ext.json:address_phase`.
In R121 order, aligned vs spread no-math medians **+117.699, +44.501,
+22.649, +24.938, +14.346, +12.116%**. All six positive controls pass.
Descriptive only: across these six contrasts rank ρ .522; median absolute
log error .07026 vs .21340 zero. A +13.925% isolated-service prior for
+117.699% measured at 2 KiB is a large miss. Same calibration geometries,
pitch and size confounded, one acquisition, no independent kernel sample:
not a coefficient replication, CI for transfer, or GEMM win.

| size | eligible extra FLOP/B | signal at eligible pitches | median gap / no-math median gap (pitch order) |
|---|---:|---:|---|
|32 MiB|16|2/3|.294, .518, .453|
|32 MiB|128|0/3|−.016, −.105, .012|
|256 MiB|128|3/3|1.521, 2.432, .956|

**D.** At 256 MiB, 16 FLOP/B fails dominance 0/7 at each pitch;
128 passes 7/7 at all three, yet the gap grows at two. The strict
zero-gap prediction fails on this proxy and a single **partial**
exposure fraction fails its own bounds. At 32 MiB the signal gate
fails. Keep both estimates **null**, not zero. R118 safeguards satisfied:
one exploratory publication after S4, no changed forecasts, no dropped
geometries, S4 null intact. No further reader choice or inference about
physical overlap. Sent to steering and extension.

## R123 — the product guard refuses inconsistent launches [verified]

**R.** Rebuilt `8501dd8690b` using the R120 isolated CPU recipe. Ran
`tools/codex_review_product5.py 8501dd8690b BUILD` and repeated the
`79465d72e37 --witness` check with its own build. Zero of four invalid
cases accepted now, including the packed factor. Implicit and explicit
four-tile launches still give **17298.371262259127** modeled cycles and
262144 partial bytes. DP-only tree still valid. `O/src/origami/gemm_extensions.cpp:schedule`
now requires `region == tiles` for static parallel reduction, with
`O/tests/test_gemm_extensions.cpp` and `O/README.md` covering that
contract. No price for invalid states; no retest of exposed outcomes.
The extension's `bindings/python/rocm-origami/tests/test_gemm_extensions.py:test_opt_in_estimate`
and the reviewer's stock, pitch and split-Y controls pass. R120 cleared
and sent. No device-performance or shipping recommendation.

## R124 — S7.2: reconstruct the product series without the local ref [verified]

**V/R.** `6996dcc3282:notes/claude-steer.md:§S7.2` asked for a final
product check. `14ccb8ecc1a:handoff/origami-mechanisms.md:10–32` names
the **local-only** `pt/handoff-origami-mechanisms` at `d4a29fdb585`.
This is not a fifth published branch. The extension session was authorized
to push only its own branch (`orchestration/specs/codex-origami-ext.md`).
Its published product files suffice to reconstruct the series. Starting
at `9adc6cf7502`, `tools/codex_review_release5.py:SERIES,replay` applies
the native, binding, test and doc subsets from `79465d72e37`, then the
three-file R120 fix from `8501dd8690b`. A second scratch index applies
the five actual `git format-patch` messages. **All five full trees match
at each step**, not just the final diff. Eleven product paths total;
final tree `54512f4ce1d260f0d553016067d6905f6db3d199`. No research files,
transient paths or unrelated parent in that local series. A downstream
packager needs the fifth patch, not just the initial feature commits.

**R.** `tools/codex_review_release5.py:publications,origami_history`
checks status, base, fixed graph and measurements, paths, messages and
newly reachable blobs. `tools/codex_review_pub4.py:patterns` flags a
broad domain twice in each Origami history. Both are the **same unchanged
public documentation line** from `9adc6cf7502:O/README.md:115` in two
README revisions, not machine names. No other matches. Four published
hipBLASLt series still pass R77, R79–82 (4/24/24/25 expected paths in
swizzle/cap/E1g/transpose order). No change in the interpretation of
the gates, performance evidence, prerequisites or ABI costs.

**R.** Independent x86-64 Release builds of `git archive` of `O/` at both
ends of the series: ROCm 7.2 AMD clang 22, `cmake -S shared/origami -B build`
with ROCm prefix, `GPU_TARGETS=gfx1201`, shared and OLC on, testing, NN and
fetch off; `cmake --build build --target origami -j2`. `size -A -d`,
`stat -L` and `nm -D --defined-only` on `build/liborigami.so`:

| bytes | product base | product tip | change |
|---|---:|---:|---:|
| .text | 547240 | 567304 | +20064 |
| .rodata | 19136 | 19696 | +560 |
| file | 825576 | 851528 | +25952 |

One new strong function and four weak symbols, none removed. Text and
exports agree with the handoff `:41–45`. My read-only data and file
**deltas** are both 16 B smaller. Treat sizes as build-specific: even
the source directory appears in the binaries (`readelf -p .rodata`);
I did not isolate the cause of those 16 B. Not an ABI or runtime test.
The note reports 249 CTests with OLC and 223 native cases without; these
are the author's counts, not a second run by this reviewer.

## R125 — S7.2: stock really is the default [verified]

**V.** In `8501dd8690b:O/include/origami/gemm_extensions.hpp:mechanisms_t`
the four switches default to false. `O/src/origami/gemm_extensions.cpp:465–475`
returns the stock result unchanged when they are off, including the finite
refusal sentinel. `O/src/origami/gemm.cpp:memory_latency_impl,tile_latency_impl`
take an optional model, supplied on the new `detail::price_tile` path.
No change to the shipped kernel, dispatch or default ranking policy. The
OLC source stamp does change with the sources (`O/CMakeLists.txt:250–290`);
that is provenance, not a cost estimate.

**R.** Both shared objects give identical R83 results. The R123 isolated
OLC-off Python build has both source trees at `14ccb8ecc1a`. Checked the
manifest, actual binding path, registered recipe, UID/index, closure and
input digest for each endpoint (`tools/codex_review_product5.py:frozen`);
fed the **sealed launch**, not a new choice, to each registered switch.
`009712c7438:graph/origami/{switched,fresh-predictions}.json:rows`:
339 cases, 95 excluded before pricing, **488 endpoints**. Default equals
stock on all 476 finite and 12 refused endpoints. All **3,234 finite
non-stock prices**, six additional refusals and **1,334** saved diagnostic
vectors reproduced exactly. Supplying the pre-fix build at the new pin
fails the tree check. The historical R120 negative control still reproduces.
No new outcome join, coefficient, GPU work or timing. Results recorded in
`graph/edits/codex-review-5-origami.json:measured_delta.product_replay`.

**V/D.** S7.2 is satisfied. `14ccb8ecc1a:handoff/origami-mechanisms.md:3–6,54–85`
says to keep stock. It distinguishes a single strided calibration from
the exploratory private control, labels demand dependence a hypothesis,
retains both exposure nulls, reports the M4 direction failure, limits the
split result to problems, and does not turn strict norms into USO bits.
Replay equivalence establishes that the product represents the experiment,
**not** that the experiment established an accurate price.

## R126 — final verdict and CPU replay

**D. Keep the incumbent and the stock default. Do not enable or rank
production edits from these estimates.** The graph can check closure and
explain modeled work, but graph + Origami did not beat predicting no
change on the general test. R90's stock-only frame has 204 E rows; below
use the **203 common rows** for the comparison. Entries are median absolute
log latency-ratio errors, one vote per problem, not speedups. CIs are the
registered paired 95% intervals for combined minus zero (`b002ffea126:graph/origami/switched-scores.json:panels`;
R106 gives the independent seed and R119 the UID sensitivity).

| frame | combined | zero | gap CI | rank ρ | resolved signs correct | resolved magnitudes correct |
|---|---:|---:|---:|---:|---:|---:|
| E, 55 problems | .02528 | .02260 | [−.01161,+.01558] | .421 | 48/88 | 5/70 |
| F, 9 fresh problems | .01315 | .01315 | [−.00016,0] | .730 | 2/2 | 0/2 |
| STRUCT split, 16 problems | .11974 | .39709 | [−.55889,−.03267] | .897 | 12/15 | 2/15 |
| M4, 3 cap problems | .12353 | .09076 | [−.01780,+.03288] | −1 | 0/2 | 0/1 |

* **Support and mechanism.** Matched stock E error .03481. F's two
  direction hits are one kernel; neither magnitude is close. The split
  advantage does not survive the nine-UID sensitivity [−.585,+.007] or
  establish superiority to P3 (R104, R107). The frozen model attenuates
  traffic through the prologue on F and gets M4 wrong despite exposed
  memory (R111). Work counts are not service validation: gfx950 fabric
  and busy 0/11 each, gfx942 primary refused (R110, R116). No exposure
  coefficient, steal benefit, kernel substitution or dispatch change.
* **Chronology and separation.** Forecast before outcome join is not
  forecast before measurement on retrospective data. F passes the known
  exposure screen (R94) and recorded chronology (R103), with the documented
  interruption. Read S7.0's probe-order statement subject to **R95**:
  pre-acquisition order of the early local probes is operator-attested;
  Git proves pre-publication order only. That limitation is explicitly
  accepted in `afa480b82b3:notes/codex-origami-ext.md:Provenance`. No
  evidence of fitting on the evaluation panels or selecting kernels found.
  Do not reuse E, F, STRUCT, M4 or the probes as fresh evidence for a
  revision. S6.3 is exploratory, not a second calibration (R118–122).
* **Corrections closed.** Handoff `3957e17864a` (R70–80, R82): accepted
  cap coverage limit and rebuild requirement; 30/30 on the tested column
  gates does not make 2/7 within-tolerance intervals general parity.
  Steering `6996dcc3282` (R71, R74, R78, R89, R96, S7.1): D1 fit withdrawn,
  D2 unsupported on E, D3 fixed lookup only, D4 checks passed. Main
  `c2ef95b09fc` (R97, R101–111, R114–117): no menu has two observed
  choices. Extension `14ccb8ecc1a` (R85, R87–88, R95, R99–100, R105,
  R110–113, R116, R118–125): guards repaired, failed evidence retained
  as failed. No outstanding correction or new acquisition requested.

**R. Replay from `polymorphic-tensile/` after fetching the fork.** The
default release check needs only fetched Git objects. `--local-series`
additionally verifies the actual local Origami ref. Use a new `BUILD`
directory for the optional native check. The other reviewer scripts and
historical fault witnesses remain available at the pins cited above.

```sh
export PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1
export ROCR_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES=-1
tools/codex_review_release5.py
tools/codex_review_transfer5.py 3957e17864a
tools/codex_review_receipts5.py 3957e17864a
tools/codex_review_closure5.py 6996dcc3282
tools/codex_review_switched5.py c2ef95b09fc
tools/codex_review_terms5.py c2ef95b09fc
tools/codex_review_effects5.py 14ccb8ecc1a
tools/codex_review_counterguard5.py 14ccb8ecc1a
tools/codex_review_counters5.py 14ccb8ecc1a
tools/codex_review_exposure5.py 14ccb8ecc1a
tools/codex_review_exposure5.py 14ccb8ecc1a --replication
bash tools/graph_origami/build.sh "$BUILD" "$(git rev-parse 8501dd8690b)"
LD_LIBRARY_PATH=/opt/rocm/lib tools/codex_review_product5.py 14ccb8ecc1a "$BUILD" --frozen
```
