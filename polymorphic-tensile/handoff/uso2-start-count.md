<!--
Copyright Advanced Micro Devices, Inc., or its affiliates.
SPDX-License-Identifier: MIT
-->
# Handoff: keep the shipped StaggerU start count in column-only USO (uso=2)

Branch: `pt/handoff-uso2-start-count`, based on `polymorphic-tensile` `2ee83fea517`. It has eight
commits:
1. `feat(tensilelite)`: the start-count rule;
2. `test(hipblaslt)`: its gtest;
3. `docs(polymorphic-tensile)`: this note;
4. `docs(polymorphic-tensile)`: refinement that bounds the parity claim;
5. `docs(polymorphic-tensile)`: refinement that scopes the faster-than-StaggerU-on cells;
6. `fix(tensilelite)`: grouped launches keep the unlowered StaggerU (single-problem scope);
7. `test(hipblaslt)`: the grouped case in both orders, and each guard on its own;
8. `docs(polymorphic-tensile)`: this note, updated for 6 and 7.

Upstream, 1, 2, 6 and 7 are the code series; 3, 4, 5 and 8 are this note's history. Squash 6 into
1 and 7 into 2 if the reviewer prefers one implementation and one test commit.

Research record: `polymorphic-tensile/notes/uso-col-parity.md` on `pt/uso-col-parity` (grouped
launches in section 8). Graph records: `graph/edits/uso-col-parity-e1-keep-start-count.json`,
`graph/edits/uso-col-parity-e1g-grouped-single-problem.json` and
`graph/patterns/uso2-keep-start-count.json`.

## What it changes

**Depends on** the column-only USO mode (descriptor value 2, from `pt/uso-column-mode`, already in
`polymorphic-tensile`). Upstream, that series must land first.

That mode keeps StaggerU and the stride shift but pins `StaggerUMapping` to 0. The K-start offset
then depends on the M tile alone, so every column of D is summed in one order. When the shipped
mapping was 1 (the N tile drives the offset), that re-aim also changes how many distinct K starts
the launch has:
- S = min(SU_eff, number of driver values), where SU_eff is the device clamp of StaggerU in
  `KernelWriterAssembly.py declareStaggerParms`;
- shipped: S_ship = min(SU_eff, tiles1);
- column mode: S_col = min(SU_eff, tiles0).

On short-K or narrow-N launches, S_col is much larger than S_ship. Example: pin 10555 at 512 tokens
goes from 2 starts to 32, and that costs up to +11.5%.

The change is in `tensilelite/src/ContractionSolution.cpp`, `calculateAutoStaggerU`, in the uso=2
branch. It is host-only and keeps the same kernel. The rule is in the shared host path, so it
applies on every architecture; the evidence below is gfx1201 only. It applies when the shipped
mapping is 1 and SU > 1, and the launch is:
- a single problem (`calculateAutoStaggerU(..., singleProblem = true)`, the default; grouped
  launches pass false, see below);
- non-persistent;
- without fused A2A;
- a single summation index;
- K % DepthU == 0;
- GSU <= 1 (explicit or auto).

In that case it computes S_ship and S_col with the device clamp and sets
`StaggerU := ceil_pow2(S_ship)` when that is ≥ 2 and below S_col. The re-aim to mapping 0 follows,
unchanged. The driver stays the M tile, so the column clause holds by construction. Only the
internalArg0 StaggerU byte changes: for example, 0x01200001 becomes 0x01080001 on the fp8 kv-512
cells, and 0x02200001 becomes 0x02020001 on 10555/10614 at 512 tokens.

**Grouped launches keep the merged re-aim.** A grouped launch packs one stagger triple for every
member: `calculateGroupedAutoStaggerU` is called once, and the per-member device user arguments
have no stagger field. A value fitted to one member therefore applied to all of them, and it
followed member order. In the reviewer's case (M1024 K4096, MT64x64x128, SU32, shift 1, members
N128 and N512), the group packed StaggerU 2 when N128 came first and 8 when it was reversed, and
the N512 member got 2 starts where its shipped launch has 8. An off member re-aimed by the group
was hit the same way. Host sizes are also not exact in grouped launches: the fixed-MK grouped
client (`clients/bench/src/client_groupedgemm_fixed_mk.cpp:720-746`, `kernelUpdateN` at `:664-673`)
gives the host placeholder N values and writes the real ones on the device. So the grouped helper
now passes `singleProblem = false`, and a column group packs mapping 0 with the unlowered StaggerU
and shift:
- the result is the same in any member order and needs no member sizes;
- each member launches its plain re-aim count min(SU_eff, tiles0) from its own runtime sizes;
- that is at least the count the rule gives the member alone, because the device count never
  falls as StaggerU rises.

A two-sided member still zeroes the group, and an all-off group still packs the shipped triple.

Rounding is up, not down. Too few starts measured costlier than too many (10132: 16 -> 8 starts
was +8.27% in uso-fp8-r2), so the rule never creates fewer starts than the shipped launch.

On the gfx1201 logic, the rule fires on 2,723 of 250,104 size entries. That is a static estimate
(auto GSU scored as 1), all in the class where S_col > S_ship ("over"). Entries are left on the
merged behaviour when:
- S_col <= S_ship ("equal" and "under"; under is a structural wall, below);
- S_ship = 1;
- the shipped mapping is 0.

## Evidence (local gfx1201 workstation, RX 9070 XT, ROCm 7.2)

All timing and bitwise evidence below is for single problems. Grouped launches are covered by
host-only checks (Tests) and were not timed.

**Bitwise.** Column gate: wide fill, alpha 2^-10, 3 repeats, on exactly the timed solutions.
- uso=2 with this change is column-uniform on all 10 cells, with no non-finite outputs.
- The D digest equals the merged uso=2 digest wherever the launch word is unchanged (10132 ×2 and
  gate128). On gate128 it also equals StaggerU-on.
- Records: `~/pt-data/uso-col-parity/gate/gate_col_<cell>_{OFF,COL,E1}.txt`, summarised in
  `data/uso_col_parity_ab_summary_gfx1201.csv` rows 2-11 (digest columns) on `pt/uso-col-parity`.

**Launch words** equal the committed predictions on every arm. They were probed twice: through
hipblaslt-bench under `TENSILE_DB=0x8040`, and through the timing harness's own probe.

**Performance.** In-process ABBA palindromes, 15 rounds, 9 processes per library.
- Columns: COL = merged uso=2, E1 = this change, OFF = StaggerU-on (uso 0, the shipped launch).
- Source: `data/uso_col_parity_inproc_summary_gfx1201.csv` rows 2-11 on `pt/uso-col-parity`.
- tol = the per-cell A/A floor, at least 0.3%.

| cell (tokens 512 unless noted) | merged uso=2 vs StaggerU-on | **this change vs StaggerU-on** | tol |
|---|---:|---:|---:|
| fp8 f8/f8 kv (9468) | +1.43% | **+0.28%** | 0.71% |
| fp8 bf8/bf8 kv (1514) | +1.47% | **+0.37%** | 0.67% |
| fp8 f8/bf8 kv (7886) | +1.37% | **+0.47%** | 0.59% |
| f16 llama3-70b gate/up (10555) | +11.54% | **-0.23%** | 1.44% |
| f16 llama3-70b q (10555) | +4.38% | **-1.37%** | 1.24% |
| f16 llama3-8b q (10555) | +2.25% | **-1.29%** | 0.45% |
| f16 llama3-8b kv (10614) | -2.85% | **-1.85%** | 0.74% |
| f16 10132 kv 2048 tokens (not changed) | +0.90% | +0.09% (same word as merged) | 0.66% |
| f16 10132 kv 8192 tokens (not changed) | +6.16% | +5.62% (same word as merged) | 0.62% |
| f16 gate128 heuristic 10475 (not changed) | +0.02% | +0.05% | 0.40% |

Over the 7 changed cells, the geometric mean goes from +2.72% (merged) to **-0.52%** vs
StaggerU-on. No point estimate is slower than StaggerU-on beyond its tolerance. This is parity
within the declared tolerance, not equivalence. Per-process rank intervals (ranks 2..8 of 9,
`data/uso_col_parity_inproc_intervals_gfx1201.csv`) show:
- a small residual cost likely remains on fp8 f8/f8 [+0.11, +0.70]% and f8/bf8 [+0.38, +0.74]%;
- 70b-q, 8b-q and 10614 are faster than StaggerU-on (intervals below 0).

**Grouped launches (host-only, CPU; the launch-word re-probe under gpu-lock).**
- The reviewer's probe `codex_review_grouped.sh <commit> --caps` exits 1 at `4280dfdf3f8` (shared
  StaggerU 2 or 8, depending on order). With this change it exits 0: (0, 32, 1) in both orders,
  and (0, 0, 0) for the mixed strict controls in both orders.
- Its 3x3 mode grid is all safe, and identical before and after.
- The ten timed cells' launch words, re-probed with the rebuilt library, are byte-identical to the
  committed E1 words (40/40), so single-problem launches are unchanged.
- No grouped launch could be run on the GPU: hipblaslt-bench finds no grouped solution for f8 or
  f16 at this geometry on the gfx1201 library, even at uso 0.
- Records: `~/pt-data/uso-col-parity/e1g/`; `notes/uso-col-parity.md` section 8.4.

## Costs

- **Device:** none. Same kernel and code path; one internal-arg byte differs.
- **Host:** one `calculateGrid` and a clamp loop of at most 8 steps in `calculateAutoStaggerU`, only
  for single-problem uso=2 launches with shipped mapping 1. Grouped launches skip both.
- **API:** `calculateAutoStaggerU` gains a defaulted fifth argument, `singleProblem`. Existing
  callers compile unchanged; the library ABI changes, as with any new argument.
- **Lost gains:** on 10614 (MT64x256) the merged uso=2 was 2.85% faster than StaggerU-on; with this
  change it is 1.85% faster (1.0 pp given back).

## Limitations

- **The under class is untouched.** Where tiles0 < S_ship, no column-safe K-start stagger can
  restore S, because any M-tile-only order has at most tiles0 rotations. 10132 at 8192 tokens
  keeps +5.6%, and this change launches the same word there. Closing it needs a kernel change (an
  in-kernel two-phase K walk, notes section 5), not a parameter.
- **Not covered:** GSU > 1, persistent/stream-K, multiple summation indices, K % DepthU != 0, and
  fused A2A keep the merged behaviour.
- **Grouped launches do not get the recovery.** A column group keeps the merged uso=2 word, so its
  over-class members pay the merged over-spread. For single problems that gap was +1.37..+1.47%
  vs +0.28..+0.47% on fp8 kv-512, and +11.54% vs -0.23% on 10555 70b gate/up, both against
  StaggerU-on. No grouped launch was timed. The reviewer found no evidence that shipped grouped
  launches hit this case. The no-under-spread claim holds per member, against the start count the
  rule would give that member alone. It is not a claim of parity with StaggerU-on for grouped
  launches. An off member that shares a launch with a column member is re-aimed to mapping 0 by
  the merged column-only rule, so like a column member it can fall below its shipped count in
  the under class.
- **Measured on gfx1201 only** (RDNA4, warm cache, WSL). The 10132 kv2048 column cost depends on
  the operating point (+8.27% in an earlier session, +0.4..+0.9% here). The process-per-slot
  hipblaslt-bench A/B is too noisy for 1-2% effects on this machine: its identical-launch controls
  missed their floor.
- **Some cells run faster than StaggerU-on with this change, but not all.** At equal start count,
  driving the stagger by the M tile instead of the N tile was faster on 70b-q, 8b-q and 10614 (point
  estimates, this workstation's clocks). It tied on 70b-gateup, the same kernel as 70b-q. An
  independent study corroborates the 70b-q gain and the 70b-gateup tie, but is noisy on 8b-q. The
  mechanism is not established (hypothesis: lockstep reads of the shared A panel). Treat these
  numbers as host-timed results on these cells, not as a generalization.

## Tests

- `clients/tests/src/row_uniformity_gtest.cpp` `UsoColumnOnlyKeepsTheShippedStartCount` (CPU,
  host-only; `pre_checkin`). It pins the launch fields for the over case
  (1024x512x4096, MT64x64x128 -> SU 8, mapping 0). It also covers:
  - mode 0 and mode 1;
  - N = 320 / 448 (non-power-of-two tiles1, rounded up), N = 960 and 2048 (no change);
  - M = 256 (under);
  - N = 64 (tiles1 = 1);
  - K = 512 (clamp);
  - explicit GSU 2;
  - K % DepthU != 0.

  Each remaining guard is then toggled on its own from the firing case and restored, and the
  firing value is re-asserted after each one:
  - shipped mapping 0;
  - persistent (DataParallel);
  - fused A2A;
  - automatic GSU resolving to 2 (with explicit GSU 1 still exact);
  - two summation indices;
  - `singleProblem = false`.
- `UsoGroupedColumnStaggerIgnoresMemberOrder` (CPU, host-only; `pre_checkin`) uses the reviewer's
  geometry (M1024 K4096, MT64x64x128, SU32, shift 1, mapping 1, GSU 1, members N128 and N512,
  both individually admitted). It asserts:
  - alone, the members keep (0, 2, 1) and (0, 8, 1);
  - grouped, they pack (0, 32, 1) in both orders;
  - mixed strict controls {2, 1} and {1, 2} pack (0, 0, 0);
  - mixed off {2, 0} and {0, 2} pack (0, 32, 1);
  - all off packs the shipped (1, 32, 1).
- The existing `UsoGroupedMixedModesTwoSidedDominates` passes unchanged.

All 26 `RowUniformityStreamKRejection_pre_checkin` tests pass with this change. Across
`RowUniformity*`, 112 tests pass, 45 are skipped (MX FP6 selection, not on gfx1201) and none fail.
The first start-count test fails on the merged library (no start-count rule), as intended. At
`4280dfdf3f8`, the reviewer's grouped probe has one failing row (N128 first, shared StaggerU 2)
and exits 1.
- Research-side checks: `tools/uso_col_parity.py selfcheck` (rule invariants; 0 failed) and the
  fail-closed evidence readers with their mutation tests (`tools/uso_col_parity_inproc_test.py`,
  55 cases). The reviewer's `codex_review_e1reader.py` accepts 0 of 30 damaged reports.
