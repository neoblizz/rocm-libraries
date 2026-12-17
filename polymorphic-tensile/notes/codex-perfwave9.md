# Can the graph price incumbent edits across an MI300X library?

## P0. Contract, before device work (December 17, 2026)

Paths are relative to `polymorphic-tensile/` unless starting with `projects/` or `shared/`.
This is a held-out test, not a search. Predict log latency ratios on fresh
gfx942 GridBased ExactLogic entries. Positive means slower. No kernel substitution,
choice among measured variants, evaluation-set fit, or enablement decision.

**Prior evidence, not this sample.** `notes/claude-steer-8.md:S2.5,S5` distinguishes
protected axes from a visible failure on an unprotected axis. `notes/codex-split8.md:S6`
found 43/43 split directions but zero magnitudes within one mirror floor; the
comparison was to forced unsplit, not necessarily what the library launched.
`notes/codex-review-9.md:Wave 1` identifies the wrong-library, name parsing and
return-code defects. Use the serialized solution, physical main text and CPU
invocation, not tokens. Require the live first pick and compare the actual
packed launch before executing. An unsupported or mismatched incumbent is a
refusal, not permission to benchmark the next solution.

**Plan.** Reuse the wave-2 device releases and size bins
(`tools/steer8/wave2_sample.py:LIBS,size_class`), alias closure and split8
packet/ABBA methodology. Exclude prior registration as well as observed picks;
report overlap by UID, symbol digest and main text, not just by problem.
Balance input/output type, layout, size and macro tiles, without claiming a
traffic-weighted average. Freeze edits, one structural compensation per applicable
edit, endpoint cycles, comparator and gate rules before any timed launch.
Stock and extended Origami are cost oracles only, never dispatchers.

**Estimands.** Keep no-op packets separate from measured changes. SU removal
and strict USO have a common physical endpoint when all three fields clamp;
do not count aliases as independent evidence. Compare to the actual automatic
launch, including helpers. Report per-edit and stratum: calls/abstentions,
direction on resolved pairs, tied-rank Spearman, median absolute log error
against zero, resolution and recovery. Report changes even when smaller than
noise; distinguish parity from rescue of an actual loss. Hardware run policy:
`orchestration/specs/phase8-mi300x-pool.md`, `projects/hipblaslt/harness/PROFILING.md`.
The gfx1201 replication is separately assigned (`orchestration/specs/claude-steer-9.md`).

## P1. Registration [CPU, no outcomes]

`graph/perfwave9/plan.json` SHA-256 `40e4e0d3abaad6a0a6e5247bfed13d9a602661bc172eeb8f5939bd4edf51bcd7`.
`tools/perfwave9/inventory.py:index_table` binds source ExactLogic keys,
source indices and UIDs, serialized GridBased table and UID inverse, size
mapping and ELF main function bytes. No WGM, stagger or GSU is inferred from a
name. Input: the 16 plain HHS/BBS/HSS/BSS logic files of wave 2 plus all four
`S_MX_B_Bias_HAS_SAV_UserArgs` GridBased tables (FP32 storage, **XFloat32**
matrix math, not full-precision FP32 multiply). The latter were built CPU-only
with `tools/perfwave9/devices.sh` using the same generator recipe; 4,250
solutions / 2,009 generated bodies, 228.81 s. Source and image digests in
`plan.json:releases`. This is a scoped build, not the entire production dispatcher.

`tools/perfwave9/panel.py:history` starts from `tools/split8/screen.py:exclusions`
(both ledger-7 tiers, underfill, detaxis axis/column, wave-1 source and actual,
including skips). Add **all 177** split8 registrations, wave-2/3 nominal and
actual picks and the eight wave-2 smoke identities (transcript hashes and
crosswalk in `panel.py:SMOKE`). Close UID, symbol and body aliases across all
five device releases using `tools/detaxis/registry.py:expand`. Excluded:
7,319 UID numbers, 4,364 symbol hashes, 3,579 main-text hashes and 5,052
problem keys. No overlap on those four axes. Distinct is **not** unseen
tile geometry: only 286 of 778 have a new typed macro, including DepthU;
report this cut. Indices are release-local.

`panel.py:supported,candidates,select` draws one key per admitted kernel,
fixed seed 9421209. Restrict to plain static v3 GA2/GA3 kernels, automatic
or fixed-one GSU, aligned batch-one keys bounded for memory and split legality.
Within each input/output/layout cell, balance size bins, typed macro, reduction
and natural split; favor multiple starts at a tie. No timings or cost model
enter the draw. The 6,127,953 exact keys across 20 tables yield **778** unique
UIDs, symbols, bodies and problems, 386 typed macros and all nine size bins.
76 BF16 TN; 152 FP32 inputs. 410 positive SU, 402 multi-start; automatic or
fixed g=1 on 415, g=2…8 on 363. GA2 151, GA3 627. Denominators are frozen;
no replacement on refusal.

**Coordination contract.** `rows[].cell.GSU` is resolved g. For GSU compare
g to `rows[].parts` (1 if g>1 else 2), GSUC and GSUWGMRR unchanged. Test
both shipped stagger fields and USO1 as separate, explicitly paired bases;
reuse physically identical packets. Stock, native and zero are on this
orientation. `kernels[uid].recipe` is the serialized incumbent.

```sh
# From polymorphic-tensile/, two wave-2 device releases already present
export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OPENBLAS_NUM_THREADS=1
tools/perfwave9/devices.sh ~/pt-data/codex-perfwave9/f32 "$GENERATOR_BUILD" 6
python3 -B -m perfwave9.inventory
python3 -B -m perfwave9.inventory --f32
python3 -B -m perfwave9.panel       # reproduce, --write on initial draw only
```

## P2. Physical endpoints and costs [prospective, no GPU labels]

**S1 steering (12:21 PST).** Split by `int(sha256('pw9-B:'+uid)[:8],16)%4 == 0`
using the base-62 UID including `0u`. B: 193 reserved for a second predictor;
A: 585. The never-seen typed-macro cut is 218 in A and 68 in B. See
`tools/perfwave9/schedule.py:tranche,tranches` and `graph/perfwave9/tranches.json`.
No timing B before independent publication or 16:00 PST. A starts as soon
as its gate and freeze are complete. SK has a separate prospective freeze.

**Fixed edits.** `tools/perfwave9/protocol.py:endpoint,validate` checks the
serialized controls and all normalized packet bytes, including the zero bias,
pointer routing and the synchronizer on GA3. `tools/perfwave9/pack.patch`
extends split8's CPU packer. `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:calculateAutoGSU,calculateAutoStaggerU,kernelArgs,generateSingleCall,generateOutputConversionCall`
are the source of truth (host `5ecc792883c` both sides). A is the actual
automatic launch with USO off. S = strict USO1 (rows **and** columns), C =
column-only USO2 including the guarded start cap; no row-only API is
assumed. X = remove SU plus clear both dependent fields, implemented by
the same packed launch as S. G = change GSU on A, T = the same on S.
R/D/H/U are the respective WGM edits on S/C/G/T. No assembly is changed
for these runtime edits; CPU control diff, not a recompile, is tier 1.
5,668 main and 620 PostGSU CPU packets matched before live discovery.
`schedule.py:comparisons` deduplicates physical comparisons; identical
packets are gated but not timed. A=S=C on 368/778; 410 assignments differ.

**Prices.** `tools/perfwave9/forecast.py:graph_input,endpoint,native,contrast`
uses graph closure on each original recipe, stock `compute_total_latency`
in the isolated stock build plus its disabled-switch cross-check, and
`estimate_with_mechanisms` with all fixed switches and a warm launch.
`graph/perfwave9/prices.json` records the revisions, graph hash, cycles and
per-case signed deltas for stock, extension and zero. For the four bodies
with different short/long split clamps, feed the longer split's effective
stagger as a single-value proxy (11 logical endpoints). GA3 inline reduction
uses the existing tree proxy. Stock ignores the DP split and may project a
different traversal (`tools/graph_origami/backend.py:launch`); stock ties on
every edit. This is not a claim that real launches tie. The extension predicts
only nine slowdowns for SU0/USO1 (maximum +0.71%) and nine slowdowns/two
speedups for USO2. It predicts **766 slowdowns and 12 speedups** in each GSU
comparison. These are not observations.

**Recovery rule [hypothesis].** `protocol.py:recovery` uses the graph edge
`perf:WorkGroupMapping->SHARED_OPERAND_REUSE` (`tools/graph_core.py`). For
a window of L resident output tiles per domain and a band of b columns, a
rectangular footprint estimate is proportional to `MT0*L/b + MT1*b`.
Use its stationary point, rounded and clipped, with L capped at total tiles
and divided by the new split. No search. If a band cannot change traversal,
record that. `schedule.py:repair` proposes this one candidate only for a
predicted loss above **1.83 pp**, the historical split8 median mirror floor
(`notes/codex-split8.md:S6`), never a label on this panel. Below it: no
recovery needed. 558 proposals per GSU comparison, none for SU/USO.
The extension projects **zero incremental benefit on every WGM change**;
the mechanism proposes the check but the price does not predict a rescue.
Report both proposal hits and rescues of actual losses. Hit = repaired cost
versus original no worse than its own one-mirror floor, including faster;
also report two-sided parity and unconditional diagnostic WGM comparisons.

**Gate and timing rule.** `tools/perfwave9/probe.patch` generalizes the
split8 worker. Re-attest top-1 index, UID and symbol, every main/helper
grid, normalized arguments before the first launch, and identical raw bytes
thereafter. For every arm, compare every element of an exact product, repeated
rows and columns on protected axes, and full bitwise replays with two poison
patterns, including the general timing inputs; require finite nonzero output.
At-risk axes are observations, not mandatory passes. Timed: eight alternating
ABBA/BAAB blocks, four warm and 48 hot calls per slot. Use `tools/splitx/score.py:paired`:
median of block ratios, sample SD, larger median relative same-arm mirror
gap as floor. Count resolved sign above one floor and size above two, plus
max(SD, floor) sensitivity. Primary sign includes tied predictions as misses;
also show accuracy conditional on a directional forecast. Ranks use midranks,
constant rank is undefined. Include all admitted pairs for median absolute
log error, without filtering large errors. No pooling of correlated aliases.

## P3. Admission and final registration [untimed]

`graph/perfwave9/dp-gate.json:rows` (SHA `6684a0f9…`) records 778/778
incumbents (286/286 new typed macro), 5,668/5,668 passing arms. No
replacement. The initial 20-stratum wiring check was also untimed.
`tools/perfwave9/trace.py:collect,validate` reconstructs expected calls from
the frozen command, checks complete order, counts, SHA, poisoned replays,
required axes and device pin records. Two integers per successful pattern
are status and bit checksum (the second replay must match; status 10 is
allowed only for an unprotected axis). The four-device gate took 90.62 s
from release to last worker exit, 23.07% zero-use readings across assigned
GPUs at approximately 100 ms intervals. See `dp-gate.json:windows`.

**S1.1/S1.2 and R4 [before timing].** Report GA × natural g, tiles ≥304,
automatic-split sign vote and pairwise log residuals as descriptive cuts.
The 368 AG=ST comparisons stay separate between columns, never pooled.
The 11 scheduled below-threshold WGM checks per GSU contrast are diagnostics,
not proposals. A: 3,777 distinct pairs / 585 kernels (218 new); B: 1,269 /
193 (68 new). `tools/perfwave9/freeze.py:contract` incorporates prices,
tranches, staged files and gate. `stage.py:export,worker.py:check_release`
require evidence of a published peer forecast matching exactly the 193 B
IDs, including ancestry and forecast bytes, or the recorded 16:00 PST
fallback. A calibration freeze cannot release B.
