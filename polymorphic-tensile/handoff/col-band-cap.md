# gfx1201 column-only USO: cap the default at two K starts

**Guarded checks only.** `pt/handoff-col-band-cap-r9`: [column mode,
reset and grouped reference](column-mode.md) through `61f681ea6d0`, then `1d3db2aef72` (host)
and `d981f1121de` (test). Alternative to [E1g](uso2-start-count.md), not
an additive optimization. It retains the four-argument C++ stagger helper.

**December 17 refresh, `9640a3857e1` → `d981f1121de`.** Only the shared
grouped test changed. The [rebuilt host](../notes/codex-handoff9.md#workstation-replays)
matched all 18 calls below, including six bytewise column checks. The
three eligible cases emitted `02020001`; three controls kept their words.
Reproduced the +672 B host cost, 31/31 CPU and 8/8 offline tests and the
parent failure. On gfx1201, 23 focused tests passed, two skipped; 43/43
store tests passed. Both skips passed on gfx942; the [grouped check](column-mode.md)
did not exercise the cap. See `graph/edits/codex-handoff9-refresh.json:measured_delta.r9.series.col-band-cap`.
The [phase 8 rule](../notes/codex-handoff9.md#what-phase-8-qualifies)
had no protected-axis breaks on 2,002 MI300X incumbents; 391/391 active
f32 drivers **broke** on gfx1201. This is OFF/USO1 evidence, not a test
of two starts or a reason to widen this guard. No new timing.

`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:useTwoTileColumnBand,calculateAutoStaggerU`:
when USO=2 removes the N-tile driver, the existing M-tile rewire can turn two
K starts into 32. Keep the column-safe driver and limit the mask to the local
WGM band (two tiles). Argument `02200001 → 02020001` hex. No change to modes
0/1, selection, tuning or device code. Exact UID `366143595390346780` (full
index 10555, scoped 788). **Tested**: dense half TN, N=512, batch/GSU 1,
beta zero, default controls and no fused epilogue, only the three rows below.
An unknown UID falls back; the numeric index is **not** a runtime selector.

**Guard gap.** The predicate is broader than the evidence. It checks A/B/D
leading dimensions but not C or the first strides. It does not reject GSUC
or GSUWGMRR overrides. In the host helper, setting either true can leave
the cap active while packing `02028001` or `02024001`, respectively, not
the tested `02020001` (`9640a3857e1`, same file:1612–1657,2112–2134).
This is a source-level counterexample, not evidence of frontend reachability,
incorrect columns or a timing result. Tighten or qualify before adoption.

**Forced packets.** `db6dd744142`, paths under `polymorphic-tensile/`. Local gfx1201, ROCm
7.2, 2026-12-16. In `data/codex_col_square_gfx1201_controls.json`, physical
C is F (cap only), A is the shipped stagger, N is another A. Median paired
device latency, 24 complete mirrored blocks in **three acquisitions** per
row, not 24 independent sessions. Positive is slower.

|M,K|JSON lines|F/A % [sign interval ≥95%]|N/A SD pp|column gate F|
|---|---|---|---:|---|
|14336,4096|628–939|−1.480 [−2.045,−1.062]|0.956|pass|
|8192,8192|316–627|−1.297 [−1.676,−1.123]|0.703|pass|
|28672,8192|4–315|+0.034 [−0.695,+0.435]|0.862|pass|

Three fills and three repeats per arm, full byte comparisons, finite and
integer checks. The timed packet was forced through the existing fixed-arg
hook and replayed at shared addresses, **not** timed through the patched host.
The independent host transfer check uses the normal library path without a
fixed stagger (`tools/col_ring/hostcheck.py:invoke,check`). All 18 calls
matched their expected symbols, grids, packets and output hashes, including
bitwise repeated columns on each USO=2 call with the column fill.
See `data/codex_col_band_host_cap.json:2–25` (three
eligible cells) and `data/codex_col_band_host_unchanged.json:2–25` (q512,
kv8192 and gate128). The cap changes
the summation order from uncapped USO=2; only equal columns are promised.

**Separate paired host experiment (M4).** Here C means **uncapped**
column mode. `data/graph_mag2_m4_cells_gfx1201.csv:2–4`, four complete
mirrored blocks per cell through the API. F/C is the direct comparison,
not a subtraction using the earlier forced panel. Medians of ratios of
device times; host dispatch cost was not measured.

| M,K | C/A % | F/A % | F/C % | Floor pp |
|---|---:|---:|---:|---:|
| 14336,4096 | −1.5479 | +1.6447 | +1.9713 | 6.7623 |
| 8192,8192 | +6.4748 | −4.9420 | −8.6766 | 3.8043 |
| 28672,8192 | +11.4307 | +0.1996 | −11.3108 | 9.6655 |

At K8192 both F/C results beat the floor, **opposite** the small positive
p3 forecasts; K4096 is unresolved. Single nulls reach +23%. F/A ≤ +floor
is one-sided, not equivalence. M4's own replicated-column gates are
hash checks at α=2⁻¹⁰, not full byte comparisons or equality between arms
(`data/graph_mag2_m4_gate_gfx1201.csv:2–10`, `notes/graph-mag-2.md:435–548`).
On two **other** pins, six forced two-start words cost +1.915 to +27.133%
vs C (`graph/edits/codex-struct-recovery.json:edits.C1–C6`). Outside
this guard, not six tests of this patch. No extension to q512, FP8, 10132
or all two-tile inputs. Graph: `graph-core-col-band-cap`; see
`notes/codex-review-4.md:R67–68` for limits on prediction and promotion.

**Costs and tests.** No packing, workspace, extra kernel, GPU instructions or
host allocation for a new layout. The host checks eligibility and changes one
field. Local Release `size -A` on `libtensilelite-host.so.1.0`: `.text`
4,746,568 → 4,747,240 bytes (+672). [Build and run the CPU tests](../notes/handoff-verification.md).
All 31 tests in `projects/hipblaslt/tensilelite/tests/ContractionSolutionCoverage_test.cpp`
passed; `python3 -B tools/col_ring/test_evidence.py` passed 8 offline checks.
`SolutionHeuristics.ColumnBandUsesTwoStartsOnlyOnQualifiedLaunches`
fails on the old host for all three words. Not a full CI run. Recheck
before broadening the guard or updating the UID.
