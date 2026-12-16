# gfx1201 column-only USO: shorter B phase spacing on 10132

**Do not enable.** This recovered most, but not all, of the observed
column-mode cost. The residual failed the predeclared parity test. Keep
the current E1g launch. The series is an experiment for review.

**Isolated patch series** on `pt/handoff-col-transpose`, base `5c170e12a33`
with merged E1g. Review only `243b930cca9` (host) and `d02580920be`
(regression test) plus this note. The research harness is not a library
dependency. No change to the installed library or to solution selection.

`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:useShortColumnStagger,generateSingleCall`
changes two resolved arguments for one single static gfx1201 FP16 TN
1024×8192×4096, batch/GSU 1, dense, beta zero, no epilogue, no overrides,
`uso=2`, UID **366143595750346751** (full 10132, scoped 365). The UID,
not an index, guards the patch. After the column rewire there are only
eight M tiles. `WGM=1` issues them in the same order as the earlier
private 8×8 exchange. Shift 2→1 spaces their K starts 128 B apart instead
of 256 B. The graph hypothesis is that halving the span compensates for
twice as many B vector loads. Neither the tile nor the FP32 reduction
arithmetic changes, but the summation order does.

**Bitwise evidence.** Data below are in `b6ef2b61077` on
`pt/codex-col-transpose`, relative to `polymorphic-tensile/`.
`data/codex_col_transpose_gates.csv:22–27`: actual 512×128 launch,
stagger/WGM words `02200001/08010008` (E1g) → `01200001/08010001`
(patch). The patched public call used no forced mapping or stagger.
Replaying its packet gave zero differing elements against column 0 for
identical B columns on all three trials; stagger-on gave 137,472 each time.
Full D matched a same-order shift-1 WGM8 reference on exact, replicated
and general inputs. It did **not** match E1g on the latter two. Rows 2–21:
unchanged E1g packet and D on four controls. No claim of row equivalence.

**Performance.** Local gfx1201, ROCm 7.2, December 16, 2026. Mirrored
device packet replay at common addresses, 32 short locked acquisitions
per cell. Positive means slower. `data/codex_col_transpose_summary.csv`
and forecast `2722efdab34:graph/edits/codex-col-transpose-issue-lag.json`:

|kv8192 time ratio|CSV row|predicted %|observed % [sign interval]|
|---|---:|---:|---:|
|E1g / stagger-on|39|+5.946|+5.941 [5.316,6.118]|
|private transpose / stagger-on|40|+3.134|+3.902 [3.724,4.156]|
|patch / stagger-on|41|0|+0.562 [0.308,0.786]|
|patch / private transpose|42|−3.039|−3.300 [−3.457,−3.152]|
|patch / E1g|43|−5.612|−5.061 [−5.245,−4.837]|

The whole patch/on interval must fit inside ±0.479 pp (fresh A/A SD,
row 38); it does not. The second on denominator agrees (row 47).
Pairing adjacent locks after the fact gives +0.477% [−0.108,0.785]
(`181577653cf:data/codex_col_transpose_sensitivity.csv:29`). This weakens
the sign claim but still fails containment. The data do not establish
that the slowdown exceeds one SD. The shift-only control verified order,
not speed. No attribution to a single field. The public patched probe,
replay gate and timing transcripts are
`data/codex_col_transpose_gfx1201.json:12141–12199,12319–16232`.
See `tools/col_transpose/score.py` and `test_checks.py` on the research
branch for CPU replay. All runs printed a two-signal teardown warning;
live clocks were unavailable. These are pinned kernels, not heuristic or
end-to-end timings.

**Costs and tests.** Zero additional device code, instructions to implement
a permutation, tensor packing, workspace or launches. Two existing fields;
additional host predicates. Release host `.text` +1,552 B; file +1,800 B
(`notes/codex-col-transpose.md`, CPU preflight on the research branch).
From the series tip, `tools/col_transpose/build.sh handoff` then `coverage`;
run `~/pt-data/codex-col-transpose/build/handoff/coverage`. 31/31 host
tests passed. `MainKernelArguments.ShortColumnStaggerIsLocalToOneLaunch`
failed on the unpatched host for exactly the two target words at entry
and re-entry. Not a full CI run. Do not generalize to other UIDs, shapes,
architectures, overrides, grouped launches or epilogues.
