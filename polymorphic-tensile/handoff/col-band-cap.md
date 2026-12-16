# gfx1201 column-only USO: cap the default at two K starts

**Review candidate, not a fleet-wide rule.** `pt/handoff-col-band-cap` on the
fork, based on `565a7044fb6`: `c2208e89851` (host), `63e38335903` (test).
Requires the merged column-only mode. This is a narrow alternative to the
global start-count rule on `pt/uso-col-parity`, not an additive optimization.

`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:useTwoTileColumnBand,calculateAutoStaggerU`:
when USO=2 removes the N-tile driver, the existing M-tile rewire can turn two
K starts into 32. Keep the column-safe driver and limit the mask to the local
WGM band (two tiles). Argument `02200001 → 02020001` hex. No change to modes
0/1, selection, tuning or device code. Exact UID `366143595390346780` (full
index 10555, scoped 788), dense half TN, N=512, batch/GSU 1, beta zero,
default controls and no fused epilogue. Check the predicate for exclusions.
An unknown UID falls back; the numeric index is **not** a runtime selector.

**Evidence.** Paths relative to `polymorphic-tensile/`. Local gfx1201, ROCm
7.2, 2026-12-16. In `data/codex_col_square_gfx1201_controls.json`, physical
C is F (cap only), A is the shipped stagger, N is another A. Median paired
device latency, 24 complete mirrored blocks per row; positive is slower.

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
bitwise repeated columns on each USO=2 call with the column fill. On
`pt/codex-col-parity`, see `data/codex_col_band_host_cap.json:2–25` (three
eligible cells) and `data/codex_col_band_host_unchanged.json:2–25` (q512,
kv8192 and gate128). The cap changes
the summation order from uncapped USO=2; only equal columns are promised.
These are stress pins, not heuristic coverage. Do not extrapolate to q512
(null SD 1.058 pp), FP8 or 10132. Do not infer a paired F/C comparison from
separate panels. See `notes/codex-col-parity.md:376–486` and
`graph/patterns/col-band-cap.json` for the failed forecasts and both nulls.

**Costs and tests.** No packing, workspace, extra kernel, GPU instructions or
host allocation for a new layout. The host checks eligibility and changes one
field. Local Release `size -A` on `libtensilelite-host.so.1.0`: `.text`
4,746,616 → 4,747,288 bytes (+672); API timing unmeasured. From
`tools/col_ring/`: `./build.sh handoff; ./build.sh coverage`, then run the
`coverage` binary under `~/pt-build/codex-col-parity/handoff/` with ROCm in
the library path. All 31 tests in `projects/hipblaslt/tensilelite/tests/ContractionSolutionCoverage_test.cpp`
passed; `SolutionHeuristics.ColumnBandUsesTwoStartsOnlyOnQualifiedLaunches`
fails on the old host for all three words. Not a full CI run. Recheck
before broadening the guard or updating the UID.
