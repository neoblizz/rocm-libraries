# Can the graph price incumbent edits across an MI300X library?

**Verdict: the graph helps estimate the cost of changing GlobalSplitU
(GSU), but does not tell us which incumbents will benefit.** We tested
two disjoint panels and a separate GA2-only confirmation. No kernel
substitution, retuning or fit to outcomes. The later split-count
diagnostic reuses exposed bodies only (P20–21). Positive cost means
slower. Parentheses give the cut on previously unseen typed macro
geometries.

| Test | A+B: 778 (286) | C: 512 (96) |
|---|---:|---:|
| GSU median absolute log error, extension vs zero | .197 vs .618 (.204 vs .628) | .232 vs .598 (.245 vs .526) |
| GSU rank correlation | .787 (.836) | .800 (.800) |
| Predicted GSU gains that won | 5/12 (2/4) | 1/8 (0/2) |
| WGM rescues among real GSU losses | 0/553 (0/203) | 0/263 (0/31) |

**No automatic enablement.** SU removal and USO have no dependable
magnitude advantage over zero. On the same A+B incumbents, queue and
stealing cost estimates beat zero but sign does not beat a constant
slowdown vote: **771/778 timed (279/286 new)**. The independent nested
predictor on C missed its prespecified criterion. On D (186 fresh GA2
kernels, **0 new typed macros**) it improved magnitude but every GSU
edit lost. Within-run mirror gaps underestimate between-run drift even
on the same device. See P4, P6, P10, P15, P16 and P18. All evidence is
for the measured gfx942 regimes; these are not validated gfx1260 prices.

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

## P4. First results [measured DP; December 17, 12:34 PST]

**Forecast improves split magnitude over zero, but not calibrated; no
evidence to deploy the repair. SU/USO prices do not improve on zero.**
`graph/perfwave9/dp-{A,B,both}-score.json:edits`, `tools/perfwave9/score.py:measure,evaluation,recovery`.
Notation: changed pairs, resolved above one mirror / changed, extension
sign hits / resolved (ties miss), Spearman on all changed, median absolute
log errors ext vs zero (= stock). Slash within an edit label denotes aliases,
not two trials. A and A+B are **not** independent tests. New is the never-seen
typed-macro cut (218/585 A; 286/778 pooled). Undefined ρ is a constant forecast.

| Panel | Edit | Resolved / timed | Hits / resolved | ρ | Log error vs zero |
|---|---|---:|---:|---:|---:|
| A | SU0/USO1 | 77/304 | 2/77 | .030 | .00636 vs .00630 |
| A new | SU0/USO1 | 10/50 | 0/10 | — | .00744 vs .00744 |
| A | USO2 | 72/304 | 2/72 | .008 | .00522 vs .00515 |
| A new | USO2 | 8/50 | 0/8 | — | .00705 vs .00705 |
| A | GSU | 582/585 | 570/582 | .783 | .19497 vs .60369 |
| A new | GSU | 216/218 | 212/216 | .830 | .20008 vs .63201 |
| A | GSU strict | 582/585 | 571/582 | .786 | .19200 vs .61345 |
| A new | GSU strict | 215/218 | 212/215 | .828 | .20008 vs .63201 |
| A+B | SU0/USO1 | 111/410 | 3/111 | −.005 | .00678 vs .00670 |
| A+B new | SU0/USO1 | 12/62 | 0/12 | — | .00726 vs .00726 |
| A+B | USO2 | 101/410 | 3/101 | −.034 | .00527 vs .00524 |
| A+B new | USO2 | 11/62 | 0/11 | — | .00696 vs .00696 |
| A+B | GSU | 774/778 | 761/774 | .787 | .19734 vs .61821 |
| A+B new | GSU | 284/286 | 280/284 | .836 | .20402 vs .62792 |
| A+B | GSU strict | 774/778 | 762/774 | .790 | .19226 vs .61986 |
| A+B new | GSU strict | 283/286 | 280/283 | .833 | .20419 vs .63067 |

**Automatic GSU comparator.** Predicting the forced edit is slower gets
761/774 (new: 279/284) on GSU, **the same aggregate** as ext (new: one
fewer), not the same individual votes. Strict: 761/774 (279/283). Only
17/778 (8/286) GSU prices are within one signed floor. Unlike split8,
**most are pessimistic** on this orientation: 214/778 (51/286) too
optimistic and 547/778 (227/286) too pessimistic. GSU median residual
−.1423 (−.1935). Do not compare the direction of errors to split8
without aligning the baseline. `dp-both-strata.tsv` has every primary
by input/output/layout, exact typed macro, size and descriptive cuts.
GA2 g1 → 2 median log residual **+.291** (83), GA2 g>1 → 1 **−.512**
(68); GA3 **−.168** (332) and **−.144** (295), respectively. The change
in sign for the PostGSU path warrants mechanism tests, not a fitted factor.

**Recovery.** Of 558 proposed GSU WGM changes, 3 were at or better than
parity, **zero of 553** actual losses rescued. New: 2/205, 0/203. Strict:
2/558 and 0/553 (new: 2/205 and 0/203). `*.recovery` separately reports
two-sided parity; `*.incremental` includes unconditional diagnostic checks.
No SU or USO proposals crossed the historical floor. Their rate is undefined,
not a zero hit rate. These are label-free choices, not a search over WGM.

**Evidence and clocks.** DP freeze `079c535fa8f` (12:30:55 PST, SHA
`707c7449…`); launch barrier A 12:31:14.445 ±.101 s. S1.3: independently
observed `c50bc78913c` at 12:31:52; 193/193 B exact, release `40f857223da`
at 12:32:10. B 12:33:28.615 ±.099 s. Workstation minus pool clock +53.004 s,
+53.180 s (bracket half RTT, not a clock-drift bound). One MI300X machine,
M3000100, 750 W, runtime/driver 70226015, reported nominal 2.1 GHz. GPUs
0–6 per S1 while peer retained 7; all zero pre/post. A 88.24 s, B 34.98 s
from release to completion; 10.73%, 14.08% of samples idle (zero use),
mean busy 61.51%, 48.67%. Including lock checks: 90.60 s / 13.04% idle,
37.44 s / 19.70%. `dp-{A,B}.json:{windows.per_gpu,start,end,ledger}` has
occupancy windows, pre/post clocks and each ptq lock record. No clipping
of host-limited slots: 8/778 GSU pairs (new: 1/286) have at least one
submission time ≥ event time, so these are not pure kernel cycles.

`dp-{A,B}.json:rows[case].pairs[pair]` contains [32 event µs, 32 host µs]
in actual block/slot order, per-call. Raw transcripts archived outside git
by batch digest. `dp-{A,B}-pairs.jsonl` has exactly one row per physical
pair. Filter `labels` for `gsu.edit`, not for `pair == 'AG'` when looking
for strict GSU. `r = ln(measured ratio) − ln(ext ratio)`, with tiles, GA,
g, workspace and absolute ext cycles in before/after order. Prices in
[stock, ext, zero] % latency; positive is slower. Join on case to `plan.json`.
No failed arms among the 5,668 at timing. All 5,046 physical contrasts kept.

## P5. Stream-K queue registration [before any queue labels]

**S2.** Keep the 778 submitted kernels (286 new) as denominator. The queue
forecasts are made after DP on the same panel: new edits, **not** a new
kernel holdout relative to P4. As noted by R9, **no DP timing enters the
predictor or the sample**. Reuse the same rule and floor. C is a separate
embargoed frame, no launch before its own release. Replication rule fixed
now: order the 3,777 physical A contrasts by SHA-256 of ASCII
`pw9-replicate:<UID>:<two-letter physical pair>` (UID with `0u`), take the
first 378, use identical inputs, modes and arm order, move each to
`(original_gpu+1)%7`. Primary drift: absolute ratio change in pp versus
larger and sum of the two same-run mirror floors, no outcome exclusions.

**Codegen.** `tools/perfwave9/queue.py:prepare,codegen`, using
`tools/feature_enable_p2.py:edited_state`, applies exactly `sk4` (Q) and
`sk4_ws` (W) to the incumbent. The new UIDs are scoped identifiers, not
selection among old solutions. `queue_registry.py:identity,padding` binds
generated YAML and per-arm assembly witnesses to the lazy mapping, ELF
and exact key. Compared with A, only execution policy, GSU (wire 0), GA (4)
and support/derived metadata change, not the tuned shape. Q/W differ by the
stealing codegen bit and **distinct main instructions**, not an assumed
symbol token. **771/778** (279/286 new) both assemble, seven rejected at
solution construction. 768/771 controls byte-identical including alignment;
the other three differ only by 28/84/184 trailing zero bytes **after**
`s_endpgm` at the end of `.text`. All mapping and argument digests identical
on the control. See `graph/perfwave9/sk-registry.json:{rows,refused}`.

**Execution, not the CPU stub.** An `AMDGPU`-only pack predicted all whole
tiles. Discarded before forecasting or launching: absent a `HipAMDGPU`
analytical profile, `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:streamKDynamicDecomposition`
does not compute the static-grid input. With `GetCurrentDevice()` inside a
pool lock for metadata (no GEMM), **358** kernels (86 new) split all tiles
into 2…8 parts; **413** (193 new) keep every tile whole despite wire split 2.
Use these actual decisions, never Origami to choose a solution.
`tools/perfwave9/sk-pack.patch`, `queue_price.py:bind,queue_arm` verify
all 839 A invocations against DP and 2,648 edited invocations including
the 212-byte packet, six queue words, grid, partial slots, workspace,
flags and pointer routing. Partials use 4 bytes per macro-tile element per
slot, maximum 55,050,240 bytes; whole tiles take no partial buffer.
`projects/hipblaslt/tensilelite/tensilelite/Components/StreamK.py:1357`
clamps stagger for partial tiles. Use the actual packed controls and the
corresponding effective stagger in the extension, with arrival-tree proxy.

**Forecast.** `queue_price.py:closure,evaluate,calculate` holds A absolute
cycles equal to the DP freeze, applies the graph SK closure (effective DP
GSU=1), and checks grid and parts. Stock receives its standard projection,
not a fitted launch. `graph/perfwave9/sk-prices.json` SHA `2b608269…`.
Stock: Q and W 358 faster/413 ties, W/Q ties. Extension predicts Q faster
46/771 (9/279 new), W faster 40/771 (8/279), stealing slower 771/771
(279/279). L and V change only Q and W's respective WGM, same rule at
effective DP g=1; 422/454/206 proposed for A→Q, A→W, Q→W. Incremental
forecasts: 477 ties, 39 slower, 37 faster per 553 scheduled contrasts.
Measure all changed packets regardless of price. No solution flags or
library substitution; unedited control remains the first pick on the
scoped library and will be live-checked again.

## P6. Stream-K and stealing [measured]

`graph/perfwave9/sk-{A,B,both}-score.json:edits` and
`sk-both-strata.tsv`, same estimands as P4. Coverage is **771/778**
(new: **279/286**). All seven construction abstentions are in the submitted
denominator, not invented zeros. All 3,419 bound arms passed every required
gate both before and at timing. Each row below reports resolution across
**all submitted** kernels, sign among resolved timings, and rank/error on
the common timed support. `hits_per_submitted` also counts abstentions
against decision yield. Q/A is the queue edit on the actual incumbent, W/A
adds stealing too, W/Q isolates stealing at equal decomposition.

| Contrast | Resolved / submitted | Hits / resolved | ρ ext | Median absolute log error ext / stock / zero | Median measured Δ |
|---|---:|---:|---:|---:|---:|
| Q/A | 675/778 | 612/675 | .368 | .04050 / .13460 / .07405 | +7.49% |
| Q/A new | 240/286 | 222/240 | .380 | .03990 / .09737 / .06486 | +6.46% |
| W/A | 718/778 | 669/718 | .418 | .04766 / .18817 / .09904 | +10.35% |
| W/A new | 253/286 | 241/253 | .455 | .04006 / .13503 / .08220 | +8.29% |
| W/Q | 420/778 | 413/420 | .685 | .00853 / .01847 / .01847 | +1.81% |
| W/Q new | 143/286 | 139/143 | .661 | .00848 / .01852 / .01852 | +1.75% |

**Verdict.** Lower absolute log error is not a safe enablement rule.
Always voting slower gets 644, 697 and 413 hits respectively (225, 243,
139 new), **better than or tied with** the predictor. In particular the
model calls no W/Q wins. Only 31, 21 and 7 resolved faster (15, 10, 4
new). Whole-tile Q/A median +5.52% vs +15.93% when split; not a causal
contrast because tile regimes differ. `*.recovery` hits/proposals by
Q/A, W/A, W/Q: 36/422, 24/454, 27/206 (new: 12/136, 7/156, 17/80).
Rescued actual losses: 13/370, 9/425, 17/172 (new: 6/122, 2/144,
11/66). Only **3, 1, 6** (new: 1, 0, 4) of those rescues also show an
independently timed WGM improvement beyond its own mirror. Do not ship a
repair based on these counts. W/Q and W/A share the WV diagnostic.

**Chronology and instrumentation.** Prices `0169a6b6bc8`, then gate on all
eight after the peer released its shared slot. `sk-gate.json` 11.96 s,
2.78% sampled zero use. `sk-freeze.json` SHA `e3023fdd…`, commit
`a0a1ecb9580` at 12:45:49 PST. `sk-{A,B}.json:{start,end,ledger,windows}`
records each worker, same SKU/cap/runtime, all eight devices both times.
A 12:46:07.313 ±.102 s; B 12:47:08.736 ±.125 s, converted with +53.034
and +51.226 s clock offsets. 3,841 and 1,237 physical pairs. Release to
last exit: 47.01 s / 0.90% zero samples, 14.55 s / 4.93%; mean busy
83.46% and 79.46%. Including locks 50.02 s / 5.63%, 17.42 s / 18.68%.
Separate slower `ptq pool-sample` availability measure (zero load **and**
no KFD ownership, integrated across timed-start/exit envelope): 48.44 s /
5.95% and 16.20 s / 20.98%. Treat those coarse estimates cautiously:
9 and 1 intermediate owner queries were inconclusive at process turnover;
the high-frequency direct use sampler and the under-lock initial idle
checks are independent (`tools/perfwave9/worker.py:controller,empty`).

## P7. Panel C [CPU registration only, embargoed]

**512 new incumbents**, 96 new typed macros, **128 per GA2/GA3 × natural
g=1/g>1**. File `graph/perfwave9/c-plan.json`, SHA-256
`5119dbe89424cbffa8deda20cef269835009e123b81b55f58ab5ca63bd70b0f6`.
No GPU labels, no launch. Do not time without peer publication for exactly
this set, observed by 17:00 PST; otherwise reserve for phase 10. Exact input
keys on the same 20 tables; 249 BF16, 207 FP16, 56 FP32 storage; 370 distinct
typed macros. `tools/perfwave9/panel_c.py:exclusion,choose,draw` uses
seed 9420917. Start from P1, add all 778 registrations, close aliases
(9,043 UIDs / 5,142 symbols / 4,357 bodies / 5,830 problems), then add the
entire queue build including alignment variants and close again (10,585 /
6,684 / 5,902 / 5,830). Zero overlap and no repeated identity on any of the
four axes. 8,231 exposed release records removed, 75 non-static, 14
unsupported, 12,185 remaining before shape screening.

The original shape caps leave only 47 eligible GA2/g>1 bodies before
within-draw collisions, not enough for four balanced cells. **Before any C
measurement** raise the maximum dimension to 65,536 and the conservative
matrix-allocation bound to 640 MiB for all cells. Keep the 128 MiB partial
cap, g≤8, aligned keys and same dispatch criteria. This yields 473, 271,
4,010 and 2,129 candidate bodies (GA2/g1, GA2/g>1, GA3/g1, GA3/g>1).
222 selected shapes exceed the previous 16,384 dimension limit. C is an
explicit distribution shift, not a second estimate of the P4 population.

## P8. Paired noise audit, not added to P4 or P6 [measured]

**The mirror is useful but is not an uncertainty bound.** P5 rule committed
in `0169a6b6bc8`; frozen R `39a5f0cd534` at 12:50:47 PST, SHA `624b9d77…`.
`tools/perfwave9/repeat.py:sample,score,metrics` verifies 378 pairs on 263
incumbents (new: 95 on 75), identical prices, different GPU from the original
for every pair, 2,115 arm gates and unchanged timing protocol. Deployment
and predictors unchanged. `graph/perfwave9/repeat-R.json:windows,ledger`
has release 12:51:02.272 ±.102 s (+51.733 s), 27.48 s, 25.23% direct
zero-use samples on 0–6 (30.39 s / 31.35% including acquisition). Coarse
all-pool availability `ptq` 27.65% in 29.11 s, five missed owner samples.

`repeat-score.json:metrics`: absolute difference of the two percent
changes, in pp. Max/sum are **per pair**; both is resolved in each run.
Population includes diagnostics and primary comparisons, never duplicates
the exact same pair. Different pairs sharing a kernel are correlated.

| Subset | n | Median gap / p90 | Median floors A / R | Within max / sum | A resolved | Same sign / both |
|---|---:|---:|---:|---:|---:|---:|
| All | 378 | 1.056 / 5.466 | 1.382 / 1.424 | 229 / 271 | 278 | 236/242 |
| New | 95 | .863 / 4.762 | 1.325 / 1.278 | 59 / 73 | 72 | 64/64 |
| Primary | 140 | 1.430 / 7.550 | 1.616 / 1.611 | 86 / 101 | 105 | 96/98 |
| GSU | 89 | 2.734 / 11.750 | 1.949 / 1.690 | 40 / 53 | 89 | 89/89 |
| SU/USO | 51 | .339 / 1.567 | 1.246 / 1.441 | 46 / 48 | 16 | 7/9 |
| WGM comparisons | 238 | .978 / 4.661 | 1.243 / 1.306 | 143 / 170 | 173 | 140/144 |

The GSU effect magnifies ratio noise when expressed in pp of the original
baseline. As a sensitivity check divide the gap by the original latency
ratio: median relative gap .826% (new .667%); 257/378 (68/95) within max.
This still leaves many observations outside one floor. Only 7/16 initially
resolved SU/USO pairs reproduced a resolved same-direction result. This
test changes both time and GPU; it cannot attribute instability to either.

**S3: 107/378 (28.3%) exceed even the sum of floors** (new: 22/95,
23.2%), well over 10%. The p90 drift is 5.466 pp (4.762 new). In
`repeat-retention.json:metrics` (`tools/perfwave9/repeat.py:audit`),
263/278 originally resolved pairs kept their sign including those no
longer resolved (69/72 new), and 6/242 flipped while resolved in both
(0/64 new). SU/USO: 12/16 kept direction, only 7/16 kept resolved
direction. A future noise model needs a between-run term; none is fitted
here, and **no primary is rescored**.

**Graph records.** `graph/edits/codex-perfwave9-wgm-negative.json` and
`graph/edits/codex-perfwave9-su-uso-weight.json` keep the DP edit schema.
`tools/perfwave9/patterns.py:records` checks node/edge identities in the
parameter graph and v2 overlay and reads only the original 00776d4e9d5
evidence. No fitted coefficient. On the 410 changed SU0/USO1 packets
(62 new), median |Δ| **.670%** (new .726%), p90 **1.857%** (1.504%).
USO2: .526% (.693%), p90 2.007% (1.651%). Empirical edge weights include
noise; small medians neither certify tails nor transfer to another arch.
The negative WGM record is deliberately not an active substitution rule.
`graph/edits/codex-perfwave9-sk-negative.json` adds measured queue, stealing
and combined edges (771 measured of 778 attempted, 279/286 new). The same
frozen prices and measured pairs, stratified by actual split state and
novelty, support no default enablement (`patterns.py:queue_negative`).

## P9. Direction is not a safe enablement rule [diagnostic]

Count every **negative raw graph-extension price** for the primary edit,
not proposals for compensation. Win / loss / unresolved are measured at
the original one-mirror floor. These are diagnostics on P4 and P6, not a
new filter, selection policy or C rule (`tools/perfwave9/gains.py:evaluate`,
`graph/perfwave9/gain-diagnostics.json:edits`). The frame is 778, 286 new
typed macros; queue **771/778 timed, 279/286 new**, same incumbents as DP.

| Edit | Calls: win / loss / unresolved | New calls: win / loss / unresolved | All measured wins / new |
|---|---:|---:|---:|
| GSU shipped | 12: 5 / 5 / 2 | 4: 2 / 1 / 1 | 13 / 5 |
| GSU strict | 12: 6 / 5 / 1 | 4: 2 / 1 / 1 | 13 / 4 |
| SU0 = USO1 | 0 | 0 | 74 / 10 |
| USO2 | 2: 1 / 1 / 0 | 0 | 51 / 6 |
| Q/A | 46: 7 / 39 / 0 | 9: 3 / 6 / 0 | 31 / 15 |
| W/A | 40: 6 / 34 / 0 | 8: 3 / 5 / 0 | 21 / 10 |
| W/Q | 0 | 0 | 7 / 4 |

Even where the magnitude model beats zero, acting on the sign alone would
introduce resolved losses. The automatic-GSU vote is a control for the
imbalance, not an alternative solution to install.

## P10. Same-device noise audit [pre-measurement contract]

`tools/perfwave9/repeat.py:prepare2` verifies that **only** the audit
name and device change relative to R. Reuse all 378 pairs (263 UIDs;
95 pairs on 75 new typed-macro UIDs), same commands, gates, forecasts,
cost estimand and repetitions on the **original A devices**. Freeze
`graph/perfwave9/repeat2-freeze.json` SHA-256 `a2fb65495249fa2f84fe5049f94a0f2f37e56ced312834a926fc5b66570115b4`.
Report A/R2 (elapsed time, same device), A/R (time + device) and R/R2
(different devices, shorter time gap), each exactly as in P8. If only
cross-device comparisons leave the summed floors, that would support
including a device term. R/R2 is not simultaneous; the design cannot
identify pure hardware variance. Neither repeat is pooled into a primary.

### P10.1. Changing devices is not necessary for large drift [measured]

**95/378 (25.1%; new 20/95 or 21.1%) exceed the sum of floors on the
same GPU**. Compare 107/378 (22/95 new) when changing devices. The
conditional in the audit contract fails. Include a between-run term even
when pinning to one device; these data neither require nor exclude an
additional device term. The shortest dispatch-to-dispatch gap is 12 min
40 s, not a simultaneous device comparison. A/R2 spans 32 min 28 s.

`graph/perfwave9/repeat2-score.json:metrics,dispatch`, computed by
`tools/perfwave9/repeat.py:audit2` (P8 A/R reproduced exactly). Outside
counts are against the max and sum of the two floors, per pair. Sign kept
conditions on the left run resolving, flips require both resolved.

| Runs | n | Gap median / p90 pp | Outside max / sum | Kept | Flips |
|---|---:|---:|---:|---:|---:|
| A/R2 same | 378 | .914 / 5.026 | 139 / 95 | 266/278 | 6/255 |
| A/R2 new | 95 | .953 / 4.307 | 32 / 20 | 71/72 | 0/68 |
| A/R shifted | 378 | 1.056 / 5.466 | 149 / 107 | 263/278 | 6/242 |
| A/R new | 95 | .863 / 4.762 | 36 / 22 | 69/72 | 0/64 |
| R/R2 shifted | 378 | 1.015 / 7.771 | 146 / 100 | 253/256 | 1/240 |
| R/R2 new | 95 | 1.052 / 4.995 | 33 / 22 | 68/68 | 0/66 |

The same-device excess is concentrated in high-ratio comparisons:
32/89 GSU (p90 9.442 pp) and 60/238 WGM diagnostics (4.201), versus
3/51 SU/USO (1.579). All 89 GSU pairs keep direction; 2/9 jointly resolved
SU/USO pairs flip. Compare ratios as well as percentage points: median
relative drift .742% A/R2, .826% A/R, .831% R/R2 (new .683/.667/.688%).
These are uncertainty diagnostics, not weights to fit to this panel.

`graph/perfwave9/repeat2-R2.json:start,windows,ledger`: freeze `f13a1753f0a`
13:03:11 PST; released 13:03:42.333 ±.097 s (offset +51.241 s) after
the peer's R11 and idle preflight. 2,115 arm gates, zero failed. GPUs 0–6:
26.27 s / 22.40% direct zero-use, including locks 29.31 s / 29.03%.
Coarse all-pool availability 27.47% over 27.68 s (eight missed owner
samples). All locks released. No C work on devices.

## P11. Prospective C contract [before any C launch]

S3.2 supersedes P7's blanket embargo **only for untimed identity and
bitwise checks and publishing prices**. No timing until the peer release
is verified, committed and published by 17:00 PST; no fallback launch.
`graph/perfwave9/c-commitment.json` SHA-256 `28cd7a4d6279b4d22b0b9f910739606e06fc3a7df6bda206986e1bc6898406f7`
binds `c-prices.json` (stock/extension/zero), `c-jobs.json` and P7's
unchanged 512 IDs (96 new typed macros). CPU: 4,384 serialized packets,
3,474 arms, 3,230 distinct physical comparisons. Same estimand and repair
rule as P4, **including** aliases, nulls and refusal accounting. Count an
incumbent with any failed gate as an abstention, with no replacement.
`graph/edits/codex-perfwave9-c.json` binds the graph path. No C labels
or A/B scores enter the pricing functions (`tools/perfwave9/forecast.py:calculate`).

**Within-session repeat.** In each of four cells take the first 13 ordered
by SHA-256 of ASCII `pw9-C-replicate:<UID>` including the base62 `0u`
prefix: 52/512 kernels (11 new), 359 physical comparisons before gates.
After all primary batches finish, repeat every admitted comparison on
these kernels, freshly loaded, on the same GPU before releasing locks
(`tools/perfwave9/cohort_c.py:replicas,commitment`, `worker.py:locked`).
Never pool repeats. Keep the original one-mirror scores primary. Separately
report absolute log-ratio drift by family (GSU, SU/USO, WGM), taking the
median within UID then median and p90 across UIDs. For a diagnostic
resolution check use the larger of the mirror floor and
`(100+observed_pct)*expm1(median_drift_excluding_this_UID)` pp; for
changes under 3%, also require resolution in both runs with the same
direction. No change to proposals, graph parameters or measured prices.

**Release.** `tools/perfwave9/cohort_c.py:observe` fetches the peer, binds
its ancestor revision, observation time, file SHA-256 and exact ID set.
`stage.py:export` and `worker.py:check_release` recheck before timing,
including each locked worker. The gate command cannot time and records
no per-kernel or batch durations (`worker.py:batch`, `trace.py:collect`).

### P11.1. Blind gate [pass/fail + identity only]

`7280c1d7e95` published the predictions before these checks. On all eight
pool GPUs after the array release, **512/512 incumbents, including 96/96
new typed macros, passed all 3,474 arm checks**. No abstentions. File
`graph/perfwave9/c-gate.json` SHA-256 `11813c639593d960f3c1b9e7cdd2c86140ef600e108a94a8502ab1be59c01c29`:
zero `PAIR` or `SLOT` lines in the transcripts, no batch or per-kernel
durations. `tools/perfwave9/freeze.py:contract` admits 3,230 first-pass
and 359 replica pairs unchanged in `graph/perfwave9/c-freeze.json`
SHA-256 `c7bc116f659d80ed0b0ca266d18eaf597990d9ac8a12e225a7a59b404b2b6756`.
This freeze alone does **not** permit timing. Once the independent prices
are published, run `python3 -B -m perfwave9.cohort_c release REVISION FILE.json --write`
with `PYTHONPATH=tools`, commit and push the receipt, then stage.

## P12. How to audit this result [CPU only]

**No hardware or untracked timings needed to score.** From
`polymorphic-tensile/`, with Git history and the repository Python test
dependencies available, omit `--write` to compare to published bytes.
`tools/perfwave9/test_perfwave9.py:test_prices_slots_and_floors_independently`
reduces all 14,782 first-pass pairs from slots and endpoint cycles:
10,124 original DP and queue pairs, 3,230 C and 1,428 D.
It also covers malformed peer receipts, changed identities, incorrect
helper counts, slot corruption, protected axes, the repair threshold,
same-device assignment and leave-one-UID-out uncertainty. The sensitivity
analysis (`noise.py:estimate,diagnose`) uses the P11 rule
separately from the score and never changes a price or a primary floor.

```sh
export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -m pytest -q -p no:cacheprovider tools/perfwave9
for lane in dp sk; do
  for part in A B both; do python3 -B -m perfwave9.score "$lane" "$part"; done
done
for group in C D; do
  python3 -B -m perfwave9.cohort_c commit --cohort "$group"
  python3 -B -m perfwave9.score "${group,,}" "$group"
  python3 -B -m perfwave9.noise --cohort "$group"
done
for lane in dp sk c d; do
  python3 -B -m perfwave9.freeze "$lane"
  python3 -B -m perfwave9.uncertainty "$lane"
done
for step in prepare score audit prepare2 audit2; do python3 -B -m perfwave9.repeat "$step"; done
python3 -B -m perfwave9.gains
python3 -B -m perfwave9.patterns
```

**Rebuild evidence where the archived inputs exist.** The untracked
`~/pt-data/codex-perfwave9` retains the device releases, normalized CPU
packets, generator digests, launch logs, clock brackets and batch
transcripts. `tools/perfwave9/build.sh:prepare,build,pack,queue` applies
the reviewable patches to split8 and builds in the pool CPU-only sandbox;
`queue` needs the device *metadata* under a lock. `tools/perfwave9/queue.sh`
constructs the scoped queue images. Pricing uses the separate CPU-only
stock and native builds described in `notes/codex-splitx.md` with source
and binary hashes in `prices.json:stock,native`. Commands for byte replay:

```sh
archive=$HOME/pt-data/codex-perfwave9
for run in gates A1 B1 qgate qa qb repeat repeat2 cgates C2 dgates D1; do
  python3 -B -m perfwave9.trace "$archive/$run"
done
python3 -B -m perfwave9.panel
python3 -B -m perfwave9.queue_registry
python3 -B -m perfwave9.panel_c
python3 -B -m perfwave9.panel_d
export PYTHONPATH=tools:$HOME/pt-data/codex-splitx/ext/py
python3 -B -m perfwave9.forecast
python3 -B -m perfwave9.schedule
python3 -B -m perfwave9.queue_price
for group in C D; do
  python3 -B -m perfwave9.forecast --cohort "$group"
  python3 -B -m perfwave9.schedule --cohort "$group"
done
```

**Why pin the graph engine?** The authorized `3da32409cae` merge added
serialized libsample guards (`orchestration/libsample/libsample_worker2.py:check,predict`)
and changed graph handling of automatic GSU. Repricing A/B using that
code changes only warnings and diagnostic digests on four rows, not a
single cycle or delta. To reproduce *even those bytes*, A/B pricing loads
the original `graph_core.py` Git blob in an isolated process and checks
its ID (`tools/perfwave9/forecast.py:graph_blob,replay_ab`). Queue, C and D
use the post-merge engine. `stage.py:staged_hashes` reads historical blobs
only for audit of a past freeze; `worker.py:check` always checks the
actual committed staged files before a new launch. Never remeasure these
panels as fresh holdouts.

**Checks on this branch.** Full archived CPU replay passed, including
both panel draws and all nine collected runs through C's blind gates.
`orchestration/bin/ptgate smoke` on `811f4940f8a` passed 680 tests in 28
suites (149 s); the subsequently added weighted-median check brings the
focused suite to 31. Independently, the peer's `abd3f1bceea:graph/busyrate9/c-packets.tsv`
is byte-identical to the 4,384 C packets hashed in `c-prices.json` (SHA-256
`279c70e465392a283eff6ebc75041964e84c3c32603a5281d609fcc7da638f45`). This
is identity evidence only, **not** a C forecast or a permission to time.

## P13. Is magnitude improvement confined to a few tile geometries? [diagnostic]

The answer is **no for GSU and queue** on these frames, but that does not
establish a useful sign advantage. Post hoc on A+B, before C labels:
10,000 paired bootstrap draws (seed 9420918), sampling the observed typed
macro clusters with replacement and keeping every case in each drawn
cluster together. One primary per UID per edit. The cluster is gfx942,
input dtype, MT0, MT1 and DU (`tools/perfwave9/inventory.py:index_table`).
Resample separately for each edit and for the new typed-macro cut,
never pool aliases. Percentile intervals describe the *observed mix of
clusters*. They are neither deployment guarantees nor between-run bounds.
They do not address training-set overlap outside the exclusion inventory.

Extension minus zero in **median absolute log error** (negative better);
extension minus always-slower in **resolved sign accuracy**, percentage
points (positive better). New A+B is 286/778; queue 771/778 admitted,
279/286 new. `graph/perfwave9/{dp,sk}-uncertainty.json:edits`, including
the stock comparisons. Reproduce with `python3 -B -m perfwave9.uncertainty dp`
or `sk` (`tools/perfwave9/uncertainty.py:bootstrap` under P12's environment).

| Edit | Gap [95%] | New gap [95%] | Sign gap [95%] | New sign gap [95%] |
|---|---:|---:|---:|---:|
| GSU | −.421 [−.464,−.381] | −.424 [−.481,−.351] | 0 [−1.16,1.04] | +.35 [−1.03,2.11] |
| Strict GSU | −.428 [−.461,−.387] | −.426 [−.480,−.351] | +.13 [−1.04,1.19] | +.35 [−1.04,2.11] |
| SU0/USO1 | +.000080 [0,.000312] | 0 [0,0] | −30.63 [−39.62,−21.57] | −16.67 [−42.86,0] |
| USO2 | +.000025 [0,.000265] | 0 [0,0] | −46.53 [−56.70,−36.11] | −45.45 [−75.04,−15.38] |
| Q/A | −.0335 [−.0391,−.0252] | −.0250 [−.0364,−.0175] | −4.74 [−7.10,−2.60] | −1.25 [−3.51,.85] |
| W/A | −.0514 [−.0617,−.0412] | −.0421 [−.0567,−.0276] | −3.90 [−6.04,−1.94] | −.79 [−2.77,1.13] |
| W/Q | −.00993 [−.0113,−.00828] | −.01005 [−.0126,−.00698] | 0 [0,0] | 0 [0,0] |

The SU/USO sign deficit mostly reflects ties scored as misses. The P9
gain diagnostic, not this always-slower comparator, shows the cost of
acting on negative prices. There is no new decision rule or price fit.

## P14. C release [before timing]

Observed peer tip `e36cc1210df` at **13:22:29 PST**, containing freeze
`1d39f7aea2a` (13:22:03 PST). Fetched again and verified at 13:23:11 PST:
`graph/busyrate9/held-c.json` on that revision has SHA-256
`6e16c1e39bfeb8742451adec3931af03690110fee1d0e28a0f96ee97d254e88a`,
equal to its ptq registry. Exact 512/512 IDs, UIDs and bodies, no missing,
duplicate or extra. Packet SHA and all 512 contrast maps match. The
stock, extension and zero columns equal our pre-gate forecasts on **4,766
logical comparisons**; the three nested columns F0/F1/F2 are present and
finite. `tools/perfwave9/cohort_c.py:observe,validate_nested`;
`graph/perfwave9/release-c.json`. No C measurement was used to do this.
Our primary remains P11. The peer's separate primary is strict GSU F2
relative to F0. F0 is the extension with the previously frozen busy-rate
correction. F1 revises the split reduction cost (GA2 separate post kernel,
GA3 inline). F2 adds a pressure-dependent rate for the covered instruction
class. See `1d39f7aea2a:notes/codex-busyrate9.md:747-787` and
`1d39f7aea2a:tools/busyrate9/reduction.py:inputs,price`. Repeats feed
neither score.

**Controller refusal, no labels.** The first controller at `8f992552be3`
stopped with a Python `TypeError` before creating a run directory, taking
locks, starting ptq or invoking any GPU process. A digest-loop variable
shadowed the replica registration. `tools/perfwave9/worker.py:admission`
now keeps these separate, with a focused regression test. Retain the
original `c-freeze.json` and peer receipt. New `c-launch.json` SHA-256
`f031cc212122fc4a803af238bc653879e6156064612ef4fdcaa3bf6f491db75d`,
also frozen before timing: `freeze.py:check_c_amendment` enforces equality
to `50ee0fae9f2` **except the staged worker digest**. No price, admission,
gate, command, sample, GPU assignment rule or estimand changed.

## P15. C primary [measured; distinct holdout, not pooled with P4]

**The extension still beats zero on GSU magnitude, not the constant
slowdown vote on sign.** All 512/512
incumbents (96/96 new typed macro) passed, 3,474 arm gates at timing,
3,230 first-pass comparisons. `graph/perfwave9/c-C.json:rows` holds raw
event/host slots, `:replicates` is separate. `c-C-pairs.jsonl` contains
**only the first pass**, keyed as in P4. `c-C-score.json:edits` and
`c-C-strata.tsv` use the unaltered P11 estimand. 152 identical AG and ST
observations are reused across columns only; 152 A=S=C no-ops excluded
from SU/USO timing. The GSU comparisons use all 512.

| Edit | Resolved / timed | Hits / resolved | ρ | Median absolute log error ext vs zero |
|---|---:|---:|---:|---:|
| GSU | 512/512 | 503/512 | .800 | .23150 vs .59755 |
| GSU new | 96/96 | 93/96 | .800 | .24511 vs .52566 |
| GSU strict | 512/512 | 503/512 | .800 | .23573 vs .59917 |
| GSU strict new | 96/96 | 93/96 | .804 | .25390 vs .52904 |
| SU0/USO1 | 72/360 | 0/72 | −.103 | .00436 vs .00436 |
| SU0/USO1 new | 7/41 | 0/7 | — | .00379 vs .00379 |
| USO2 | 84/360 | 8/84 | .065 | .00511 vs .00512 |
| USO2 new | 16/41 | 4/16 | .246 | .00814 vs .00814 |

Always voting slower gets **509/512** (new 95/96) on both GSU endpoints.
For each, 8 predicted gains yield 1 actual win and 7 losses (new 0/2).
Only 7/512 shipped prices (new 2/96) land within one floor; strict 10/512
(2/96). WGM: 1/264 proposal hits, **0/263 losses rescued**, new 0/31
for both, on each GSU endpoint. Still no proposals on SU/USO.

`c-C.json:start,windows,ledger`: committed `58f70794b42` 13:25:08 PST,
preflight confirmed 512+52 eligible, dispatch 13:25:33.018 ±.096 s
(offset +51.257 s). All eight GPUs, same 750 W M3000100 pool, zero
pre/post use. Combined suite including the replica pass: 255.87 s,
21.31% zero-use samples, mean busy 66.85%. Including lock acquisition
259.24 s / 22.15%. Coarse ptq idle 18.79% over 257.64 s, 22 inconclusive
owner samples. `c-noise.json:rates` shows 53/359 outside summed floors
(10/39 new) on 52 same-device repeats (11 new), 364 extra gated arms;
no repeats in the primary. Independent slot checks pass, including the
publication sequence and all primaries ending before the first replica.

### P15.1. C robustness and the independent rate forecast [diagnostics]

**C reproduces the direction of GSU residual bias in each regime.**
`graph/perfwave9/c-C-strata.tsv` (`gsu`, `ga_split`): 128 each, median
log residual +.184 GA2/g1, −.516 GA2/g>1, −.143 GA3/g1, −.080 GA3/g>1.
The extension therefore still understates the GA2 forced-split penalty
but overstates the other three. The P13 cluster check, now on 370 typed
macros (76 in the 96-UID new cut), gives GSU error gap −.366 [−.434,−.320]
vs zero (new −.281 [−.372,−.199]); GSU sign advantage vs always slower
**−1.17 pp** [−2.33,−.19] (new −2.08 [−5.38,0]). SU0 gap zero in both
cuts; USO2 −.000005 [−.000171,0] and new 0 [0,.000381]. Stock ties zero
throughout. `graph/perfwave9/c-uncertainty.json:edits`.

**Peer primary not met (R16 independently replayed).** The peer's
`1d39f7aea2a:graph/busyrate9/held-c.json:primary,rows` specifies strict
GSU, F2 minus F0, plan-order paired UID bootstrap, 10,000 draws, seed
9315. Use `c-C-pairs.jsonl` where `gsu_strict.edit` is a label, including
the 152 reuses, once each. Strict median absolute log error: F0 .21988,
F1 .28303, F2 .19322 (new .23322, .23640, .22961). F2−F0 **−.02665
[−.07078,+.00617]**: the upper bound is not below zero. The favorable
F2−F1 gap −.08980 does not substitute for that comparison. In each GSU
mode F2 gets 500/512 vs 509 for always slower (94/96 vs 95 new), calls
9 gains and loses all 9 (1/1 new), and misses all 3 actual gains (1 new).
No promotion. This is a different test from the P13 extension vs zero
typed-macro bootstrap.

### P15.2. Same-session sensitivity [not the primary]

`graph/perfwave9/c-noise.json:rates,checks` and
`tools/perfwave9/noise.py:uid_drifts,diagnose,report`. Replicas started
after a full pass on all eight GPUs (195.50 s from release; 103 ms after
the last primary batch ended). Across 359 physical pairs (39 new) on 52
UIDs (11 new), 53 (10 new) exceeded even the **sum** of mirrors, median
gap .487 pp (.746 new), p90 3.739 pp (7.714 new); 216/225 retained the
original resolved sign (25/26 new). Four of 204 jointly resolved pairs
flipped (1/25 new), all WGM diagnostics. By physical family:

| Family | Pairs (new) | UIDs (new) | Beyond sum (new) | UID-balanced relative drift, median / p90 %, all (new) |
|---|---:|---:|---:|---:|
| GSU | 91 (15) | 52 (11) | 21 (5) | .704 / 2.637 (1.040 / 3.368) |
| SU/USO | 78 (8) | 39 (4) | 3 (0) | .443 / 1.363 (.443 / .966) |
| WGM | 190 (16) | 32 (5) | 29 (5) | .311 / 2.119 (1.506 / 2.698) |

The leave-one-UID-out floor alone changes resolved counts from 512 to
512 for GSU (96 to 96 new), 72 to 62 for SU0 (7 to 6 new), and 84 to 77
for USO2 (16 to 14 new). Also requiring two concordant resolutions below
3% leaves 508/512 (94/96), 18/360 (2/41), 24/360 (5/41), respectively.
Because only the hash subset is repeated, an unconfirmed small effect is
**unknown**, not a measured failure to replicate. None of the eight
correct USO2 sign calls survives this conservative check. Do not change
the original P15 estimand or thresholds retrospectively.

```sh
# P12 CPU environment. C2 is the completed run; the refused controller produced no run directory.
python3 -B -m perfwave9.trace "$HOME/pt-data/codex-perfwave9/C2"
python3 -B -m perfwave9.score c C
python3 -B -m perfwave9.noise
python3 -B -m perfwave9.uncertainty c
```

## P16. GPU time accounting through C and handoff

**Measured**, same pool only. Sum the `windows.suite_s` intervals
from the lock barrier to last worker exit; guards include acquisition.
Idle is zero-use observations divided by all assigned GPU observations
inside those intervals, approximately 100 ms apart. It is not 100% minus
average utilization. Raw use streams match each trace's `use_sha256`
(`tools/perfwave9/trace.py:windows`). No compilation, forecast, gate,
peer work, or gaps between separately launched suites in these totals.

| Traces under `graph/perfwave9/` | Timed physical pairs | Suite / with guards, s | Zero-use samples | Idle |
|---|---:|---:|---:|---:|
| `dp-{A,B}.json`, GPUs 0–6 | 5,046 | 123.22 / 128.04 | 986/8,442 | 11.68% |
| `sk-{A,B}.json`, GPUs 0–7 | 5,078 | 61.56 / 67.43 | 89/4,808 | 1.85% |
| `repeat-R.json`, `repeat2-R2.json`, GPUs 0–6 | 756 | 53.75 / 59.70 | 878/3,682 | 23.85% |
| `c-C.json`, GPUs 0–7 | 3,230 + 359 | 255.87 / 259.24 | 4,257/19,976 | 21.31% |
| Total | 13,354 primary-suite + 1,115 repeats | 494.40 / 514.42 | 6,210/36,908 | 16.83% |

Primary-suite counts include scheduled repair and incremental controls,
not just `.edit` labels. Coverage: 778 (286 new) + disjoint 512 (96 new)
static incumbents; queue **771/778 timed (279/286 new)** is an edit on
the first sample, not a third population. `graph/edits/codex-perfwave9-*.json`
contains the graph handoff. The outcomes support no deployment change;
there is no product-library patch, tuning or selection in this session.

**Verification through C.** On `747badb1544`, `orchestration/bin/ptgate smoke`
passed 684 tests in 28 suites (99 s), including 34 focused tests. The
independent slot/cycle reduction in `tools/perfwave9/test_perfwave9.py`
now includes C and checks all 13,354 first-pass pairs. The replay of the
completed C transcript matches SHA-256
`390730ef997e85dce9da5bc5ab9f5e633fe8935ae19ea6d72d610b33204f1728`.

## P17. D5: GA2-only confirmation [new frame, CPU only]

**The C primary failed (P15.1).** The GA2 subgroup is a hypothesis from
that failure, not evidence of success. S4 asks for one independent test
on new kernels, with F0/F1/F2 code and constants unchanged. No pooling.
`graph/perfwave9/d-plan.json` SHA-256
`2b0b16f56577dfeacc035d75bde8c049da6f62a7d488a4849e7757a2211207c4`:
**186 GA2 incumbents: 105 natural g=1, 81 g>1. Zero new typed macros.**
These are unseen kernels and problems but not unseen geometries. No D
timing before an independent release for exactly D, and no start at or
after 16:30 PST on December 17, 2026. No replacement.

`tools/perfwave9/panel_d.py:draw` reproduces C's complete candidate
stream and all 512 ordered picks (`panel_c.py:universe,choose`, seed
9420917, same dimensions, allocation caps and eligibility). It does not
reshuffle after dropping C or refill a previously rejected size bucket.
Carry forward each cell's priority counts and original seeded tie order,
close aliases including C and exclude on all four axes. Novelty is
reported against the enlarged history. Hard + soft history including
the three waves, split8, A+B, queue and C now excludes 11,677 UIDs,
7,196 symbols, 6,414 main texts and 6,342 problems. Of the 20,505 scoped
release records: 9,323 exposed, 75 nonstatic, 14 unsupported, 10,331
non-GA2 and 762 eligible before the shape screen.

| Cell, scarce first | Bodies in C candidate stream | Remaining keys / bodies | Admitted | Compatible left |
|---|---:|---:|---:|---:|
| GA2 g>1 | 271 | 265 / 84 | 81 | 0 |
| GA2 g=1 | 473 | 759 / 192 | 105 | 0 |

The candidate-body counts are not disjoint samples. Selections in the
first cell also consume identities in the second. Both pools exhaust
before 128 under C's prescribed greedy order and four-axis exclusions.
All compatible picks are kept; not a maximum matching, no search for a
larger hand-picked panel. Reproduce with `python3 -B -m perfwave9.panel_d`
under P12's archive environment. No measurement enters the draw.

### P17.1. Pre-gate D predictions and contrasts

`a7115e3d818` published the frame: 100 BF16, 86 FP16; 162 NT and 24 TT;
112 distinct typed macro geometries, all previously represented. The
same CPU packer produced 1,903 packets for 1,272 arms (SHA-256
`9e2ea5566a8df8825a9cbfb0fd437fc37c8bfe26286a3ca46e3d323caca908c1`).
`tools/perfwave9/forecast.py:calculate` uses the **same** C path,
revisions and constants; only the frame and input/output paths differ.
`graph/perfwave9/d-commitment.json` SHA-256
`8357388198c8a5b05038b280e92ccb2b3f2941958bbfcae2b7d23b6c0b1015e6`
binds `d-prices.json`, `d-jobs.json` and the identical P11 estimand.
**1,428** primary physical comparisons, WGM proposed for 77 shipped
GSU edits; no change to the 1.83 pp rule. First `ceil(n/10)` in each
cell by SHA-256 of `pw9-D-replicate:<UID>`: 11+9 UIDs, 144 pairs on
the same devices after the primary barrier. See `cohort_c.py:replicas,commitment`
and `graph/edits/codex-perfwave9-d.json`. Blind gates only until peer
release; first timed launch must precede 16:30 PST. `worker.py:controller`
reserves two minutes of pool-clock margin at the dispatch barrier.

### P17.2. D blind admission [pass/fail and identity only]

Pre-gate publication `b2bc00a049a`. All 186/186 incumbents passed every
required bitwise and identity check on 1,272/1,272 arms under the eight
pool locks. Zero slots, no per-batch or per-kernel durations. No exclusions,
no replacements. `graph/perfwave9/d-gate.json` SHA-256
`256af40b63075ecff79be51ea141fbd01b0ae64aea1aceb66549ea4c15deb22f`.
`tools/perfwave9/freeze.py:contract` binds all 1,428 + 144 unchanged in
`graph/perfwave9/d-freeze.json` SHA-256
`9b1c1c0c4155e71020746785839461413dbb3258e2c06a780a2adab6f7babb44`.
Neither artifact releases the embargo.

### P17.3. Independent D release [before timing]

Peer `597d43f9400` committed 13:45:01 PST, observed on origin at 13:45:22.
`graph/busyrate9/held-d.json` SHA-256
`76cafca3c638a0765694da91b0630cd5658994866d70917b01f267882dcb4eda`
matches its ptq entry, all 186 unique IDs, UIDs and bodies, the full
packet stream and all 1,800 logical contrasts including stock, extension
and zero. `graph/perfwave9/release-d.json` binds the observation and
ancestry. `tools/perfwave9/cohort_c.py:observe,validate_nested,check_transfer`
compares the engines, switches implicit in the same source, binary and
profile hashes, graph, methods and paths against `1d39f7aea2a`. The
15 entries in `held-c.json:sources` also match the corresponding Git
blobs at the D freeze. New frame adapter, **no changed pricing model**.

**One D5 primary**, per `597d43f9400:graph/busyrate9/held-d.json:primary`:
F2 minus F0 in median absolute log error on strict GSU for all valid D
bodies, in plan order, 10,000 paired body draws, seed 9327. Pass only
when the 95% percentile interval's upper endpoint is negative. A pass
would support a GA2 magnitude claim only; C stays failed. Zero new typed
macros means estimates for that cut are undefined, not zeros.

## P18. D5 confirmation [measured separately; GA2, 186 kernels, zero new typed macros]

**C failed its primary** (P15.1). **D passed its separate magnitude
test** on previously represented macro geometries only. Applying P17.3
to `graph/perfwave9/d-D-pairs.jsonl:gsu_strict.edit` in `d-plan.json:rows`
order, joined to `597d43f9400:graph/busyrate9/held-d.json:rows` by case:
F2−F0 **−.11942 [−.19160, −.02926]**. Each of the 186 bodies contributes
once. Resample paired indices with `numpy.random.default_rng(9327).integers`
in shape (10000, 186); difference the two medians within each draw, not
the median of their differences. No filtering or repeats. F1−F0 −.00616
and F2−F1 −.11326 are secondary. No combined C+D estimate.

| Strict GSU, median absolute log error | Bodies | F0 | F1 | F2 | Extension | Stock = zero |
|---|---:|---:|---:|---:|---:|---:|
| All (primary) | 186 | .29953 | .29337 | .18011 | .32712 | .76895 |
| 1 → 2 parts | 105 | .15846 | .13028 | .12416 | .16876 | .65298 |
| >1 → 1 part | 81 | .53177 | .46063 | .19607 | .59060 | .81161 |

**No enablement.** Both GSU modes had 186 resolved losses. F2 called
two gains per mode, the extension three, all wrong. Always voting slower
beats both; the high sign score here cannot identify a beneficiary. In
each mode **0/77** proposed WGM repairs restored parity or rescued a
loss. No SU/USO repair met the threshold. See `d-D-score.json:edits`,
`d-D-strata.tsv` and `tools/perfwave9/gains.py:diagnostic`. Physical
SU0 and USO1 are aliases. Counts below are by endpoint, not additive.

| D, extension | Resolved / timed | Sign hits / resolved | Spearman | Log error vs zero | Median measured cost |
|---|---:|---:|---:|---:|---:|
| GSU vs shipped | 186/186 | 183/186 | .7222 | .33857 vs .76309 | +114.49% |
| GSU strict | 186/186 | 183/186 | .7317 | .32712 vs .76895 | +115.75% |
| SU0 = USO1 | 27/186 | 1/27 | −.0610 | .00388 vs .00388 | −.16% |
| USO2 | 38/186 | 1/38 | −.0602 | .00444 vs .00444 | −.05% |

Separate P13 diagnostic, `d-uncertainty.json:edits`: drawing the 112
typed macro clusters gives extension minus zero GSU error −.425
[−.567, −.309] and sign difference versus always slower −1.61 pp
[−3.53, 0]. This is not the body-level F2 test.

**Audit trail.** `graph/perfwave9/d-D.json:start,batches,ledger,windows,end`
SHA-256 `ba273b05268b5a3b402359e00a2e42bfdbb2744915c8c4cf06622a9f3bca52fd`.
Freeze `f3c9ea955e3`, release `1f30bd53335` at 13:46:15 PST. First batch
21:45:57.536 UTC pool time + 51.959 ± .092 s = 13:46:49.495 PST on
December 17, after release and before cutoff. All eight 750 W MI300X
devices participated. `rows`: 1,272 arms, 1,428 physical comparisons;
`replicates`: 132 arms, 144 separate comparisons, starting 109 ms after
the last primary batch finished. All gates passed, eight zero exits.
Direct 120.793 s, 1,753/9,432 zero-use samples (18.59%), 124.154 s
including acquisition. Coarser `orchestration/bin/ptq:tranche_summary`
122.51 s / 18.00% idle; two missed pool samples.

`graph/perfwave9/d-noise.json:rates,checks`: 10/144 exceeded summed
mirrors (9/40 GSU, 1/40 SU/USO, 0/64 WGM). 81/82 retained the first
resolved sign; 0/69 jointly resolved flipped. UID-balanced median and
p90 relative drift .384% and .714% across 20 UIDs. The P15.2 sensitivity
check leaves GSU unchanged but retains only 3 SU0 and 8 USO2 resolutions,
none with the sign correctly predicted. No repeat enters a primary.

**Resource totals only, P16 + D:** 14,782 first-pass physical comparisons
and 1,259 separate repeats across eight timed suites, 615.19 s (638.58 s
including acquisition), 7,963/46,340 zero-use observations (17.18%).
1,476 distinct static incumbents; queue still **771/778 timed (279/286
new)** on A+B only. No scores pooled across challenges.

```sh
# P12 CPU environment
python3 -B -m perfwave9.trace "$HOME/pt-data/codex-perfwave9/D1"
python3 -B -m perfwave9.score d D
python3 -B -m perfwave9.noise --cohort D
python3 -B -m perfwave9.uncertainty d
```

P12 replay through D passed including all four freezes, all scores,
noise, cluster audits and three measured patterns. CPU `ptgate smoke`
on `171057fd259`: 693 tests in 28 suites, 114 seconds, including 43
focused tests. Recomputed the eight P16/P18 sensor totals from the
hash-verified use streams and verified all 22 ledger evidence digests.

## P19. S5: E registration rule [CPU only, phase 10 holdout]

**Embargo: no pricing, packing, launches or timing of E in phase 9.**
Use C's seed 9420917, the same candidate stream, shape limits and bucket
deduplication, without reshuffling or backfilling. Replay C, close aliases,
then exclude all of D and close again (`tools/perfwave9/panel_c.py:universe,choose`,
`tools/detaxis/registry.py:expand`). Disjoint on UID, symbol, main text
and problem. For GA3 only, refine the natural split into four cells:
1 → 2, 2 → 1, 4 → 1, 8 → 1. Ignore other splits; do not round or bin
them. Up to 128 per cell, scarce remaining candidate bodies first. Carry
forward C's priority counts **within each exact cell**, preserving C's
original novelty tiebreaker and seeded IDs. Report novelty relative to
the entire enlarged history. No replacement or balancing down.

### P19.1. Phase 10 handoff [unpriced, untimed]

`graph/perfwave9/e-plan.json` SHA-256
`c70dd922bd589a06d4fa94303a17cffb2283715837ce602fe11ebce1cbe15cdc`:
**506 GA3 incumbents (63 on 56 new typed macros)**, 263 distinct typed
macros total. 190 BF16, 147 FP16, 169 FP32 storage, all four layouts
and nine size classes. This is **not** phase 9 performance evidence.
Only the registration is published; there is no E pricing or launch
entry point. Phase 10 still needs independent frozen predictions and
launch/bitwise checks.

| Selection order | Keys / bodies in C stream | After history | Selected (new) | Compatible bodies left after E |
|---|---:|---:|---:|---:|
| 8 → 1 | 262 / 189 | 187 / 135 | 122 (1) | 0 |
| 4 → 1 | 945 / 616 | 789 / 525 | 128 (10) | 245 |
| 2 → 1 | 4,179 / 1,395 | 3,791 / 1,251 | 128 (19) | 892 |
| 1 → 2 | 26,406 / 4,010 | 24,245 / 3,757 | 128 (33) | 3,260 |

`tools/perfwave9/panel_e.py:draw,exact_cell` and
`panel_d.py:after_c,extend_history,continue_draw,crosswalk`. Supply
overlaps between cells. At g=8 every remaining key for the 13 unpicked
bodies shares a **problem** with a g=8 pick. Hence 122, not 128, under
this greedy rule; no alternate matching or new draw. 3,851 original
keys with g=3,5,6,7 excluded. After closing D, blocked: 12,055 UIDs,
7,382 symbols, 6,600 bodies, 6,528 problems. Of 20,505 release records,
9,701 exposed, 75 non-static, 14 unsupported, 384 non-GA3, 10,331 pass
the schedule screen before shape restrictions. See `e-plan.json:history,schedules,supply`.

`tools/perfwave9/test_perfwave9.py:test_ga3_registration_is_disjoint_and_not_launchable`
rechecks all 506 against the 1,476 static records and 2,313 queue/control
arms. Independent literal search of all 1,518 UID, symbol and body tokens
in tracked project files at `b509b91d684`, `30524bc7158`, `16b40837d68`
and `d9c3c552469` found zero matches. P12 archive setup, run
`python3 -B -m perfwave9.panel_e`. All three draws C, D, E replayed
byte-for-byte. The A/B/C diagnostic requested after registration uses
**only exposed** kernels and does not include E.

## P20. S5.1: exposed GA3 split-count diagnostic [before launch]

**Not another holdout, tuning run or source of constants.** This checks
the shape of the GA3 price for the independent probe effort. Hold USO1
and the physical incumbent fixed and change only GlobalSplitU. Use all
883 previously timed GA3 bodies (477 A, 150 B, 256 C); no D, E, queue
variants or substitutions. `tools/perfwave9/inline.py:population,registration`
checks the two pinned frames and three exposure traces. The worker also
pins the complete command set, not just the ID list (`worker.py:admission`).

`graph/perfwave9/inline-plan.json` SHA-256
`d94828b5cb23f90a305c112c1d5da9d936a489ef9f65d676c133872a29161802`.
S is the automatic launch; numerals force that many parts. On 460
natural-one bodies request 2/4/8. On the other 423 request 1/2/4/8.
Of 3,072 requested arms, 11 eight-way splits violate the serialized
`[32,-1]` minimum K and another 198 would give more parts than K-loop
iterations. All 209 are natural-one. These are distinct **pre-launch
abstentions**, not measured failures. The latter are unpriceable by the
extension, not a claim that TensileLite would refuse them. See
`inline.py:validate_limits,refusal`, `projects/hipblaslt/tensilelite/include/Tensile/ContractionProblemPredicates.hpp:GlobalSplitUCheckMinK`
and `shared/origami/src/origami/gemm_extensions.cpp:389,452`.

3,746 arms including S. CPU packet audit `inline.py:packets` and
`protocol.py:validate`: GA3 main only, unchanged symbol and traversal,
grid = tiles × parts; previous S/T packets match, including exact
aliases (208 forced settings equal S, gate but do not time against S).
104 eight-way arms need over 256 MiB workspace (maximum 536,346,624
bytes). `tools/perfwave9/inline-probe.patch` permits up to 512 MiB for
these only and raises the preference budget only to the required bytes.
Recheck top-1, UID, binding, exact allocation and packet regardless of
budget. No assembly edit. Apply P2's four bitwise tests to both axes of
every arm before admission and again before timing. No pattern database.

`graph/perfwave9/inline-prices.json` SHA-256
`3a3c4c23da0bd45332b099ed65fb16ff522cf900b9e63413441ee2e72ae58500`;
`inline-jobs.json` SHA-256 `caa63115967169d6b9e56415c69871fd788584a1d1ee6de5e51131eb1e122155`.
`tools/perfwave9/inline_price.py:baseline,price,calculate` replays stock,
extension and F0 (extension plus frozen grid-dependent compute clocks),
checking previous endpoint cycles, including F0 on B and C. Zero is
separate. No fit or use of outcomes in pricing. **Predicted** median
costs vs one at 2/4/8: on natural-one bodies extension +102/+370/+848%,
F0 +101/+365/+807% (460/460/251); on natural-split bodies extension
−40/−38/+4%, F0 −39/−35/+5% (423 each). Stock ties zero.

**Estimands.** 3,716 physical contrasts, ordered by `schedule.py:command`.
Use P2's ABBA/BAAB slots, ratio, SD and mirror. Report separately (i)
change from natural to each distinct target and (ii) cost curve from
one to split. Reuse S→g when natural is one. For natural >1 use direct
1→g or, for the natural g itself, reverse S→1 **inside each block**
before reduction, not the reciprocal of the median. This also records
3/5/6/7 when natural. Each view has 2,655 potential contrasts. **Never
add the views** or select the best measured arm. Separate natural-one
and natural-split and also compare 2/4/8 on common support so the
eight-way exclusions cannot create a spurious trend. Stop by 17:30 PST.

### P20.1. R25: re-attest after the GSU workspace predicate [untimed]

**The first pass is superseded in full.** `6126bfe0f44` on eight pool
GPUs, `inline-refusal.json:rows,batches,windows`, 73.62 s / 13.39% idle:
695 complete (3,025 arms, 12,100 clean gates), 188 stopped after PICK
and before BIND with `HIPBLAS_STATUS_INVALID_VALUE` (status 3), **no
timing slots**. Of the 188, 177 are natural-one; the first refusal
is g=4 on 146 and g=8 on 42. All first refusals fit 256 MiB. A larger
buffer alone cannot fix this.

**Verified structural condition, not a fitted threshold.** Pinned host
`5ecc792883c:projects/hipblaslt/tensilelite/include/Tensile/ContractionTaskPredicates.hpp:WorkspaceCheck::operator()`
requires `M*N*4*g <= 128 MiB` when g>1 here, **logical** elements,
independently of the padded byte allocation and preference. Use the
operator, not `debugEval` (which omits the byte multiplier in its first
comparison). The tuned software check is in `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/tensile_host.cpp:9608`.
This rule reproduces the exact first refusal on every one of 883 cases;
using padded bytes would exclude three additional legal arms. No claim
about live support of unattempted arms from these partial transcripts.

`tools/perfwave9/trace.py:collect,rejected_before_gate` permits these
refusals **only** in that pinned untimed attempt. `inline.py:eligible`
removes 292 targets (146 at four and 146 at eight, including 104
subsequent arms not reached), and their 305 contrasts. No changes to
surviving packets, order within case, gates, prices, host, probe or
workspace policy. `inline-run.json` SHA-256
`225a73130c972a87d4e8cb23324d09da5d0095e962ca9b9d6d504776f7f82849`.
Re-gate all 883 cases (3,454 arms) from scratch before freezing
admission. Up to 3,411 physical contrasts, 2,363 in each correlated
view, 116 natural-one and 412 natural-split common-support bodies.

### P20.2. Full fresh admission [before timing]

`af93c27d95e`, `graph/perfwave9/inline-gate.json:rows,windows`: all 883
incumbents and 3,454 remaining arms passed 13,816 bitwise pattern checks
and packet binding, **zero timed slots**, 55.73 s / 26.24% idle on all
eight pool devices. This includes the three legal arms with >128 MiB
*padded* workspace. Freeze `inline-freeze.json`, SHA-256
`668b9dde75aa23cc461b9f5b353f3c80d548419be49aa8401ac0a30d22c07122`,
pins all 3,411 physical comparisons and the R25 exclusions. P20 prices
and estimands unchanged. Timing includes re-attestation; no refit.

## P21. Exposed GA3 cost curves [measured diagnostic, not a test]

**The eight-way cost is overstated in both regimes.** For the very same
116 natural-one incumbents at each split count, measured median cost
rose from +37% to +99% to +186%; F0 rose to +584%. On 412 natural-split
incumbents, moving from one to eight *saved* a median 21% while F0
predicted a median 5% loss. These are **group medians**, not paired sign
counts. No observed arm is an optimization recommendation. One part is
a counterfactual on the latter group, not what the library launched.

**Common support, strict USO1, relative to one part.** Costs in percent,
positive slower. Each cell contains one physical observation per UID.
`r_F0` is the median paired log residual, measured minus predicted, not
a log ratio of medians. Last column is median absolute log error.

| Natural | Target | Bodies | Measured | Ext | F0 | Mirror pp | Resolved / losses among resolved | r_F0 | F0 error / zero |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2 | 116 | +36.78 | +39.57 | +40.45 | 1.81 | 113 / 111 | −.037 | .078 / .313 |
| 1 | 4 | 116 | +99.00 | +157.54 | +158.05 | 1.92 | 116 / 116 | −.230 | .233 / .688 |
| 1 | 8 | 116 | +185.84 | +584.84 | +584.05 | 1.70 | 116 / 116 | −.846 | .846 / 1.050 |
| >1 | 2 | 412 | −31.06 | −39.82 | −39.42 | .48 | 411 / 16 | +.118 | .127 / .372 |
| >1 | 4 | 412 | −31.10 | −38.18 | −35.86 | 1.10 | 402 / 49 | +.066 | .104 / .382 |
| >1 | 8 | 412 | −20.87 | +3.45 | +4.98 | .97 | 403 / 139 | −.275 | .308 / .374 |

**Changing support matters.** On *all available* natural-one bodies the
same three measured medians were +77.89/+189.79/+185.84% (460/316/116).
The apparent flattening is absent in the fixed 116. The natural-split
curve on available bodies was −30.57/−30.17/−20.87% (423/421/412).
The arms that fit the workspace and iteration predicates need not
represent all 883. This is why the common-support curve is shown.

**Relative to the actual natural split**, moving to 1/2/4/8 instead cost
+60.03/+29.61/+20.10/+41.11% on 423/302/361/385 bodies with a distinct,
legal contrast. F0 predicted +73.71/+23.71/+23.87/+94.60%. These four
groups also differ: there is no timed self-contrast. The time includes
the whole GEMM, not just the inline winner. Do not add the peer's
synthetic increments (`6440ea1e7bd:notes/codex-busyrate9.md` R29) to a
GEMM price, infer a causal overhead, or fit any constants here. R26
independently reproduced both common-support curves.

**Accounting.** 883/883 exposed GA3 bodies, 3,454 legal arms, 13,816 fresh
pattern checks, 3,411 physical pairs (A/B/C 1,837/553/1,021), 109,152
slots. No fresh kernel or new macro claim: 286 A/B and 72 C bodies had
been novel on their original panels. The 3,072 requests break down as
11 min-K + 198 model + 292 workspace refusals + 208 aliases + 2,363
distinct natural-to-target contrasts. Another 1,048 direct 1→g pairs
complete the second view. No alias or reversed view enters any primary.

`graph/perfwave9/inline-I.json:start,windows,batches,ledger,end`: published
freeze `380f41c9e88`, 14:23:39 PST December 17; first batch 14:23:57.983
PST (pool offset +53.315 ± .103 s), last 14:25:31.424. Eight locked
MI300X M3000100, gfx942, 304 CUs, cap 750 W each, runtime and driver
70226015. Same host code and packets both sides except P20 controls.
47 batches, eight zero exits, pre/post use zero. Direct 93.672 s,
969/7,320 zero-use samples (13.24%), mean busy 51.50%; including locks
96.871 s / 15.46% idle. Coarse ptq 95.13 s / 5.30% idle, 18 inconclusive
samples. All locks released. Keep separate from P16/P18 suite totals.

**Replay.** `tools/perfwave9/inline_score.py:observations,curves,report`
uses P2's reduction; `inline-I-pairs.jsonl` has one line per case/pair,
with prices in stock/ext/F0/zero order, SD, floor, both residuals and,
for S1 only, a `reverse` measurement for the `from_one` label. See
`inline-I-score.json:curves` and `inline-I-strata.tsv` for exact natural
g, original tranche and grid cuts. P12 CPU environment:

```sh
python3 -B -m perfwave9.inline eligible
python3 -B -m perfwave9.freeze inline
python3 -B -m perfwave9.inline_score
# Archived inputs only. Original jobs and prices are unchanged after the refusal.
for step in plan packets jobs; do python3 -B -m perfwave9.inline "$step"; done
PYTHONPATH=tools:$HOME/pt-data/codex-busyrate9/native/py python3 -B -m perfwave9.inline_price
for run in igates igates2 I1; do python3 -B -m perfwave9.trace "$HOME/pt-data/codex-perfwave9/$run"; done
```

Pool controller commands from committed `perfwave9.stage` snapshots:
`python3 -B tools/perfwave9/worker.py inline gate 0,1,2,3,4,5,6,7 RUN_DIR`
at `6126bfe0f44` and `af93c27d95e`; replace `gate` with `I` at
`380f41c9e88`. Audit the recorded run rather than relaunching.

## P22. Measured GSU edges for the graph [CPU replay]

**Keep the two reduction paths separate.** On D, F2 improves the
GA2 PostGSU cost estimate, not the decision to change GSU. On C, F2
misses the full-panel primary; on its GA3 inline subset, adding the
service and clock terms makes the typical error *larger* on both edits.
These are the frozen predictions from P14 and P17.3, not new prices.

| Strict GSU, median absolute log error | Bodies | F0 | F1 | F2 | Zero |
|---|---:|---:|---:|---:|---:|
| D GA2 primary | 186 | .29953 | .29337 | .18011 | .76895 |
| C full primary | 512 | .21988 | .28303 | .19322 | .59917 |
| C GA3 only | 256 | .17338 | .33745 | .31134 | .48061 |
| C GA3, 1 → 2 | 128 | .17000 | .23955 | .23779 | .36839 |
| C GA3, >1 → 1 | 128 | .18614 | .40423 | .36260 | .60150 |
| C GA3, on new typed macros | 72 | .25407 | .26610 | .24964 | .47125 |

The last three cuts overlap. The new-macro subset does **not** show
the pooled GA3 penalty. F2 called seven GA3 gains, all losses, and
missed the three actual gains. WGM rescued 0/142 GA3 losses despite
one hit among 143 proposals. No new-macro observations on D; no
automatic enablement or cross-architecture conclusion.

`graph/edits/codex-perfwave9-ga2-magnitude.json` and `-ga3-negative.json`
link to the strict forecasts, first-pass labels and paired intervals
(`measured_delta.full_panel_primary`; P15.1 and P18). Only `by_regime`
restricts C to GA3. `-ga3-exposed.json` records P21's 116/412 common
support curves separately. The 8 vs 1 **measured medians** have opposite
signs; the median F0 **cost error** points upward in both groups. That
diagnostic cannot identify a reducer duration or justify an additive
correction. None of these files modifies `graph/graph-v2.json`.

`tools/perfwave9/nested.py:extract,observations,primary` checks the
published peer objects, saves only their strict contrast and metadata,
then joins on case in plan order. Each projection has a pinned digest.
`patterns.py:records,inline_diagnostic` validates node and edge IDs and
replays all six measured records from this branch alone. The extra
`nested` check below needs the peer Git objects, not a checkout, private
timings or a GPU. Both projections and the unchanged C → D model pins
reproduced. All 55 focused tests and Ruff passed.

```sh
# P12 CPU environment
python3 -B -m perfwave9.nested
python3 -B -m perfwave9.patterns
```

## P23. S6.1: can the profiler distinguish inline regions? [contract]

**Feasibility only.** Reuse P20's admitted USO1 g=1/2/4/8 launches
and gate binary at `380f41c9e88`. Within each natural regime, restrict
to common support with natural g in {1,2,4,8}; choose largest M×N×K
(tie: ascending case ID) to give the sampler work, not by any timing.
This gives two exposed C bodies: `pw9-01c88876abdc5dc9` (natural 1)
and `pw9-023028ad28d67534` (natural 2). Source: `inline.py:population`,
`graph/perfwave9/inline-run.json:jobs` and `c-plan.json:rows`.

One idle, locked MI300X. Use `gate` only, with the original binding,
four bitwise patterns and poison replays; no `measure`, event slots,
kernel trace, durations, prices or fits. Check PC sampling (stochastic
cycles, host-trap time on refusal), then one-CU ATT collection. An
accepted CLI option is not evidence of a sample. Require a link to the
actual incumbent code object before claiming a region. Stop on a
permission or missing decoder failure, no installation or system
changes, stop before 16:00 PST. No E inputs.

### P23.1. Yes for code location, no for a complete event split [observed]

**Stochastic PC sampling ran on both bodies.** The sampled addresses
include the MFMA loop, a synchronizer wait, workspace loads, reduction
adds and D stores on **both**. They do **not** include the partial
store instruction or the atomic decrement on either. A sample inside a
region, especially at a wait, does not tell us the cost of that region.
There is no per-g attribution here. **ATT did not start.**

| Distinct sampled instruction addresses, pooled over the gates of one body | Natural 1 | Natural 2 |
|---|---:|---:|
| Entire incumbent | 161 | 710 |
| Main loop | 21 | 8 |
| Synchronizer wait loop | 1 | 1 |
| Partial write region | 5 (nop and waits only) | 0 |
| Election preamble through branch | 2 (waits only) | 0 |
| Reducer body including reads and adds | 38 | 191 |
| Beta-zero MBSK D epilogue | 25 | 353 |

The regions are conservative subsets. Zeros mean no sample, **not** no
execution. `graph/perfwave9/pc-feasibility.json:cases` gives half-open
ELF ranges, witness offsets, body and raw digests. `tools/perfwave9/regions.py:disassemble,sites,regions`
unbundles the hash-checked release, verifies symbol and body digests,
matches the descriptor and loaded entry to the ELF, drops other code
objects and checks every remaining PC and decoded instruction. For
relative branches, compare the encoded low 16 bits, not the disassembler's
choice among aliased labels. One body per process, no dispatch trace.
`projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py:GSUOn.gsuThreshold,lastGsuWgBusyWaiting,GSUSynccodegenOptPreamble,GSUSynccodegenOpt`
and `KernelWriterAssembly.py:23149–23160` explain the two sync paths
and the reduction labels. For these binaries `label_partial_write`
ends at the pre-atomic fence; `label_reduction_body` through just before
`label_Reduction_End` covers the reads/adds. The B0 MBSK path starts
after reduction. Do not treat the sync loop and election as the same
mechanism or these counts as latency weights.

**Procedure, December 17, 2026.** `orchestration/ptpool.sh run auto`,
idle device 0 only, checked again under lock (`worker.py:empty,check,buses`).
MI300X gfx942 M3000100, 750 W, ROCm 7.2.0, clocks in the receipt.
`ptq check-frozen` verified the P20.2 snapshot. After `rocprofv3 -L`,
feed each exact `inline-run.json:jobs[case].command` to `probe gate`,
first unprofiled, then prefixed with
`rocprofv3 --pc-sampling-beta-enabled --pc-sampling-method stochastic --pc-sampling-unit cycles --pc-sampling-interval 8192 -d DIR -o pc -f json --`.
The 16 and 20 gates matched unprofiled stdout byte-for-byte, including
the natural-two alias. `trace.py:validate` confirmed no timed slots.
No host-trap fallback needed. One attempt at the advertised 256-cycle
minimum to see the missing store sites on the first body passed all 16
gates but emitted no results file despite exit 0. Rejected, no second
body at that setting. Reason unknown.

`rocprofv3 --att --att-gpu-index 0 --att-target-cu 0 --att-shader-engine-mask 1 --kernel-include-regex FILTER --kernel-iteration-range 1 3 5 7 -d DIR -o att --`
on the first case (exact verified symbol with optional `.kd`) exited 1
before any gate: `rocprof-trace-decoder library path not found`
(`rocprofv3:check_att_capability` in the installed CLI). Stopped there,
no second ATT attempt or environment change. All eight locks free by
14:45 PST. Raw profiler output stays private. P12 CPU environment:
`python3 -B -m perfwave9.regions` replays the archive under
`~/pt-data/codex-perfwave9/s61`; 57 focused tests and Ruff passed.
