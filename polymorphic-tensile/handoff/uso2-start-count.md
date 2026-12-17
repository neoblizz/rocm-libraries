<!--
Copyright Advanced Micro Devices, Inc., or its affiliates.
SPDX-License-Identifier: MIT
-->
# Column-only USO: keep the shipped number of K starts

**Candidate for guarded checks, not a default.** `pt/handoff-uso2-start-count-r9`:
[common mode 2, reset and grouped reference](column-mode.md) through `61f681ea6d0`, then
`79ce955c9b5` (host) and `156bbf1b7e8` (tests). Alternative to the band
cap. Where both produce `0x02020001`, count one edit and one recovery.
On MI300X, first [check whether OFF already protects columns](preserved-axis.md)
when the caller cares only about duplicate columns, not an explicit USO mode.

**December 17 refresh, `5ecc792883c` → `156bbf1b7e8`.** Only the shared
grouped test changed, not the host. [Rebuilt hosts](../notes/codex-handoff9.md#mi300x-replays)
reproduced the 16 MI300X transcripts including D hashes and all 30 local
receipts below. On gfx1201, 25 focused client tests passed, two skipped;
43/43 store tests passed. Release host `.text` grew by 416 B over the
shared reset prefix. No new timing. See
`graph/edits/codex-handoff9-refresh.json:measured_delta.r9.series.uso2-start-count`.
Both local skips passed on gfx942; the [grouped check](column-mode.md)
had no stagger and cannot qualify the cap.
The [phase 8 check](../notes/codex-handoff9.md#what-phase-8-qualifies)
found no protected-axis breaks across 2,002 MI300X incumbents. On gfx1201,
391/391 active f32 drivers **broke**. This motivates checking the driver,
not rolling out a cap: phase 8 compared OFF and USO1, not E1g.

**Change.** Driving K rotation by the M tile instead of the N tile can
turn two distinct starting addresses into 32. For single problems with
shipped mapping 1, compute both counts as min(device-clamped StaggerU,
driver tiles). If the shipped count is at least two, round it **up** to a
power of two; lower StaggerU only if that reduces the column count.
The driver stays on M. The guard requires one summation, whole DepthU
steps, no persistent or fused A2A path and resolved GSU ≤1. A group
shares one word and can change sizes on device. Never size its stagger
from one member: keep the full column re-aim, or zero it for a strict
member. See `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:calculateAutoStaggerU,calculateGroupedAutoStaggerU`.

**Bitwise check.** Clean Release tip, gfx1201, ROCm 7.2.0:
[30 launches](../data/codex_handoff_columns_gfx1201.csv) (rows 2–31),
three per input. Every replicated column matched column 0 **byte for
byte**, with finite outputs, correct index, UID, kernel, grid and words.
Full D hashes matched historical E1, not necessarily OFF or plain COL.
No promise about rows. See `graph/edits/codex-handoff-qualification.json`.

**MI300X bitwise check.** On `5ecc792883c` (Release, gfx942, HIP
70226015), the mode-2 API preserved replicated columns bitwise on
**16/16** fresh FP16 incumbents. **Rows differed on all 16.** Shipped
stagger (OFF) preserved rows but failed columns on 15/16; strict USO1
preserved both on 16/16. Same kernel, actual argument packets and
build throughout; no manually flipped driver. Eight TT and eight NT
single GEMMs, GSU1, natural strides, zero-valued bias. Four exact caps
(8 starts), four rounded (7 → 8), eight re-aimed without lowering SU.
This qualifies these inputs only, not the cap in isolation. See
`graph/edits/codex-detaxis-column.json:arms,measured_delta.column` and
`6eb689764c5:graph/detaxis/column-raw.json:attempts[0:16]`.

**MI300X time: no measurable USO1 slowdown to recover.** On these 16
incumbents strict USO1 protected both axes, and no USO1/OFF slowdown
cleared its noise floor. The evidence for E1g here is bitwise column
equivalence, not a speedup or proof of parity. These are hot packet
replays after repeating the bitwise checks. Positive median latency
change means slower. A sign must exceed that problem's mirror-noise
floor; a magnitude must exceed twice the floor.

| Comparison | Median change | Median floor | Signs over floor | Magnitudes over 2× floor |
|---|---:|---:|---|---:|
| E1g / OFF | −0.213% | 2.524 pp | 1 slower, 15 unresolved | 0/16 |
| E1g / USO1 | −0.193% | 2.288 pp | 1 faster, 15 unresolved | 0/16 |
| USO1 / OFF (context) | +0.095% | 2.444 pp | 1 faster, 15 unresolved | 0/16 |

Review the two E1g differences above one SD: TT index 2876 (re-aim
only) **+2.061% vs OFF** and TT index 2366 (exact cap) **−1.688% vs
USO1**. Neither measures the cap against plain re-aim. No host latency
or fixed-clock claim. See [D13](../notes/codex-detaxis.md#d13-mi300x-cost-of-column-mode),
`graph/detaxis/score.json:rows[0:16],summary` and
`f9cf8b7b104:graph/detaxis/time-raw.json:attempts[0:16]`.

**No new gfx1201 timing.** The [local screen](../notes/codex-detaxis.md#d15-result-no-eligible-local-key)
found no fresh FP16 TT/NT GridBased key with multiple N-driven starts.
The following measurements are historical, not a replication of the
MI300X panel.

**Historical time on gfx1201.** A = shipped
StaggerU-on, COL = plain column re-aim, E1 = lowered single-problem
word. Positive latency change is slower. `db6dd744142:data/uso_col_parity_inproc_{summary,intervals}_gfx1201.csv`,
identical row numbers in both. Nine processes/library, 15 palindrome
rounds per process. Brackets are ranks 2–8 of 9 (nominal 96.09%); floor
is max(three A/A estimates, 0.3%).

| Row | Pin / M×N×K | COL/A % | E1/A % [interval] | Floor pp |
|---|---|---:|---|---:|
| 2 | 9468 / 1024×512×4096 | +1.425 | +0.280 [+0.108,+0.703] | 0.709 |
| 3 | 1514 / same | +1.473 | +0.373 [−0.054,+0.670] | 0.665 |
| 4 | 7886 / same | +1.368 | +0.468 [+0.376,+0.743] | 0.595 |
| 8 | 10555 / 28672×512×8192 | +11.543 | −0.227 [−0.472,+0.994] | 1.437 |
| 9 | 10555 / 8192×512×8192 | +4.381 | −1.369 [−2.410,−0.868] | 1.239 |
| 10 | 10555 / 4096×512×4096 | +2.251 | −1.290 [−1.390,−0.852] | 0.449 |
| 11 | 10614 / 1024×512×4096 | −2.848 | −1.852 [−2.331,−1.185] | 0.738 |

On changed cells, **7/7 points but only 5/7 intervals** stay below the
positive floor. Just 4/7 points (the four E1/OFF `HELD` labels) and
**2/7 intervals** fit inside ±floor. Rows 2 and 4 retain small costs,
rows 3 and 4 cross the positive floor, and 10614 gives back part of
COL's gain. Rows 5–7 do not change words;
10132 at N8192 still costs +5.619% [4.905,6.403] vs A. The original
in-process harness bound index and symbol, not UID; nine runs followed
a failed three-run control. E1/COL is a cross-library ratio, not a
paired block or a difference of percentages (`notes/uso-col-parity.md:244–288`).

**Counterevidence.** In `db6dd744142:graph/edits/codex-struct-recovery.json:edits.C1–C6`
the same two-start setting on two other f16 pins was **+1.915 to
+27.133% slower than COL**. These are forced words outside the band
patch, not E1/A, host-patch or grouped timings. Do not extrapolate the
seven cells or the graph sign across kernels (`notes/codex-review-4.md:R67–68`).

**Costs and tests.** A grid calculation and up to eight clamp steps on
the eligible host path. No extra packing, workspace, launches or device
code. The new defaulted `singleProblem` argument changes the C++ ABI
(`tensilelite/include/Tensile/ContractionSolution.hpp:calculateAutoStaggerU`);
rebuild callers. No grouped GPU performance or portability guarantee.
[Run the client tests](../notes/handoff-verification.md) including
`UsoColumnOnlyKeepsTheShippedStartCount` and
`UsoGroupedColumnStaggerIgnoresMemberOrder`. Graph pattern:
`graph-core-uso2-keep-start-count`.
