# GA3 on the incumbent, phase 10 (December 17, 2026)

Paths relative to `polymorphic-tensile/` unless starting at `projects/` or `shared/`.
Only cost edges change. No kernel substitution, tuning or dispatch policy.

## 1. Pressure without a new reduction, GA2 [CPU replay, post hoc]

R21's missing arm already has a physical interpretation in the exposed
component traces. `tools/busyrate9/reduction.py:price` calls Origami once
per clock with the same launch. `reduction.cpp:service` returns both
`active.cycles` (native post still paid) and `total` (post replaced,
write floor imposed). Take the **original** bill at the pressure clock,
not F2 minus a fixed correction, and cross both endpoint clocks with
both post models. Call this fourth arm **Fp**. No pressure on an
unsupported instruction class. `tools/ga3_10/factorial.py:factorial,deltas`
checks both identities against the original F0/F1/F2 ladder. The cost is
one additional scalar read per endpoint given these diagnostics, with
zero new device work, memory or packing.

`graph/ga3-10/pressure.jsonl` (442 distinct bodies) and
`graph/edits/codex-ga3-10-pressure.json:results`.
Median absolute log-ratio errors on previously measured strict GA2 edits.
Rows labeled add/remove are disjoint within each panel, not new tests.

| Exposed | Bodies | F0 | Fp | F1 | F2 |
|---|---:|---:|---:|---:|---:|
| C | 256 | .33205 | .19222 | .23211 | .12231 |
| C add | 128 | .15973 | .16059 | .08677 | .07664 |
| C remove | 128 | .48266 | .22159 | .37989 | .15613 |
| D | 186 | .29953 | .20657 | .29337 | .18011 |
| D add | 105 | .15846 | .14874 | .13028 | .12416 |
| D remove | 81 | .53177 | .24143 | .46063 | .19607 |

**Reading:** the pressure-only comparison helps chiefly on removal.
Fp−F0 95% descriptive intervals C [−.17570, −.10504], D [−.15961,
−.01767]; on addition **both include zero**. With pressure already in
place the additional service change F2−Fp gives C −.06991 [−.10211,
−.04882], D −.02647 [−.05677, +.00921]. These are differences of
medians in 10,000 paired plan-order body resamples, seed 10021. Do not
subtract those effects to infer stage durations. This analysis cannot
retroactively make Fp a blind forecast on C or D.

After the leave-one-UID-out GSU drift, mirror and two-run small-effect
checks, Fp signs are 253/256 and 181/186, but predicted-gain precision
is **0/3** and **0/5**. F2: 254/256 and 184/186 signs, **0/2** and
**0/2** gains. No cell qualifies for automatic enablement. See
`tools/ga3_10/factorial.py:observations,resolve,metrics` and the graph
record's `evidence.sources` for the frozen components and the physical
first-pass and repeat pairs, including AG aliases of strict ST. Reproduce
with `PYTHONPATH=tools python3 -B -m ga3_10.factorial` then
`PYTHONPATH=tools python3 -B -m pytest -q tools/ga3_10`.

## 2. Real GA3 input binding [verified, before new timing]

`tools/ga3_10/frame.py:exposed` replays published P20 at `380f41c9e88`,
not choices inferred from names: the complete packed table SHA-256 is
`8bad1afb3064851180a1b48d09b092864b6e3afa286c0468e06f85e247a9221c`.
Keep exactly those admitting all four g=1,2,4,8 launches; take natural
S for 1 where applicable, otherwise forced 1, and each forced split once.
528 different bodies (116 natural-one, 412 natural-split, including
non-power-of-two natural counts) × four protected USO1 packets. No E data.
Pool preflight: eight free devices at the initial `ptpool.sh gpus`
snapshot. No trace decoder in the ROCm library tree; no installation or
machine changes. No private harness database configured.

## 3. Attribution contract [prospective, before any profiling]

S1 accepted. Use only the 528 exposed bodies above. `graph/edits/codex-ga3-10-attribution.json`
pins the staged files, pilots and 54 hash-selected repeats. `graph/ga3-10/attribution-prices.jsonl`
contains F0/F1/F2 predicted g/1 deltas before the new captures, in latency
percent, plus F2 component prices at 2,100 model cycles/µs. `tools/ga3_10/contract.py:references`
checks all 2,112 endpoints against `917600935d9:graph/busyrate9/p20-bills.jsonl`.
**Hypothesis:** the 4→8 elected path incurs more unhidden handoff than
F2's g-independent sync per output round. Test this alongside competing
stages, including increased waves of split main work. Do not fit any
coefficients to end-to-end ratios. No E prices until after publishing
the real event split, the term it supports, tests and exposed replay.

**CPU check.** `tools/ga3_10/extract.py:extract,disassembly` checks 20
release objects, descriptor entry and full ELF body per packet identity.
No source rebuild: `tools/ga3_10/observer.py:marks,assemble,verify_code`
puts observation blocks *outside* each frozen instruction stream. A
one-word branch at each site displaces a verified non-PC-relative
instruction into its block, then returns after the original instruction
unless it was an exit. All 528 modified streams reproduce their originals
byte-for-byte when those displacements are reversed, with both directions
of each branch checked. 404 bodies have nine sites, 124 have two additional
sites for optimized direct output. See `graph/ga3-10/observers.json:sites,regions`.
One early CPU attempt found a live s91 and was refused. The final design
uses s92–101, increasing the descriptor's SGPR allocation, not VGPRs or
LDS. The descriptor, relocated entry and symbol metadata are for the
measurement copy alone. Two stores write 32 B per wave *after* the final
stamp. Branches, draining waits, reserved registers and those stores
perturb execution. Report copy/original event inflation; do not equate
instrumented latency to the shipped cost.

**Wall stages.** Read the low 32 bits of `s_memrealtime`, subtract
modulo 2³² within a capture, use the reported device wall-clock rate.
`observer.py:marks` places cuts at common entry, post-summation GSU
check (or optimized direct epilogue), wave-key calculation just before
the role test, partial-store drain before the atomic, winner entry,
reducer end (or unsplit direct output), drained exit. Elected and fixed
paths differ: g=2's fixed last part polls without writing its own partial;
g>2 writes on every wave and elects per synchronizer. See
`projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py:GSUOn.gsuThreshold,lastGsuWgBusyWaiting,GSUSynccodegenOptPreamble`.
For each wave key require g producers including the winner and exactly
one reducer. Measure per-wave main and writer intervals; compare the
winner's own wait with the time from **last** producer ready to winner
entry for that key. Keep read/add combined. Report per-body medians and
paired growth, not sums of overlapping waves. For a dispatch view compare
the maxima of successive completion frontiers and check ordering. Missing
or inconsistent markers reject the capture; no outlier replacement.

**Acquisition.** `tools/ga3_10/observe.hpp:Observer`, `observe.patch`,
`build.sh` extend P20's actual launch interposer. Capture the live grid,
function and normalized packet; both poison replays of the copy must
match the incumbent elementwise on exact, identical-row, identical-column
and general inputs before events. A failed arm stops its batch.
`Observer::observe` rotates the four g arms through eight mirrored
blocks in one process on one device. Alternate original/copy order,
four warm and 16 hot per slot per version, then a separate per-wave
capture per visit, 16 per g. For original g/1 use the median of ratios
of mirrored means, block SD and larger median mirror gap. Repeat 12/116
and 42/412 after all primary passes; apply the §1 other-UID log-drift
and two-run rule separately by g. Pilot passes validate the instrument
only. Only primary events contribute to the scientific comparison.

**PC check.** `tools/ga3_10/capture.py:batch` profiles the unaltered
incumbent separately with stochastic 8,192-cycle sampling and dispatch
trace. The four g arms share a process per body and the same GPU as the
stage experiment, with eight gate and 24 extra launches each. Require
dispatch grid, loaded entry, ELF range and decoded PC. Count samples
within the pinned half-open regions; wave residency is not duration.
No ATT per S1. `capture.py:stage,run,locked` uses published Git objects,
`ptq timed` and `ptpool.sh` with per-device locks, idle checks and a
barrier. GPUs 0–5 only after the evaluator's blind pass. ROCm 7.2,
MI300X, 750 W only. No changes to the installed stack.

## 4. Real incumbent attribution [measured; calibration only]

**The handoff hypothesis failed.** Between four and eight parts, median
paired last-ready → winner and sync-frontier changes are both **0.00 µs**.
The main completion frontier grows **6.225 µs** even though an individual
wave spends **4.63 µs less** on its prefix. Also, reads/adds grow 1.08 µs
on the frontier. Do not use a synthetic election constant. No E prices.

`graph/edits/codex-ga3-10-calibration.json:stages.all.median_us` (body
medians of the 16 visit medians, µs). Wall columns are successive latest
completion frontiers starting from earliest entry. Wave handoff uses
the last producer for the same wave key, not the winner's personal wait.
`tools/ga3_10/events.py:stages,combine`. The last nonwinner drain has
median zero for each g. For unsplit, direct epilogue setup appears under
setup. Median columns need not add. The event column is uninstrumented.

|g|Wall main|Setup|Write|Sync|Read/add|D|Wave main|Writer|Handoff|Event|Copy/event|
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|1|36.49|.98|–|–|–|.72|35.68|–|–|39.49|1.018|
|2|26.60|1.08|.55|.93|1.08|1.08|21.40|.88|.82|31.46|1.040|
|4|28.93|1.09|1.12|.36|2.39|1.04|13.27|1.16|.36|36.27|1.035|
|8|35.09|1.08|.99|.36|3.57|1.00|8.24|1.16|.32|44.50|1.041|

**Where does the wall growth come from?** Additional diagnostic within
the frozen main window, `stages.*.paired_8_minus_4.tail`: for the wave
that finishes the prefix last (first slot breaks ties), its **start**
relative to earliest entry shifts +11.345 µs and its own prefix shrinks
4.93 µs. Latest entry irrespective of winner shifts +11.40 µs. This is
not direct evidence of scheduler stalls. Earlier waves can be computing,
writing or reducing; those intervals can overlap later admissions.
Do not sum wave delays over the entire grid. Paired medians by regime:

|Natural|Bodies|Wall main|Latest entry|Wave main|Wall write|Wall sync|Wall read/add|Wall D|
|---|---:|---:|---:|---:|---:|---:|---:|---:|
|One|116|+17.505|+21.855|−2.80|−.04|0|+3.562|0|
|Split|412|+4.900|+9.745|−5.30|−.04|0|+.777|0|

**Stochastic cross-check.** `tools/ga3_10/pc.py:dispatches,process,summary`,
`graph/ga3-10/pc.jsonl`. All 67,584 targeted dispatches bound to the
registered jobs, device, grid and loaded descriptor. 307,618 samples
matched exact operations. 105,620 other-dispatch samples ignored. One
target-dispatch record had a **different code object** (dispatch 1528,
g=8, expected 8, got 3, PC offset 5776). First decoder stopped. Quarantined
that single sample under `refused`, never remapped it. No clock data lost.

|g|Bodies with samples|Samples|Loop|Poll|Partial|Election region|Read/add|
|---:|---:|---:|---:|---:|---:|---:|---:|
|1|313|125801|71075|0|0|0|0|
|2|299|62016|1956|18373|809|602|3492|
|4|270|57002|1276|0|1004|1314|18105|
|8|257|62799|1040|0|766|1121|24678|

Only 256 bodies supplied samples on **all four** arms, 325 on any.
Zero samples are not zero cost. The g=2-only poll and increased reducer
residency on the election path are consistent with the clocks; availability
and concentration differ by arm. No PC count enters a price.

**Original-only positive-slower contrasts.** `:measured_delta` uses
`tools/ga3_10/attribution.py:drifts,calls,diagnostics`. First pass only;
between is on unchanged baseline in pp, scaled by the measured ratio
when resolving. Resolved sign hits / predicted gain hits:calls below.
Every edit stays off: the population was already exposed, and all
three contrasts here are *from 1*, not a claim of untapped opportunity
on shipped natural splits.

|g/1|Median %|Between|Resolved|F0|F1|F2|
|---:|---:|---:|---:|---|---|---|
|2|−25.23|.743|517|503 / 390:411|491 / 390:425|490 / 390:427|
|4|−17.25|.686|499|480 / 317:348|431 / 325:419|430 / 325:420|
|8|−2.71|.795|503|435 / 193:198|379 / 257:406|386 / 257:399|

**Capture proof.** `3dbf6bfcbbd`, `graph/ga3-10/receipts.json:runs`,
`tools/ga3_10/audit.py:audit,transcript` and `attribution.py:private`.
ROCm 7.2.0, gfx942, 304 CUs, M3000100, 750 W, reported 100 MHz wall
counter; actual before/after clock snapshots in each run, not assumed
constant under load. Eight-body pilot on GPU 0; validation, events and
profiles on GPUs 0–5, identical device and gate digest per body. All
2,112 arms × four patterns × two poisons passed. All 33,792 primary and
3,456 repeat clock buffers passed (58,956,480 + 6,088,320 wave records).
First PC staging attempt did not produce a pool run; the sole full
profile run is `pc2`. Six workers exited 0. Pool elapsed seconds / idle
fraction in assigned-device busy sensors: pilot 71.179/.112, validate
50.388/.286, events 79.629/.173, profile 251.591/.105. Periodic `ptq`
ownership polls missed 2, 8, 10 and 16 respectively; the busy sensors
and locked start/exit records are separate. Locks released by ~16:37:08
PST after S1's clock correction. S2 device isolation for local HIP work.

```sh
# Acquisition recipe only, not a request to rerun the expired contract.
# Under tools/ga3_10/transfer.sh with PT_POOL_HOST set privately:
# pilot pilot1 0; validate gates1 0,1,2,3,4,5; events events1 0,1,2,3,4,5; profile pc2 0,1,2,3,4,5
export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OPENBLAS_NUM_THREADS=1
data="$HOME/pt-data/codex-ga3-10"
python3 -B -m ga3_10.events "$data/events1"
python3 -B -m ga3_10.pc "$data/pc2"
python3 -B -m ga3_10.attribution --private # omit --private for public summaries only
```

## 5. One new weight: the cost of refilling a resident grid [S5]

**Decision before the exposed replay and before any E or F price.**
Keep the `GSU → grid = tiles × parts` constraint. Change the weight of
`GRID_FILL → main completion frontier → TIME`, **not** the reducer. The
shift in last entry in §4 is large enough to explain the growth even
as K work per wave falls. No additional election price is justified.
There is a smaller read/add effect, which this term does not address.

**Hypothesis and identification.** On a single-resident kernel, let
`R(g) = ceil(grid(g)/304)`. For both g=4 and 8 on the same elected path,
require `R(g)>1`. The first start to last start interval divided by
`R(g)−1` is an effective service interval per preceding cohort, `I(g)`.
This includes earlier work that can delay admission; it is not an
isolated scheduler latency. Approximate that interval by a per-WG
constant plus work proportional to K/g. The intercept `2 I(8) − I(4)`
cancels the latter within body. Do the **same cancellation** on what
the main model already pays per round:
`Q(g) = (pre_service_us(g) − 9900/2100) / R(g)`. This removes the
one-time launch, includes the non-tree epilogue and excludes the F2
winner service. `596d61bbfae:shared/origami/include/origami/heuristics.hpp:KERNEL_LAUNCH_OVERHEAD`,
`shared/origami/src/origami/gemm.cpp:compute_total_latency`,
`gemm_extensions.cpp:schedule,estimate_with_mechanisms` at that revision;
`tools/busyrate9/reduction.cpp:service` and `tools/ga3_10/contract.py:references`.
Use one constant, the **median signed within-body intercept difference**
over the 223 qualifying primary bodies (no trimming negative values).
The preliminary stage calculation gives 3.716 µs, positive on 213/223.
Neither the uninstrumented GEMM times nor the copy totals enter it.

With `H(g) = ceil(grid(g)/(304 × CUOccupancy))`, add exactly
`M(g) = 2100 × constant_us × (H(g) − H(1))` **reference cycles** to F2.
This counts only extra resident cohorts induced by splitting, not a
second bill for prior K iterations. The first cohort, unsplit endpoint
and any split without a refill get no extra cost. Do **not** divide
Origami's existing round count by occupancy. Applying the new term at
other occupancies, on the fixed g=2 path and on GA2 are transfer
hypotheses. Occupancy here is the incumbent descriptor, not a counter.
Assumptions include uniform cohort service, affine scaling over 4→8,
and no separation of early reductions from admission skew. This is a
stage-derived approximation, not a calibrated law of scheduling.

**Forecast interface [before pricing].** In the same push, strict S→T
only, stock/ext/F0/Fp/F1/F2/**F2+GA3**/zero on E (seed 10030) and
stock/ext/F0/Fp/F1/F2/**F2+M**/zero on F (10031). Both names denote
F2 + the *same* M. E primary F2+GA3−F0; F primary F2−F0. The extra F
arm is secondary per S5, not a change to the GA2 primary.

**F support [packet-only screen].** `71433c1df17:graph/eval10/f-{plan.json,packets.tsv}`,
`tools/perfwave9/protocol.py:bind,validate` at that pin. All 132 helpers
are 256-thread launches. Eight have different helper digests and
geometry; another 28 fall below the lowest calibrated element count,
even counting all batch instances. The R17 profile was measured at batch
one. `tools/busyrate9/post.py:registration,estimate`,
`tools/busyrate9/reduction.py:inputs`, `reduction.cpp:service`. Preserve
the calibrated service unchanged where supported. For the **union** of
unsupported helper shape/identity and batch > 1, retain the original
native post at each clock (F1=F0 and F2=Fp); record support and score
all 132, with support subsets secondary. No extrapolation, replacing
an incumbent, treating a batch as one GEMM, or dropping a difficult row.

## 6. Exposed CPU replay [calibration only]

Rule `bc029cffa86`, `tools/ga3_10/frontier.py:calibration,intercept,price`.
`graph/ga3-10/refill.json`: the primary median observed and already-paid
intercepts are 6.398 and 2.614 µs. The median *paired* excess is
**3.7157803271771606 µs**, the only new constant. The separate 21
qualifying repeats give 3.530 µs (21 positive), not used for pricing.
`ga3_10.contract` reproduced all 2,112 registered endpoint prices
byte-for-byte. `tools/ga3_10/replay.py:predict,contrast` applies M on
those same main packets. `graph/edits/codex-ga3-10-frontier.json:measured_delta`.

|g/1|Changed / 528|F0 error|F1|F2|F2+M|F2+M signs|F2+M gain precision|
|---|---:|---:|---:|---:|---:|---:|---:|
|2|84|.12854|.19841|.15797|.15100|490/517|390/427|
|4|251|.12975|.38054|.33913|.28995|448/499|323/397|
|8|416|.38093|.55030|.49370|.35081|415/503|255/366|

These are median absolute log-ratio errors. The term helps relative to
F2 at all three counts but beats F0 only at eight. No natural-split
body incurs an extra resident refill at two. Restricting to the 116
natural-one incumbents, predicted gains are **0/15, 0/6, 0/2**. No
deployment; these data do not validate a new weight. Keep the term and
primary as specified, including if they lose. E and F still unpriced.

```sh
export OPENBLAS_NUM_THREADS=1 HIP_VISIBLE_DEVICES=-1 PYTHONPATH=tools
unshare -rm sh -c 'mount --bind /dev/null /dev/dxg &&
  PYTHONPATH=tools:$HOME/pt-data/codex-busyrate9/native/py python3 -B -m ga3_10.contract'
python3 -B -m ga3_10.replay
python3 -B -m pytest -q tools/ga3_10
```

## 7. Joint test contract [S7, before E/F pricing]

**Expect E's primary to fail unless the new panel differs from P20.**
The following are calibration errors, not held-out estimates. P20's
natural-split analogues pool all natural counts, comparing the given g
to 1. Inverting both ratios leaves absolute log error unchanged.
`graph/edits/codex-ga3-10-frontier.json:measured_delta`, `tools/ga3_10/forecast.py:expectation`.

|E cell|P20 analogue|F0|F2|F2+GA3|
|---|---|---:|---:|---:|
|GA3/g1|natural-one, 1→2|.09499|.21957|.14887|
|GA3/g2|natural-split, 2 vs 1|.13421|.15163|.15163|
|GA3/g4|natural-split, 4 vs 1|.10453|.31196|.29058|
|GA3/g8|natural-split, 8 vs 1|.28951|.46896|.36205|

**Primaries unchanged.** S7 adds a key secondary on each panel:
F2+GA3 minus F2 on E, F2+M minus F2 on F. This isolates the new weight.
Expect a reduction in error vs F2 at 4 and 8; no assumption of transfer
to F's GA2 helpers. Score the primary and secondary separately for the
whole panel and by registered cell. Use the difference of medians of
absolute natural log-ratio errors, 10,000 paired body draws from the
full first pass in registration order. Restart NumPy `default_rng` with
the same panel seed (E 10030, F 10031) per comparison and cell. Require
the 97.5th percentile **strictly below zero**; empty cells have no test.
Secondary intervals are descriptive, not multiplicity-adjusted and not
a rescue for a failed primary. S9.3/S9.4 apply separately to resolution
and enablement (`tools/ga3_10/forecast.py:primary,record`).

**Blind checks.** `tools/ga3_10/roster.py:prepare,material,fallback`,
`graph/ga3-10/admission.json:panels`. Replayed both draws with decoder
`71433c1df17`, registrations `2301a8476b9` and `26faa6a8a63`, and both
gate streams at `02b0700c7d6`. All 506 E and 132 F jobs are strict ST,
no failed arm or timing pair in either gate. E has 506/506 MBSK=0.
F retains the native post on 20 strided batches, 8 other helpers and
22 additional out-of-profile sizes. `tools/ga3_10/forecast.py:preflight`
checked all 638 paired graph closures including true batch, flags and grid
without estimates. `:rehearse` matched both endpoints and all inherited
strict deltas on 366 **exposed C** power-of-two cases, 183 per GA mode;
Fp and F0 also agreed with the fallback calculation on all 183 GA2.
For GA3 the credited tree is part of the live epilogue, not a constant
parallel post (`tools/busyrate9/reduction.cpp:service`); only the new
winner charge is clock-invariant (`tools/ga3_10/factorial.py:factorial`).
23 focused tests and Ruff passed. No change to the weight at `1d85937ff19`.

```sh
# From polymorphic-tensile/. CPU checks, no E or F estimates.
bash tools/ga3_10/blind.sh roster
bash tools/ga3_10/blind.sh forecast --preflight
bash tools/ga3_10/blind.sh forecast --rehearse
```

## 8. F stock refusal [before completing either forecast]

The first `bash tools/ga3_10/blind.sh forecast --write` at 17:11:43
PST, `c69c937604a`, failed closed inside F's stock subprocess. The
process emitted no prices, not even a partial row. Neither F's extension
nor its ladder ran. E admission checked, **no E price attempted**. No
output file or registry change. No labels. See `tools/ga3_10/forecast.py:admitted,freeze,reference`
(F first, stock before any nested arm, emit only after all rows).

**Diagnosis from inputs.** Exactly one nonzero A/B cache hint, on F
`pw10-8098acbaa57f1c63`: float, TN, 64×128×256, batch 304, 64×128×32
tile, NonTemporalB=4, packet-verified ST. The cache-line divisibility test
passes, but neither dimension ratio exceeds 5. Both arms are therefore
refused by `e10dc9621408:shared/origami/src/origami/gemm.cpp:is_config_feasible`
lines 725–741. `:compute_total_latency` returns DBL_MAX at 3430–3433
**before** costing. This is a ranking filter, not failure of the live
kernel (`02b0700c7d6:graph/eval10/f-gate.json:rows`). All 506 E and the
other 131 F have both hints zero. Do not change cache hints, kernel or
launch, subtract sentinels, impute a tie, silently discard or draw another
row.

**Proposed before retry:** keep all 132. Record both stock refusals
explicitly. For that one already-dispatched incumbent, use the identical
analytical expression *after* the ranking filter including NonTemporalB,
marked conditional, with no change to native charges, rates or M. Show
the strict stock-only denominator (131) separately from the full
conditional ladder. It is a batched F32, so already outside both the
helper profile and pressure model, and grids 304→608 fit the same
resident cohort (occupancy 2). Thus F0=Fp=F1=F2=F2+M for this case;
the common price need not be zero. No E change, no change to either
primary, secondary, seed, exposure or gate.

**S9 approved.** `tools/ga3_10/conditional.cpp:dispatched_latency` calls
the same timestep × timesteps + launch + parallel helper expression as
`596d61bbfae:shared/origami/src/origami/gemm.cpp:compute_total_latency`
after ranking on the static gfx942 F32 path. It supplies that scalar
at the single stock call site in the pinned `gemm_extensions.cpp`,
in a private CPU translation unit. All cache, grid, schedule and clock
work is the original native code. No installed source, selector, packet
or launch changes. `tools/ga3_10/conditional.py:eligible,refusal,costs`
require the registered F identity, both hints and a matching DBL_MAX
from the stock, extension and clock builds. In the **conditional**
row only, the stock slot is the post-filter analytical reference,
not an accepted stock estimate. Metadata: `stock_refusals`,
`strict_stock_bodies`, `rows[case].conditional,stock_refusal`, and
`*-components.jsonl:arms[arm].stock_refusal,conditional` with hashes.

`bash tools/ga3_10/blind.sh forecast --preflight` checked hints for
all 638 cases. `--rehearse` reproduced the 366 exposed C contrasts.
C has no GA2 F32, so `conditional.py:rehearse` also constructed 76
synthetic GA2 batch controls from C F32 endpoints (128×128×4096,
batch 3). At both clock settings, they reproduced all ordinary native
prices exactly at B hint 0. With B hint 4 they returned finite
conditional prices alongside sentinel refusals. These CPU checks
do not evaluate either held-out panel. 24 tests and Ruff passed.

## 9. Joint freeze [before any label release]

Adapter `948a98dee79`, `bash tools/ga3_10/blind.sh forecast --write`
17:22:31–17:23:25 PST, one completed forecast, then
`orchestration/bin/ptq freeze` for each file. No timing by the builder.
`graph/edits/codex-ga3-10-forecast.json:panels` binds both registrations,
streams, paths, tests, and endpoint bills. Full ST deltas for eight
methods per body, 506 + 132 distinct bodies, all 1,276 endpoint vectors
positive and finite. Strict stock coverage E 506, F 131 (§8). All
forecasts closed together. No change after publication.

|File in `graph/ga3-10/`|SHA-256|
|---|---|
|`held-e.json`|`fc36e58af93fede2b73b8591dcad06e1275f7bf752769162d97530fc8c960d49`|
|`held-f.json`|`bdd9ae3ff1827d43412f96bfb82a16b69b23302b5021fd15c6c15add08e1dc1e`|

## 10. Identification limit [frozen inputs only, before reading labels]

S11 acknowledged. Joint freeze `c7a432d1b9e` on origin **17:24:12 PST**,
E verified by evaluator **17:25:06**, E receipt `ccb1fd67415` pushed
**17:26:02** (`graph/eval10/e-release.json:peer`, SHA-256 `e61538851a34…`).
Both `ptq check-frozen` calls passed, S2 smoke 31 suites / 775 tests,
136 s. No repricing. This is a post-freeze support check, not a change
to §7. `PYTHONPATH=tools python3 -B -m ga3_10.support` reproduces
`graph/ga3-10/support.json:panels` from the publication, no timings.

**Correction to my expectation, not the test.** E cannot show the
expected improvement over F2 in natural g=4/8. All **378** natural
splits in E and all **21** in F use automatic GSU. For `g>1`,
`g ≤ floor(304/tiles)`; consequently `g × tiles ≤ 304` and **both**
endpoints have H=1, even for occupancy one. The paired secondary must
be exactly 0 [0,0] in each such cell for *any* labels. See
`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:calculateAutoGSU`,
`tools/steer8/regime.py:auto_gsu`, `tools/ga3_10/support.py:activation`.
P20 **forced** 4 and 8 on every eligible body, not the same experiment
as removing a natural 4 or 8. The original P20 expectation in the
freeze stands as an incorrect transfer prediction. These panels test
M only on a 1→2 intervention, **not** on 4→8 election-path refills.

|Cell|n|M changes price|Largest split grid|Most gain calls by any method|
|---|---:|---:|---:|---:|
|E natural 1|128|103|1212|9|
|E natural 2|128|0|304|4|
|E natural 4|128|0|304|1|
|E natural 8|122|0|304|0|
|F batch 1→2|20|11|1824|0|
|F batch removal|0|0|–|0|
|F large 1→2|91|73|1280|10|
|F large 2→1|21|0|304|0|

No method has 20 gain calls in any cell. **No S9.4 pass is possible**
regardless of precision. Still report actual precision and the two-floor
test. Keep the full registered paired tests. Describe activated additions
separately to distinguish dilution from a price that moves the wrong way.

## 11. E held-out result [S7, S12, S13]

**Primary failed.** Over all 506 incumbent GA3 edits, F2+GA3 minus
F0 is **+.05185 [+.03273, +.06724]** in median absolute log error.
The **key secondary passed**: F2+GA3 minus F2 is **−.01193 [−.02547,
−.00660]**. This validates M as an increment to F2 here, **not** as a
better model than F0. It did not change a single removal. Keep edits off.

`graph/edits/codex-ga3-10-e.json:tests`, `graph/ga3-10/e-observed.jsonl`.
Positive observed means slower, medians over first passes. Seed 10030,
10,000 paired draws, full registration order, no repeat pooling or filtering.
Per cell the last two columns are differences of medians and 95% intervals.

|S→T|n|Observed %|F0|Fp|F1|F2|F2+GA3|vs F0|vs F2|
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
|All|506|+84.06|.19911|.14107|.32437|.26289|.25096|+.05185 [.03273,.06724]|−.01193 [−.02547,−.00660]|
|1→2|128|+42.05|.15051|.13724|.21024|.22717|.16648|+.01596 [−.04522,.04926]|−.06069 [−.09544,−.01814]|
|2→1|128|+35.49|.17737|.07003|.25524|.11328|.11328|−.06409 [−.08337,−.03020]|0 by construction|
|4→1|128|+100.30|.34494|.17250|.48319|.26899|.26899|−.07594 [−.11848,−.00728]|0 by construction|
|8→1|122|+306.13|.24868|.18779|.47468|.39774|.39774|+.14906 [.08992,.19872]|0 by construction|

**S12 restricted, defined from predictions before labels.** M was
exercised on 103 adds. 89 individual errors fell and 14 rose. Median
.22460 → .14876, difference **−.07584 [−.11668, −.00329]**. The
17:29:22 steering amendment (`4f86f7dd764:notes/claude-steer-10.md:S12`)
was **after timing**, before public labels (17:29:41). It withdrew the
natural-split transfer expectation rather than changing any prediction
or primary. My §10 support counts were already public. Do not infer that
the slope or mechanism is correct from this test on one forced split.

**Clock vs service.** Fp minus F0 −.05804 [−.06845,−.04546], negative
in all cells (−.01327, −.10734, −.17243, −.06089). At the same pressure
clock replacing native service **increases** error: F2 minus Fp +.12182
[+.10663,+.14006]. On the active 103, the median signed log error on
the split bill is −.22460 for F2 but **+.13797** for Fp. Adding M can
compensate a low F2 bill without being additive to the native bill.
Fp is a **post hoc** choice among frozen arms; it needs fresh confirmation.

|Model|Error|Signs / 499 resolved|Resolved gains / predicted|Above two floors|
|---|---:|---:|---:|---:|
|Stock and zero (each)|.61007|0|0/0|0/0|
|Ext|.23209|495|2/7|2/5|
|F0|.19911|495|2/7|2/5|
|Fp|.14107|495|2/9|2/8|
|F1|.32437|491|1/9|1/9|
|F2|.26289|491|1/9|1/9|
|F2+GA3|.25096|491|1/9|1/9|

Always predicting slower gives **495/499**. F2+GA3 per cell: 119/124,
123/125, 127/128, 122/122 signs and 1/9, 0/0, 0/0, 0/0 gains in
table order. 0/0 = no calls, not perfect precision. No S9.4 pass.
The 52 replicas give .944 pp median between-run drift, 3.600 pp median
within-run SD across primaries and 2.394 pp median combined floor. None
of the seven effects below 3% resolves twice.

**Replay.** `PYTHONPATH=tools python3 -B -m ga3_10.score E ecc2b513b9b`
(`tools/ga3_10/released.py:evidence_for,ordered,observations`,
`score.py:paired,analyze`): verified public receipt and job hashes, 8
locked workers, every same-arm fingerprint, all 558 first/repeat pairs,
all published labels, all methods' error, signs and gain counts and both
paired intervals overall and by cell. These are public slot summaries,
not access to private worker transcripts. Earliest clock-bracketed
dispatch 17:26:58.179–.413 PST. Eight MI300X, 750 W, M3000100, ROCm
runtime/driver 70226015, 8 ABBA/BAAB blocks × 4 slots (4 warm, 48 hot).
60.007 s, 17.17% sampled idle vs ptq 10.43% including locks. Metadata
and clocks `ecc2b513b9b:graph/eval10/e-trace.json:start.before,end.after,ledger`.
29 focused tests and Ruff passed.

## 12. G confirmation contract [S13/D11, before G pricing]

Use the **unchanged** `c7a432d1b9e` adapter sources and profiles,
including Fp, on a fresh disjoint GA3 registration. `held-g.json`:
stock/ext/F0/Fp/F1/F2/F2+GA3/**Fp+M**/zero. Fp+M is pure composition:
call the very same `tools/ga3_10/frontier.py:price` on Fp's endpoint,
assert its extra cycles identical to those frozen into F2+GA3. No new
weight, training, prices on E, or change to input kernel. On additions
Fp+M risks overpricing an already-high Fp bill (§11). The clock hypothesis
predicts lower absolute log error on E-like rows for Fp vs F0.

**Primary** Fp minus F0 only on E-like contrasts (1→2 and natural
2/4/8→1). **Secondaries** F2+GA3 minus F2 and Fp+M minus Fp on rows
where M changes the forecast; report forced 1→4 and 1→8 separately.
Same first-pass paired statistic, 10,000 draws, seed 10032 restarted for
each population. S9.3/4 apply. F's receipt `96010590473` is public;
defer reading F labels while the new forecast is open.

**Registration and disclosure.** `6f3734fd332:graph/eval10/g-plan.json`
pins 500 E-like cases (128/128/128/116) followed by two separate cells
of 128 forced 4 and 128 forced 8 additions. `tools/ga3_10/confirm.py:check_sources,compose`
requires the E adapter hashes, graph, tables, builds, decoder and exact
F2 increment. The wrapper appends only the additional Fp+M endpoint
and checks every inherited percentage unchanged. `confirm.sh --check`,
34 tests (including four synthetic compositions and a mismatched-price
negative test), Ruff passed. No G estimate yet.

At ~17:41 PST a query for S13/G in the evaluator status matched a line
that **also contained the qualitative F verdict** (failed primary,
inconclusive refill). No F labels, numerical scores, intervals or raw
timings opened. F was frozen and released independently and is GA2;
G is GA3. The wrapper and composition tests already existed; the only
subsequent changes before admission bind the G plan, cells, exclusions,
and hash replicas and alias a module import. No change to model code,
constant, G estimands, intervention or ranking. G remains blind. This
is not a claim that I was blind to all prior-panel outcomes.

**G admission.** `bash tools/ga3_10/confirm.sh --admit 7e93a8b066e`
at `c17c3c60cfd`; `graph/ga3-10/g-admission.json` `dba9b1e60a52…`.
`tools/ga3_10/confirm.py:history,material,admit` replayed the prior census,
including all F aliases: 13,482 UIDs, 8,020 symbols, 7,238 bodies,
7,166 problems. Exact history digest matches G; all 756 are distinct
and disjoint. Rechecked 77 hash replicas, 1,512 serialized protected
ST packets against closures, the untimed four-pattern gate per arm,
non-temporal hints zero, all 756 MBSK prefetch modes zero. No G price
or timing in this admission. No change to the tested adapter or wrapper.

**G freeze.** `fd1a4fa51f3`, `bash tools/ga3_10/confirm.sh --write`
17:46:19–17:47:01 PST, one run. `orchestration/bin/ptq freeze
graph/ga3-10/held-g.json`. No access to G timings or labels. SHA-256
`edb5d0781151b9bc6965523bcb6106be5f191e1f76151d54e713e4288efbf02a`.
`graph/edits/codex-ga3-10-g-forecast.json:evidence` binds the wrapper,
admission and unmodified component bills. Checked all 756 contrasts,
both increments on all 1,512 endpoints, and identical E adapter and
refill objects. The extra Fp+M slot immediately precedes zero.

## 13. F held-out result [GA2, S9 and S12]

**Primary failed.** On all 132 strict edits F2 minus F0 **+.02512
[+.00892, +.04695]**. F2+M minus F2 **−.00471 [−.01724, +.01003]**:
inconclusive. D's improvement does not transfer to these strata. No
retuning or selection. `graph/edits/codex-ga3-10-f.json:tests`,
`graph/ga3-10/f-observed.jsonl`. Same statistic as §11, seed 10031.

|S→T|n|Observed %|F0|Fp|F1|F2|F2+M|F2 vs F0|F2+M vs F2|
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
|All|132|+17.70|.11478|.12650|.12189|.13990|.13519|+.02512 [.00892,.04695]|−.00471 [−.01724,.01003]|
|Batch 1→2|20|+70.99|.14624|.20002|.14624|.20002|.16587|+.05378 [−.00293,.12736]|−.03414 [−.05031,.00317]|
|Batch removal|0|–|–|–|–|–|–|no test|no test|
|Large 1→2|91|+16.45|.09570|.11397|.10789|.12538|.12451|+.02968 [.00666,.05322]|−.00087 [−.02063,.01073]|
|Large 2→1|21|+2.84|.21639|.18418|.21013|.16959|.16959|−.04680 [−.18912,−.01210]|0 by construction|

**S12 restricted, defined from predictions before labels.** 84 adds
(11 batch, 73 large), .13470 → .12734, **−.00736 [−.02603, +.01085]**.
Only 27 errors fell; 57 rose. This statistic compares medians, not the
median of paired differences. M not exercised on removals. Overall Fp
minus F0 **+.01171 [+.00141, +.03424]**: neither the E clock result nor
the refill gain transfers here. On removals alone F2 improves on F0
but still loses to predicting zero (.03330).

**Coverage, not an exclusion rule.** Strict stock: **131**, .16390.
The full reference slot including §8's conditional batch: .16402,
same as zero. Ext .11607. In `tests.diagnostic`, 82 with R17 helper
coverage give F2 minus F0 **+.04146 [+.01589, +.06340]**. On the 50
native-post fallbacks (including every batch), F1=F0 and F2=Fp,
**−.00093 [−.00339, +.03363]**. Hence removing fallbacks would not
rescue the primary. No replacement or post-label coefficient change.

**Prediction and decision.** 118 resolved; always slower hits 117.
F0/Fp/F1/F2/F2+M hit 111/110/112/110/111 with **0** resolved gains
among 9/10/8/10/9 calls (8/9/7/9/9 above two floors). F2 per populated
cell: 20/20, 80/87, 10/11 signs, 0/0, 0/10, 0/0 gains. Of F2's ten
calls seven regressed and three were unresolved. Median between-run
drift .843 pp, within-run SD 3.031 pp, combined floor 1.299 pp. None
of the 14 effects below 3% resolved twice. No S9.4 cell; leave off.

**Replay.** After G publication `31ce5fd7317` (17:47:41 PST),
`PYTHONPATH=tools python3 -B -m ga3_10.score F 7c0711a7c9a` verified
132+15 public slot pairs, labels, unchanged fingerprints, intervals and
score summaries as in §11. `96010590473` receipt pushed 17:30:50,
earliest dispatch 17:31:02.597–.825. Same eight locked MI300X and
configuration as E, 28.998 s / 18.46% idle (ptq 30.61 s / 15.35%).
Metadata and clocks `7c0711a7c9a:graph/eval10/f-trace.json:start.before,end.after,ledger`.
No-write replay byte-identical. 34 focused tests and Ruff passed.

## 14. G confirmation [GA3, S13/D11]

**Confirmed, magnitude only.** On the 500 E-like edits Fp minus F0
**−.061385 [−.072743, −.046488]**. Individual errors decreased for
284, were unchanged for 153 and increased for 63. All four primary
cells favor Fp. The pressure profile keeps native reduction: replacing
it at the same clocks (F2 minus Fp) costs +.07279 [.05079, .08462].
No model qualifies for enablement. This new result does not change the
failed primaries on E and F, or establish transfer to a new device.

`graph/edits/codex-ga3-10-g.json:tests`, `graph/ga3-10/g-observed.jsonl`.
First-pass observations, median absolute log errors, differences of
medians, percentile 95% intervals on 10,000 paired body draws, seed
10032. The last two cells are **not** in the primary population.

|S→T|n|Observed %|F0|Fp|F1|F2|F2+GA3|Fp+M|Fp vs F0|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
|E-like|500|+48.73|.19578|.13440|.29807|.20718|.20587|.14092|−.06138 [−.07274,−.04649]|
|1→2|128|+10.29|.12646|.10946|.05377|.04449|.04249|.12081|−.01700 [−.03537,−.00647]|
|2→1|128|+34.18|.13513|.08042|.21912|.10967|.10967|.08042|−.05471 [−.09038,−.02471]|
|4→1|128|+102.02|.41481|.18855|.49879|.26319|.26319|.18855|−.22626 [−.25803,−.19291]|
|8→1|116|+298.66|.36472|.21502|.52193|.40154|.40154|.21502|−.14970 [−.19001,−.09516]|
|Forced 1→4|128|+162.33|.23680|.19424|.62883|.63186|.40589|.24703|−.04255 [−.05445,−.00043]|
|Forced 1→8|128|+191.71|.77089|.73311|.68000|.67742|.42593|.79442|−.03778 [−.09237,−.01077]|

**Key secondaries, price movers only.** Natural removals: M not
exercised (0 by construction). Identical support and identical extra
cycles for each pair of arms. The two forced cells use *different*
incumbents. Do not subtract them as a 4→8 experiment.

|S→T|n|F2+GA3 vs F2|Fewer errors¹|Fp+M vs Fp|Fewer errors¹|
|---|---:|---|---:|---|---:|
|1→2|113|−.00453 [−.00750,+.00106]|84|+.00914 [+.00302,+.01962]|4|
|1→4|128|−.22597 [−.25577,−.15574]|127|+.05279 [+.01712,+.08461]|23|
|1→8|128|−.25149 [−.33234,−.17278]|128|+.06131 [+.04135,+.08427]|6|

¹ Bodies with smaller absolute log error. No ties. **Not a universal
additive cost.** Before M, the median signed split error on forced 4
and 8 is −.63186 and −.67742 for F2, but **+.16611 and +.73311** for
Fp. A positive charge reduces the deficit on F2 while aggravating
Fp's overestimate. This is evidence for a correction *conditional on
the service bill*, not proof of what part of the native bill pays for
refills. No add-on for Fp. F2+GA3 still loses to F0 on forced 4.

|E-like 500|Error|Signs / 485 resolved|Resolved gains / predicted|Above two floors|
|---|---:|---:|---:|---:|
|Stock and zero (each)|.39695|0|0/0|0/0|
|Ext|.22373|473|2/12|2/11|
|F0|.19578|473|2/12|2/11|
|Fp|.13440|477|5/14|3/12|
|F1|.29807|474|1/8|1/8|
|F2|.20718|475|2/10|2/9|
|F2+GA3|.20587|475|2/10|2/9|
|Fp+M|.14092|477|5/14|3/12|

Always slower hits **475/485**. Of 14 Fp gain calls, five won, three
lost and six were unresolved. In cell order excluding the pooled row:
121/121, 114/121, 127/127, 115/116, 123/128, 128/128 sign hits;
2/6, 3/6, 0/1, 0/1, 0/4, 0/0 gains. **No S9.4 cell.** One G drift
sample (77 repeats; leave out own UID); median drift .707 pp, within-run
SD 4.078 pp, combined floor 2.213 pp across 756. None of the 13 small
effects resolved twice. No exclusions or pooling of repeat labels.

**Replay.** G verified at 17:48:11 PST, receipt `36450bb0f45` pushed
17:49:28, first dispatch 17:50:18.013–.220. Same eight locked MI300X,
750 W, M3000100, HIP 70226015, 93.508 s / 14.28% sampled idle (ptq
95.14 s / 6.59%). Clocks and metadata `27330ac1f6a:graph/eval10/g-trace.json:start.before,end.after,ledger`.
`PYTHONPATH=tools python3 -B -m ga3_10.score G 27330ac1f6a` replays
756+77 public ST pairs with unchanged gate fingerprints. The first-pass
and repeat labels, per-cell gains, signs, error and paired intervals
match the evaluator. `tools/ga3_10/released.py:confirmation,composition,observations`,
`score.py:populations,confirm_score`. No repricing. E/F/G no-write
replays reproduced all six files. 36 focused tests and Ruff passed.

## 15. S17/D12: independent clock check [contract before counters]

**Graph hypothesis.** On the same GA3 incumbent, the warm L2 miss
pressure and grid inputs to Fp predict dispatch-average GHz better
than holding the reference **2.100 GHz** fixed. Test the clock, not
latency or kernel choice. No new price. Freeze both ST endpoints,
including the unchanged F0 rate as a diagnostic, before any profiling.
`tools/busyrate9/reduction.py:pressure`, `neighbors.py:rates`,
`graph/ga3-10/g-components.jsonl:arms.*.f2.clock`. Use **exposed G**
only, never L. In each G intervention × input dtype take the first up
to 12 by SHA-256 of `ga3-clock:` + UID among bodies with both exposed
median times ≥150 µs (`0aa4ac59026:graph/ga3-10/g-observed.jsonl`).
Duration screen raises the yield above the R2 instrument floor; it
limits inference to longer cases. No replacement by outcome.

**Instrument.** Primary MI300X pool, 750 W, locked `ptq timed` workers
outside L timing. Use rocprofv3 on the original kernels and one counter
pass. For each dispatch, C = profiler end − start (ns); G and B =
`GRBM_COUNT` and `GRBM_GUI_ACTIVE` **per XCD** (select each of eight,
sum within die); Q and W = `SQ_BUSY_CU_CYCLES` and `SQ_WAVES` summed
over all engines and dies. GHz = **mean over eight dies of (G − H)
divided by C**, not sum/C, B/C, Q/C or an event time. Q divided by
304 × mean(G − H) is a duty diagnostic. Report raw mean(G)/C too.
Revalidate the CLI collection window independently on each GPU with
the R1–R2 controls (`tools/busyrate9/clock.cpp:matrix`, `meter.py:ladder`).
H per GPU and XCD = median(G − C × stamped GHz) on 16 and 64 loops,
never on a GEMM. Seven samples per fill (76,152,228,304); require
positive corrected counts and median relative clock error ≤5% against
independent device stamps plus median absolute duty error ≤.05 on
1,024 loops, per fill. Report unsupported devices; no GEMM fit.

**Identity and estimand.** Bind the exact G packets and verify all four
bitwise gates. Six paired blocks alternating ST and TS, 32 warm launches
then one profiled dispatch of interest per visit. Require correct waves,
0 ≤ B ≤ G, positive corrected counts, mean ≥262,144 cycles, 1.05–2.31
GHz and duty in [0,1.05] (`tools/busyrate9/gemm.py:classify`). Report
all refusals. Take each endpoint's median over complete valid paired
blocks, ≥4 of 6, with all-six sensitivity. In G plan order, resample
**bodies**, keeping both endpoints together. Difference of median
endpoint |ln(assumed / measured)|, Fp minus nominal, 10,000 paired
draws, seed 10035, percentile 95%, pass iff upper < 0. Also report F0,
split vs unsplit and relative changes. If both endpoint populations
measure nominal (median absolute relative error ≤5% each), call Fp's
gain a fitted correction rather than evidence for a physical clock.
Profiler durations do not replace held-out latency measurements.

**L, separately.** D12 (`notes/claude-steer-10.md:S17` on the steering
branch) fixes the primary Fp minus F0 on all priced L rows, paired
body draws as above, seed 10034. Same nine arms, same G composition,
no weight or pricing change. Expect lower error on GA3 and GA2
removals; no improvement on GA2 adds and possible harm in F-like
strata. Keep the census of refusals by reason and stratum. No L
pricing before registration/admission or timing before publication.

**Clock freeze.** Contract `001c4966256` on origin. `tools/ga3_10/clock-build.sh`
prepares the exact G replay probe and R2 matrix control, replacing the
host collection loops only (`clock.patch`). Built with `ptpool.sh nogpu`;
no counters yet. `PYTHONPATH=tools python3 -B -m ga3_10.clock_plan --write`
binds 162 pairs, 324 rates per predictor. Exact equality to stored Fp
and F0 GHz at every endpoint. Counts f16/bf16/f32: G1 12/12/12, G2
12/12/2, G4 12/12/12, G8 2/3/3, forced 4 12/12/12, forced 8 10/9/1.
`graph/edits/codex-ga3-10-clock-forecast.json:predicted_delta,binaries`
SHA-256 `0a9853ecf63e1d10fad699de23db47e6f5e82fbfa700d4987864d5fa8c8ea943`.
`tools/ga3_10/clock_run.py:collect,locked` records CLI counter CSV
and gate transcripts; one control + first scheduled job on one device
as format pilot (not part of the test), then one full run. Sum W per
die too, to check the independently stamped control groups. Use 256
loop controls for diagnostics only. CLI profiles all warm launches;
only the 33rd of each GEMM visit enters the test. No A/B time labels.

## 16. Clock test result [S17, R24, S20/D13; exposed G only]

**The endpoint test passes.** On 121 supported bodies (242 endpoints),
median absolute log GHz error .34775 at nominal, .24354 F0, .10212 Fp.
Fp minus nominal **−.24563 [−.27335, −.21524]**. **Excluding GPU 1**
(sensitivity decided after R24, 106 bodies): **−.24835 [−.27929,
−.21353]**. Diagnostic vs F0 on all supported bodies **−.14142
[−.16802, −.11068]**. All-six subset (103 bodies) −.2430 [−.2733,
−.2108] vs nominal. Without subtracting the counter window, same
121 bodies −.1868 [−.2141, −.1585]. Seed 10035, 10,000 draws of
complete body clusters. `graph/edits/codex-ga3-10-clock.json:tests`.

**Not nominal; not a validated rate change.** S and T median measured
1.397 and 1.657 GHz, median absolute deviations from nominal 33.5% and
21.1%. With direction normalized, unsplit 1.559, split 1.454 GHz;
neither is within 5%. Fp's pressure assumption is closer to the
dispatch-average clock than either baseline. It is not merely a
correction to nominal-clock hardware on this population. But Fp's
median predicted T/S clock change is **−.98%**, observed **+15.80%**.
The strong endpoint result does not establish a physical explanation
for the latency delta, nor recover unprofiled frequency within the main
loop alone. No weights changed.

|Intervention|Registered|Valid pairs of endpoints|Fp median change %|Measured median change %|
|---|---:|---:|---:|---:|
|1→2|36|34|−3.42|+3.37|
|2→1|26|23|+36.95|+26.48|
|4→1|36|29|+59.40|+41.29|
|8→1|8|1|+12.26|+53.56|
|Forced 1→4|36|27|−3.82|+7.55|
|Forced 1→8|20|7|−8.05|+17.35|

**Instrument exception, no rescale.** On GPU 1, stamp 67
(zero-based, block 4, 76 groups, 1,024 iterations) counted **608
instead of 304 waves**, exactly double on all eight XCDs. The other
895 control stamps bound correctly. The first replay stopped here;
the provisional ledger entry `ga3_10_clock` quarantined the whole device
(20 bodies, 240 visits). S20, independently adjudicated on the control
after R24, makes that the sensitivity, not the primary. For the primary
keep all **seven** raw samples in both 1,024-loop validation medians,
including this outlier (stamp-derived GHz >10¹⁰, **not** a credible
physical reading). It does not enter H. The affected fill's median
clock and duty errors are .325% and .00253. All 32 device × fill checks
pass (max .503%, .02050), so GPU 1 stays in. No new run or replacement.
CLI H means across dies about 16.1–16.6k cycles; no SDK offset reuse.
All 1,296 gate fingerprints matched. Of 1,944 target dispatches **271**
were refused (252 short, 18 wrong waves, one range), including every
wave mismatch. Complete blocks per body 6/5/4/3/2/1/0: 103/14/4/2/0/2/37.
Selection by long duration and further truncation by counter support
matter, especially g8. Do not extrapolate to short calls or all G.

**Provenance.** Freeze `756321674ec` pushed and verified 18:13:42
PST, before any profiling. One transfer could not resolve the pool
alias inside a private namespace; one remote preflight lacked ROCm on
PATH. Both stopped before a worker. Use plain SSH for transfer only,
`PATH=/opt/rocm/bin:$PATH` for the remote controller; no local HIP or
profiler. `tools/ga3_10/clock-transfer.sh` steps with this environment,
`python3 -B -m ga3_10.clock_run pilot 0` (`ghzpilot2`) then `clock
0,1,2,3,4,5,6,7` (`ghz1`). Pilot 4/4 control cells passed, excluded.
The format check found a fill operation with the same 76-group shape;
require a unique full control sequence, never a kernel name.
Full session 02:18:13.646–02:19:04.483 UTC December 18 pool clock
(behind workstation), eight locked gfx942 M3000100, 750 W, ROCm
7.2.0, driver/runtime 70226015, 50.837 s / 16.79% idle from direct
samples, 22 missed ptq samples, idle before/after, eight clean exits.

`graph/ga3-10/clock-dispatches.jsonl`: first row contains telemetry,
clock metadata, validation stamps and worker seals. Next 162 contain
receipts and per-XCD observations in G order. Raw compressed CSV and
stdout (~88 MiB total run) under the session data directory `ghz1/`.
`PYTHONPATH=tools python3 -B -m ga3_10.clock_score` reproduces from
the archive; `--ingest ghz1` audits raw sources. `tools/ga3_10/clock_read.py:csv_rows,instrument,witness,exposures`,
`clock_score.py:validate,paired,metrics`. 39 focused tests, Ruff clean.

## 17. L library coverage [S17, blind admission; before any price]

**Inputs verified.** `bc6bb46321d:graph/eval10/l-plan.json,l-packets.tsv`,
`02708b6eb3b:graph/eval10/l-jobs.json,l-gate.json`. All 1,000 distinct
incumbents passed four live gate patterns per arm, no slot pairs.
`tools/ga3_10/library.py:material` verifies the pinned G/E decoder on
F's strided wire, **including GA3**. Rechecked 2,057 serialized packets
(2,000 mains, 57 helpers), commands, ST closures and 101 hash repeats.
GA2: 57 adds, **no removal**. GA3: 650 adds + 214/64/15 removals from
2/4/8. No A/B cache hint. This is class coverage, not traffic sampling.

**Disjointness.** Independent CPU rebuild of all ten compatible Equality
tables from source under S2, via the two scripts archived by `bash
tools/ga3_10/library.sh --build` (3 jobs; 854 kernels, 20 helpers,
103.99 s). `library.py:census,history,logic` verified all image digests,
reindexed Equality, checked the 1,000 exact key → index → recipe/ELF
assignments, and reproduced the full exclusions through G and Equality
alias closure. Excluded: 15,522 UIDs / 8,776 symbols / 7,996 bodies /
7,922 problems (digest `479ff17a7679…`). None selected. All 26 selected
logic files cross-checked against the correct tree, not just a basename.
943 GA3 MbskPrefetchMethod=0. The registration's population limits are
separate from adapter refusals; see `02708b6eb3b:notes/codex-eval10.md:E24–26`.

**Admission correction.** Initial admission stopped on the first
width-two PostGSU launch, before any price. As independently found in
`e8d90fde68a:notes/codex-eval10.md:E27`, `roster.py:fallback`'s
non-profiled F helpers consumed 256 elements/group. That assumption
does not extend to L. `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:4524`
(`generateOutputConversionCall`) gives 256 threads × v, v=1 at ≤2,048
elements, else gcd(M,4) here. `library.py:helper_support` verifies the
actual packet before applying the unchanged rule: retain native service
for different or out-of-range helpers. 49/4/4 helpers at v=4/2/1; 45 in
profile, 8 different helpers, 4 outside profile. **12 fallbacks, no
drops.** `graph/ga3-10/l-admission.json:post,native_fallback` binds each
case, packet and reason. `library.sh --admit` SHA `ab63496c9ce9…`.

**Estimand.** §15 remains fixed. Nine G methods in exactly the same order
on every row; `F2+GA3` denotes the identical M on either GA mode, not a
GA3 reduction charge. Fp vs F0 primary across priced cases; report by
GA × direction, input/output, layout, size and macro class. Also show
F2+GA3 vs F2 and Fp+M vs Fp as in G; no pass on a structural zero.
Report S9.4 by GA × direction, not pooled. Single-pass prices from
`forecast.py:priced` and `confirm.py:compose`; no new weight. `library.sh
--verify` repeats the admission and source checks without pricing.

**L freeze.** Admission replayed byte-for-byte; 47 tests, Ruff clean.
One `bash tools/ga3_10/library.sh --write` at `19e155a56da`, 18:40:13–43
PST. `orchestration/bin/ptq freeze graph/ga3-10/held-l.json` SHA-256
`b5dca6bdab45d14a108027b746854a87c8e91a9b780b857a8b8f15048558d273`.
No L timing or labels. Nine arms on all 1,000. No stock or other adapter
refusal on **any** endpoint. `graph/edits/codex-ga3-10-l-forecast.json:coverage`
reports each of 417 populated logic file × macro/size × GA/direction
strata and all 12 native fallbacks by packet and reason. Fp changes 11
GA2 adds / 213 GA3 adds / 179 GA3 removals vs F0. M changes 37 / 437 /
0 respectively. Verified every endpoint increment using `released.py:composition`
and `support.py:activation`. No change to G pricing code or profiles.

## 18. L held-out result [S17; library transfer]

**Primary passed for magnitude, not deployment.** On all 1,000 priced
incumbents Fp minus F0 **−.036442 [−.045701, −.026725]**. Individual
errors fell on 293, tied on 597 and rose on 110. No dropped dispatch,
label, or fallback. First passes in plan order; median absolute error in
ln(T/S); paired differences of medians, 10,000 resampled bodies, percentile
95% intervals, seed 10034 restarted per population. Observed % is median
100 × (T/S − 1), positive slower. `graph/ga3-10/l-observed.jsonl`,
`graph/edits/codex-ga3-10-l.json:tests`. No pooling across interventions
for decisions. All subgroup intervals are marginal, not simultaneous.

|Intervention|n|Observed %|F0|Fp|F1|F2|F2+GA3|Fp+M|Fp vs F0|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
|All|1000|+56.60|.18555|.14911|.28401|.26273|.23563|.17039|−.03644 [−.04570,−.02673]|
|GA2 add|57|+67.36|.26268|.26268|.14388|.14319|.12590|.19271|0 [−.00699,0]|
|GA2 remove|0|–|–|–|–|–|–|–|no test|
|GA3 add|650|+69.05|.16354|.14849|.32477|.33460|.26839|.18675|−.01505 [−.02770,−.00418]|
|GA3 remove|293|+39.20|.19869|.14056|.25771|.18185|.18185|.14056|−.05813 [−.07769,−.04348]|

**Why not combine every term?** Stock and zero tie at .44855, ext .20673.
Replacing native reduction at Fp's clock (F2 minus Fp) adds **+.11362
[+.09478, +.12883]** error. M helps on this weaker bill: F2+GA3 minus
F2 **−.02709 [−.03730, −.01821]**. Fp+M minus Fp **+.02128 [+.01040,
+.02934]**: hurts the primary model. On 474 price movers alone, respective
differences **−.12096 [−.14736, −.08454]** and **+.03828 [+.02327,
+.05664]**. Among 437 GA3 movers, M improves F2 by .12961 and worsens Fp
by .05278. The direction is not universal: on 37 GA2 movers, Fp+M minus
Fp −.05326 [−.14266, −.00342]. Small secondary subset, not a policy or
a substitute primary. No M test on automatic removals.

**Transfer limits.** `tests.strata` reports all nine methods and the
primary separately by input type, input/output, layout, size and macro
class. bf16 −.05108 (410), f16 −.04448 (337); all four corresponding
input/output intervals exclude zero. f32 (253) identical by construction.
NN, TN and TT favor Fp, NT −.01757 [−.02603,+.00621] inconclusive.
Medium and large macros favor Fp; small +.00195 [−.00334,+.00383].
Only medium/longK and large/longK have strictly negative upper bounds
among size classes, no small/longK supply. This estimates the class
sample in §17, not traffic, all gfx942 entries or another architecture.

**S9.3/4.** 101 repeats, median between-run drift 1.101 pp, within-run
SD 3.194 pp, combined floor 2.173 pp. None of the 15 effects below 3%
resolved twice. Fp 950/983 signs vs always-slower 963, F0 952. Of 37
predicted Fp gains, **8** wins, 21 losses, 8 unresolved; **7/29** wins
above two floors. GA2 add, GA3 add and GA3 removal respectively: 51/57,
637/642, 262/284 signs; 0/6, 0/12, 8/19 gains. No arm in any cell meets
the gate. Retain incumbents unchanged; **no automatic enablement**.

**Replay.** `f2f2d1aa58b` pushed 18:41:35 PST, verified; `fbc9545d2b8`
receipt pushed 18:44:36 PST. Timing by eval10 only. `PYTHONPATH=tools
python3 -B -m ga3_10.score L ed5c4b14b41` verified the freezes, receipt,
commands and all 1,000+101 timed slot pairs, floor and sign decisions,
published labels, mover sets, cell and marginal intervals. No fingerprint
drift across 8,808 timed pattern checks. Same primary eight locked
MI300X, 750 W, M3000100, gfx942 304 CUs, runtime/driver 70226015. First
batch 18:45:10.900–11.108 PST; 81.794 s / 14.10% idle direct. Clocks and
metadata `ed5c4b14b41:graph/eval10/l-trace.json:start.before,end.after,ledger`.
`tools/ga3_10/released.py:transfer,observations`, `score.py:library_score`.
All E/F/G/L observations and graph results reproduced byte-for-byte on a
second CPU pass; 48 focused tests and Ruff passed.

## 19. Phase 11 hypothesis and L2 contract [S24/D14, before L2]

**Hypothesis, not a result or a new price.** Adding a split at 1→2
may impose an absolute service cost that grows with the provisioned
partial-result buffer. The same absolute charge takes a larger share
of a short base call. Check `GSU → padded workspace → partial traffic
→ reduction service → TIME` before replacing any price. Allocated
bytes are **not** transferred bytes. They also proxy output area, grid
and tile padding. Work, reuse, clock shifts and extra cohorts may all
confound the association. Phase 11 should isolate partial writes and
reads on exposed matched cases first, then price once on new bodies;
do not add a fitted µs/MB constant to the existing reduction bill.

**Exploratory motivation only**, exposed E/G/L through `9226e39de21`.
`tools/ga3_10/additions.py:variables,describe`, `python3 -B -m
ga3_10.additions` with `PYTHONPATH=tools` under S2. Medians, first passes,
1→2 only. Spearman ρ, not the linear correlation in steering S16.

|Exposed|n|S µs|T−S µs|Observed %|ρ(Δµs,Δbytes)|ρ(Δµs,S)|ρ(%,S)|
|---|---:|---:|---:|---:|---:|---:|---:|
|E|128|47.25|26.15|+42.05|.874|.506|−.656|
|G|128|303.16|28.08|+10.29|.835|.774|−.468|
|L|707|15.37|12.86|+68.77|.894|.681|−.369|
|L GA3 only|650|15.27|12.87|+69.05|.888|.673|−.374|

**Fresh L2.** Same unchanged L nine arms, no new weight. Primary Fp
minus F0 on all priced incumbents; same paired inference, marginal
groups and exact-cell gate as L, seed **10036**. Expect the same direction
for GA3, not established for GA2. Keep L2 blind until freeze publication.
Separately replicate the **descriptive** regularity, not a graph test:
all first-pass 1→2 rows in plan order including unresolved cases, both
GA modes. Δµs = T minus S `median_us` (`tools/splitx/score.py:paired`),
not percent times a duration. Δbytes = actual T minus S serialized
allocation. Re-rank ties at their midranks on each of 10,000 paired
row bootstrap draws with replacement (`default_rng(10036)`). Check
whether the 2.5th percentile of ρ(Δµs,Δbytes) exceeds .5; report
ρ(Δµs,S µs) alongside. `graph/edits/codex-ga3-10-additions.json:future_descriptive_check`,
`tools/ga3_10/additions.py:replicate`. Two focused tests and Ruff passed.
This commitment agrees with `0e8ff4c917b:notes/codex-eval10.md:E33`.

## 20. Opt-in product handoff [verified CPU equivalence after G/L]

`handoff/origami-mechanisms.md:Pressure clock with native post` records
the interface, evidence, cost and limits. Local-only branch advanced
`8ab4e9170f8` → `c4d9ecfd06f` → `826d1c26f39` → `aae621c0749` by
compare-and-swap, without touching any other checkout. Portable full
index diffs `handoff/origami-mechanisms/000[4-6]-*.patch` reproduce each
commit tree on top of 0001–3. Existing defaults and structs unchanged
relative to phase 9; one new dynamic symbol. Not a selector or GPU fix.
No M, F1/F2 service credit, learned coefficient, or GA2 extrapolation.

On a private source archive, S2 masked CPU builds with ROCm 7.2,
Release AMD clang 22, shared, NN off, OLC on, Catch2: `cmake --build
tests -j3`, `ctest --test-dir tests --output-on-failure -j2` 252/252;
`tests/tests/origami-tests '[mechanisms]'` 136 assertions / 13 cases.
`.text` +2,976 B, `.rodata` +256 B, file +3,896 B (`size -A -d`,
`stat -L`, `nm -D --defined-only`). Original and new OLC-off isolated
Python binding test cases pass. `bash tools/ga3_10/handoff.sh BUILD
aae621c0749115cd162dd157a619ea5cc441b9c3` after the isolated build:
1,512 G + 1,886 L GA3 endpoints match the frozen adapter exactly, twice.
`tools/ga3_10/handoff.py:parity` rechecks packet, input and product tree
hashes, stock cycles, F0, Fp, rates, L2 misses and native post invariants.
`graph/edits/codex-ga3-10-handoff.json:equivalence`. No L2 price or data.

## 21. L2 replication [S24/D14, registration before pricing]

**Registration.** `df5e1a39ac8:graph/eval10/l2-plan.json` (`81523268f907…`)
and its separately hash-bound `l2-kernels.json` (`1220f8c61a71…`) are a
single population. Verify before attaching the kernels; the forecast
binds **both** digests, not a reserialization of the merged object.
`tools/ga3_10/replicate.py:registration,replicas`, E34. 2,000 distinct
bodies, 24 files, 240 file × macro/size cells. 13 GA2 and 1,561 GA3
adds, 321/88/17 GA3 removals, no GA2 removals. 202 repeats by SHA-256
of `pw10-L2-replicate:` + UID (2/157/43 by GA × direction); all 1,574
adds for §19. `71679bda6fb:graph/eval10/l2-jobs.json` `2bf1165a7d14…`.

**Path.** `replicate.py:check_sources,freeze` binds `f2f2d1aa58b`'s
L wrapper unchanged, including `library.py:helper_support,coverage`.
The four statements from `forecast.priced` through `confirm.compose`
and `coverage` are byte-identical to L (`test_replicate.py`); a first
check detected a qualified import for `coverage`, now imported directly.
No estimator, coefficient or gate changed. The extra wrapper binds the
split registration, history through L, and L2 seed. `replicate.sh --check`
passed; 53 focused tests and Ruff passed. Pre-L2 `ptgate smoke` under
S2: 31 suites, 801 tests, no failures in 104 s. No L2 prices yet.

**Blind admission.** `bash tools/ga3_10/replicate.sh --admit 20c16969370`
→ `graph/ga3-10/l2-admission.json` SHA `ef61e8102aea…`. Reproduced the
exclusion digest `cd51e767ca50…` through L, including Equality aliases:
17,462 UIDs / 9,779 symbols / 8,996 bodies / 8,922 problems. Zero overlap,
all exact incumbents. The preflight and admission agree. Verified all
4,013 packets, 2,000 commands, 16,000 untimed pattern checks; zero slot
pairs. MBSK prefetch zero on all 1,987 GA3. 11 in-profile GA2 helpers
plus two out-of-range native fallbacks, no drops. `replicate.py:material,history,admit`.

**Freeze.** `8ed5a2d22f0`, `bash tools/ga3_10/replicate.sh --write` once,
19:10:08–19:11:28 PST. `orchestration/bin/ptq freeze graph/ga3-10/held-l2.json`
SHA-256 `f968832a12b828641625e00bbd7d1591240aed975756acd795e07701d0868c70`.
No L2 timing or labels. All 2,000 priced, no refusals, both native
fallbacks retained. Rechecked all 4,000 endpoints, including increments
on both bills. Fp changes 2 GA2 adds / 664 GA3 adds / 150 GA3 removals,
M changes 3 / 1,308 / 0. `graph/edits/codex-ga3-10-l2-forecast.json:coverage`
reports all 276 populated file × macro/size × GA/direction strata.

**Receipt and replay path.** Forecast `8d626dcf891` on origin at
19:11:59 PST; `d2cd32de53a:graph/eval10/l2-release.json:peer` verifies it
at 19:13:38 before the timing release. `tools/ga3_10/released.py:transfer,ordered,evidence_for`
checks both registration objects, inherited prices, publication sequence
and the timing window. `score.py:library_score,regularity` reuses L's
estimand and keeps §19 separate. All 4,000 per-arm workspace sizes
match the serialized main packets (`test_replicate.py:test_l2_all_charges_and_refusals_bound_to_the_registered_packets`).
No small/midK or small/longK supply and only one small/shortK example
in `df5e1a39ac8:graph/eval10/l2-plan.json:rows`. No extrapolation from
the singleton. 55 focused tests, Ruff and seven freeze checks passed;
E/F/G/L, raw clock and G/L handoff replays match the published records.

## 22. L2 held-out result [S24/D14; replication, not enablement]

**Primary passed.** On all 2,000 priced incumbents, Fp minus F0
**−.022524 [−.027265, −.016489]**. Individual absolute log errors fell
on 639, tied on 1,184 and rose on 177. Includes both GA2 native-post
fallbacks. No refusal, dropped case or change to L's prices or method.
`graph/edits/codex-ga3-10-l2.json:tests.overall,tests.cells`,
`graph/ga3-10/l2-observed.jsonl`. Observed % = median 100 × (T/S − 1),
positive slower. Errors are median absolute errors in ln(T/S). Final
column: difference of medians, paired percentile 95% intervals, 10,000
body resamples of first passes in plan order, seed 10036 per population.

|Intervention|n|Observed %|F0|Fp|F1|F2|F2+GA3|Fp+M|Fp vs F0|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
|All|2000|+56.91|.23463|.21210|.26874|.27054|.23846|.22939|−.02252 [−.02726,−.01649]|
|GA2 add|13|+95.75|.44186|.44186|.26040|.26040|.23615|.42307|0 [0,0]; two prices changed|
|GA2 remove|0|–|–|–|–|–|–|–|no test|
|GA3 add|1561|+71.19|.25466|.22278|.28910|.30803|.24150|.24835|−.03189 [−.04482,−.02458]|
|GA3 remove|426|+44.44|.20735|.20053|.24830|.23109|.23109|.20053|−.00682 [−.01173,−.00261]|

**Mechanism limits.** Stock and zero tie at .45048, ext .26709. Replacing
native service at Fp's clock costs **+.05844 [+.04625,+.06941]** (F2
minus Fp). M again helps F2 **−.03208 [−.03932,−.02607]** but hurts Fp
**+.01729 [+.01227,+.02275]**. On the 1,311 predeclared movers alone,
**−.08209 [−.09301,−.06775]** and **+.02811 [+.02161,+.03770]**,
respectively. Only three GA2 movers. M cannot explain any automatic
removal here: no extra cohort. `tests.overall.paired,tests.restricted`.

**Transfer by stratum**, `tests.strata` (marginal, not simultaneous).
bf16 (746) and f16 (562) favor Fp, including all four input/output
subgroups; all 692 f32 prices tie. NN, TN and TT favor Fp; NT +.00129
[−.00224,+.00457] is inconclusive. Medium and large macros favor Fp;
small +.00257 [−.00276,+.00889] is inconclusive. All three large size
classes and medium/midK and medium/longK favor Fp. Medium/shortK ties
at the median. See §21 for the lack of small shapes. This is a class
sample, not a traffic-weighted effect, general GA2 result or RDNA test.

**S9.3/4.** 202 repeats, median drift .820 pp, within-run SD 3.113 pp,
combined floor 1.932 pp. None of the 12 effects below 3% resolved twice.
Fp 1,953/1,986 signs vs F0 1,955 and always slower 1,969. Fp predicted
28 gains: **5 wins, 21 losses, 2 unresolved**; 5/24 above twice the
between-run floor. GA2 adds, GA3 adds and GA3 removals: 13/13, 1,539/1,556,
401/417 signs and 0/0, 1/18, 4/10 gains. No method qualifies in any
cell. Leave all incumbents unchanged. `noise,qualified,tests.cells`.

**Separate descriptive replication**, `tests.descriptive`. The §19
rank criterion held on 1,574 first-pass additions: ρ(Δµs,Δworkspace)
**.901886 [.891266,.911225]**, ρ(Δµs,S µs) **.600357 [.567943,.632542]**.
All draws defined. Medians S 32.04 µs, T−S 27.61 µs, observed +71.57%;
exploratory ρ(%,S µs) −.526. The association replicated, **not** the
proposed physical explanation. Provisioned space does not measure actual
partial traffic. No fitted bytes-to-time rate or additional graph weight.

**Audit.** `PYTHONPATH=tools python3 -B -m ga3_10.score L2 e34b4db03e0`
under S2 reproduced both files byte-for-byte. `tools/ga3_10/released.py:observations`
verified 2,000+202 public ST pairs, all 17,616 same-arm gate checks,
fingerprints, labels and repeat floors. `score.py:library_score,regularity`
matched the evaluator's contrasts, signs, gains, gate decisions and
rank test. Evaluator-only timing: `d2cd32de53a` receipt pushed 19:14:34
PST, first batch 19:16:32.293–.498, end 19:19:31.387–.592. Eight locked
MI300X gfx942, M3000100, 304 CUs, 750 W, runtime/driver 70226015.
129 batches, 179.198 s, 13.29% direct idle (ptq 181.22 s / 6.36%).
Clocks and metadata `e34b4db03e0:graph/eval10/l2-trace.json:start.before,end.after,ledger,windows`.
After the scorer changes: Ruff, 55 focused tests and S2 `ptgate smoke`
(31 suites, 806 tests, 121 s) passed.

## 23. Phase 10 graph decision

Keep the structural closure and the incumbent fixed. For **offline
magnitude estimates** of the protected static MI300X GA3 edit, use
pressure-dependent compute clocks with native reduction (Fp) in the
tested regime, not the synthetic election charge or an extra refill on
that bill. E and F failed their registered primaries. Fp was exploratory
on E, then confirmed on G's E-like cases and independently on L and L2.
The direct clock check supports the level on longer calls, **not** the
predicted change (§16). Do not enable a split or remove one from this
evidence. No S9.4 cell passed. Product API remains opt-in (§20).

`graph/ga3-10/{e,f,g,l,l2}-observed.jsonl:body,uid,repeat_pct` contains
4,394 distinct bodies and UIDs plus 447 repeats. This is an audit count,
not a pooled test. See `graph/edits/codex-ga3-10-{e,f,g,l,l2}.json:predicted_delta,measured_delta,verdict,qualified`
for each freeze, paired result and decision. Keep §19's partial-traffic
hypothesis for controlled work on exposed bodies before any new forecast.
