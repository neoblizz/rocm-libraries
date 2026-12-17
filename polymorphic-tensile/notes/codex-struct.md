# Structural magnitude repair: what can the graph actually predict?

Paths are relative to `polymorphic-tensile/`, `T/` is
`projects/hipblaslt/tensilelite/`. **F** = code or metadata, **M** =
measurement, **D** = derived, **H** = hypothesis, **P** = prospective
rule. Positive percentages mean **more latency**. Every contrast is
between two states of one pinned incumbent, not a choice among kernels.

## 1. Panel and endpoints [P, December 16, before device use]

**F.** The benchmark here is a graph projection, not the performance
of automatic solution selection. Three independent effects need at least
three contrasts to identify them. None of the old 893 eligible rows
survives the union of prior MAG exposures and E (review branch
`8765b591bfb:notes/codex-review-4.md:R50`). Old cap and K-order examples
are already known from the assignment. They are **design witnesses**,
never fit or test observations. No new Stream-K intervention is needed:
the four faults are local or a graph consistency defect.

**F.** `tools/codex_struct/panel.py:CASES,release_pins,exclusion` →
`graph/codex-struct/panel.json:pins,cases,exclusion`. Run
`python3 tools/codex_struct/panel.py --release` to repeat the CPU check
against the original objects. **R54**: bare `panel.py` only checks
table consistency, **not** the identities it reads from the table;
never use that alone for admission. `tools/codex_struct/topology.py:binding`
requires byte equality of the panel **and** its reader to `29b3a5e09e4`
on every forecast and trial path. This rejects an empty or changed UID
even when a damaged table is internally consistent. Keep the original
registration unchanged. Run `python3 tools/codex_struct/topology.py`
for the git-only identity and control check.
Hashes: `tools/codex_mech_local.py:OBJECTS`; reverse UID resolution:
`tools/codex_review_r2pins.py:metadata`. The index, decimal UID (stored
as text), symbol digest and (MT0, MT1, DU) are each unique among the 15
f16 TN bindings. All are single, dense, batch 1 with WGM8, SU32, direct
static grid at g1, capable of FP32 MultipleBuffer. Not a selection claim.

* ID only: IC on 10580, IF and IU on 10450. Reservation `056a9856db3`.
* Test only: 22 distinct problems on the 11 other reserved indices.
  Six C (cap, two pins), ten underfilled split (three short/long K
  pairs at eight groups, four distinct 40-group checks), six full split
  (three g2, three g8). One intervention per problem, **not** a sweep
  of g, cap or any other knob. No replacement based on observed results.
* MAG coordination snapshot `34a55cd11db:graph/eval/graph-mag2-sets.json`
  and `graph/eval/graph-mag2-split.csv` (peer branch). All attempts,
  not just retained or validated cells: local 108 + 7 prior, 22 M1,
  11 M2 plus five probe-only, three M4, 253 E rows. Check pin **or**
  f16 macro key, published UID where available and locally resolved
  UID for numeric pins. No hit. Not proof against hidden aliases:
  e.g. 87 local E rows lack a numeric pin; an index isn't portable.
  gfx942 is a different architecture. No use of skipped validation
  as data (R51). Old MECH ID 10424 (96×128×64) is in prior exposure.
* An initial uncommitted U1 at K16384 matched one M2 probe-only
  **shape** on another pin. Changed to K18432 before registration.
  No problem hits now, even including `cbc30b578f0:graph/measurements.csv`
  (all 863 local rows, not just E). D1–3 on 10555 and D4–5 on 10591
  are excluded from both sets. The reservation is not a price freeze.

### Endpoints and admission [P]

* Cap = `add_node(USO,mode=2)` then `set(StaggerU=2)`, **F/C**,
  not F/shipped. Both use the M driver. Two N tiles, so this is also
  the structural E1 size (`tools/graph_core.py:e1_start_count`). The
  host handoff guard is **not** broadened. Split = `add_node(USO,mode=1)`
  then `add_node(SummationSplit,g=…,GSUC=0,GA=2)`, **split/clamp**.
  Neither leg compares with shipped. Every reference gets its own
  graph closure, positive service and measured time. No anchor fit.
* Commit hypotheses, priors, every per-problem prediction and the ID
  estimators **before** new device work. Update only the three declared
  services from ID. Freeze those predictions before test launches.
  No retrospective validation on E. Only the minimum paired checks of
  the new predictions: alternate ABBA/BAAB for seven blocks, each slot
  four warm and 48 hot calls on the same buffers, HIP event mean. Require
  both arms gated before timing, exact launches, UID, index, packet,
  post path and all slots. No reruns to improve noise. Use median of
  block ratios of arithmetic arm means. Report sample SD in pp and
  both nulls (median absolute difference between the arm's two slots
  divided by their mean). ID and primary test require each null ≤5%;
  also show all valid complete tests. Invalid evidence is never scored.
* Unit = `(arch,M,N,K,batch)`. Loss `|ln(predicted ratio/observed ratio)|`;
  report median, Spearman (midranks on signed deltas, undefined for
  constant predictions), and paired 95% percentile intervals on the
  difference of medians vs zero change, not the median difference.
  NumPy `default_rng(20261216)`, 10,000 problem resamples in case order
  with replacement per panel, linear quantiles. Report cap, split,
  under, full, grid 8, grid 40 and pooled. Also report the three
  within-pin K-order differences (short minus long, pp), and repeat
  the errors giving every test kernel one vote (median within pin).
* Decision before seeing results: the combined replacement needs an
  upper gap endpoint below zero pooled and **no** worse point in cap,
  under or full. Also judge each scoped replacement on its own family:
  upper endpoint below zero, ≥2 distinct pins, strict point gain on
  **both** grid 8 and grid 40 for an underfill claim. A scoped edit
  must be inert off its guard (zero change to every other family),
  improve pooled error at the point or tie if its affected rows do
  not straddle the pooled median, and retain the gain on its family
  with equal kernel weighting. K-dependent service additionally needs
  lower median error than its no-tier cut on the pairs and the correct
  ordering on a majority of complete pairs (at least two pairs). No
  acceptance from a selected control, contaminated examples, a pooled
  rank, or consistency of a graph rebuild. Report unresolved negatives.

## 2. D0: a missing edge is an intervention, not a constant [F, D]

The old `3bf087d08f2:graph/graph-v2.json` lacks `GRID_FILL`,
`archCaps.FillSlots` and six edges; the generator already knew them.
`34a55cd11db:tools/graph_core.py:time_terms,predict` treats absent
terminal performance edges as **cuts**. Thus a stale graph can yield a
finite, plausible price with the wrong sign. No hardware parameter can
repair a silently excised term. MAG fixed the artifact in `5318d6bf017`
(reviewer R52); no second competing edit to the shared graph here.

Reproduce `python3 tools/codex_struct/topology.py`. At fixed p3
coefficients apply the **same** generator to the old overlay (negative
control), restored graph, independent rebuild and compiled default.
Require byte-identical regenerated overlay **before** accepting a live
forecast, including formulas and architecture constants, and no cuts.
Use schema **2** for the parameter graph (4,023 unique edge IDs),
`polymorphic-tensile/graph-v2/3` for its overlay as the viewer requires
(`34a55cd11db:tools/graph_viz/generate.py:V2,read_base`; R48).

`graph/edits/codex-struct-topology.json:added_edges,predictions`:
restore the four derivations and `SummationSplit → GRID_FILL → TIME`.
All 30 new and diagnostic predictions agree between the last three
routes. Only the 13 underfilled edits change relative to stale. On D4,
g2 K11008, +4.421074% becomes −47.789463% **vs shipped**, a change
of −52.210537 pp in the **prediction**, not an observed speedup.
Relative to clamp (+0.014697% vs shipped) that is −47.797135%.
The two ratios matter for comparing models. This consistency repair
does not establish that p3's magnitude is right. Use its corrected,
unanchored, ungated recovery prices only as a frozen external control.

## 3. Freeze: one change in physics per fault [H, P]

Run `python3 tools/codex_struct/model.py` to check
`graph/edits/codex-struct-priors.json`. Its `overlay` adds six nodes
and the signed edges; `predictions` is the commitment on **every**
problem, including prior, individual cuts, occupancy controls and p3.
`tools/codex_struct/model.py:additions,extend,closure,components,contrast`
are the executable definitions. Each term is an absolute service;
each price is `100 × (sum(edit)/sum(reference) − 1)` in percent.
Contributions are in percentage points at that common denominator,
not independent price effects. Recompute **both** arms for each cut.
This replaces the in-scope time terms, it does not add a second charge
to `graph_core.predict`. New edges are hypotheses, not new defaults.

**F.** Hardware inputs from `34a55cd11db:graph/graph-v2.json:arch.gfx1201`:
BW = 640,000 B/µs, peak f16 = 194.7 million FLOP/µs, 64 CUs, 32
WGP slots, cache capacities 8 and 64 MiB. **H.** Fabric scenario
`R = 64 B/clk × 64 CUs × 2970 clk/µs` (the `cu_fill_bytes_per_clk`
proxy). These are rates for a structural ratio, **not** clocks or
bandwidth observed in a run. No feed from Origami or fitted p3 prices.

### 3.1 M4: count coincident B demand, not just channel diversity

**M, F.** On 10555 the historical F/C was −8.68 and −11.31% on
the two resolved K8192 problems (peer `34a55cd11db:notes/graph-mag-2.md`
§6.2). The p3 `CHANNEL_CAMPING` gain from spreading phases is **lost**
by the cap; `SHARED_OPERAND_REUSE` exists but its coefficient is zero
(`tools/graph_core.py:log_cost,PRIOR_CONSTANTS` at that pin). The
resulting +.188 and +.161% go the wrong way. `clamp:USO2->StaggerUMapping`
fires to make **both** arms M-driven: no incremental mapping charge.

**H.** Replace the in-scope camping/reuse bill by a co-issue floor and
`SU_eff → B_PHASE_LOSS → TIME`. The positively signed input is effective
extent, not requested SU. For the first `min(tiles,32×occupancy)`
groups in WGM order, label each B fetch with its N tile and effective
starting offset, group by N tile, subtract one ideal stream each.
`tools/graph_core.py:effective_su,resident_tiles,stagger_j` gives the
clamp and order (see also `T/tensilelite/KernelWriterAssembly.py:8499-8561`).
In this mode a given A tile always has one phase. Assume synchronous
issue; consecutive cohorts see the same phase counts on complete
aligned tiles. One representative cohort step suffices, not a cache
simulation. Put h,w = tile sizes, d = DU, J = groups in the cohort,
X,Y = distinct M,N tiles, Z = distinct B (tile, offset) pairs.

    C = max(2d(hX+wY)/BW, 2dhwJ/peak)
    D = 2dw(Z−Y) min(1,2NK/L2)/BW
    t = C + λ D

Pressure is the B sweep size relative to L2, not the entire GEMM.
`λ` prices the fraction of excess demand exposed at full DRAM byte
price. Prior BW/R (one on-chip service per excess byte). This term
vanishes when all users agree; it cannot predict a harmful cap,
independent address dephasing, or a channel benefit from a wider band.
It assumes K-synchronous users and ignores execution skew. **D.**
Prior D1–D3 −5.53/−10.46/−10.46%; matching the sign on the latter two
is design plausibility only. C1–C6 and IC are different pins.

### 3.2 M2: separate the empty slots from the full-grid cost

**M, F.** M2 C3 lost on the single 40-group retained separator
(`34a55cd11db:notes/graph-mag-2.md` §4), not a general proof of a
hardware threshold. `log_cost` there saturates compute on one four-wave
group per WGP; its memory fill is a separate factor. On full grids
neither can repair the background. The incumbent p3 constants make
`REDUCTION_TRAFFIC` and `EXTRA_LAUNCH` nearly free and price the split
itself as `ln(1+.04403(g−1))` independent of output volume or K
(`graph/graph-mag2-p3-constants.json:p3_constants`). MECH also misses
on full grids even with its idle term cut (`notes/codex-mech.md`,
“What breaks”). Neither licences using CU count as measured occupancy.

**H.** Remove the unconditional WGP saturation and per-g bill from
this projection. Add `occupancy, SummationSplit → PRIVATE_SLOT_DEFICIT`
and `SummationSplit → PARTIAL_PASS`. With T output tiles, issue even
edge tiles at full compute cost. Each matrix panel is read once per
tile for the fabric floor, not once per GEMM. Assume one useful group
per CU, capped by metadata residency. Forms (µs):

    H = max(2ThwK/peak, 2T(h+w)K/R)
    S = min(64, 32×CUOccupancy)
    I_g = H max(0,S/(gT)−1)
    P_g = [g>1] 8gMN/BW
    t_g = H + E + η I_g + π P_g

`η` is the exposed fraction of the missing issue slots (prior 1/2).
`π` is effective extra time per logical partial byte relative to DRAM
(prior midpoint between BW/R and one). Each split writes 4MN bytes and
the extra conversion reads them, not two extra final-output passes
(`T/src/ContractionSolution.cpp:2954-2968,4524-4598,5540-5553`).
`π` absorbs residual launch and mainloop effects on IF; it is not
identified device bandwidth. No generic K-start benefit, phase replay
surcharge or extra per-g dispatch. A full-grid win falsifies this
nonnegative pass-only price. `wgp_only` forces S=32, `cu_only` forces
64 without the metadata cap. All four U cases have room at 40 groups
under the proposed basis, none under the WGP-only control.

### 3.3 K ordering: common traffic changes the denominator

**D, M.** At g2 on 10591, MECH's old time ratio
`(1+u+post/B)/(1+3u)` has a K-independent fill fraction and a shrinking
positive post term. Its short minus long contrast has to be positive,
yet was −18.41 pp (`graph/edits/codex-mech-cross-fill.json:order_witness`).
Different p3 versions and references are separate tests; the corrected
control here is **not** assumed to have that mathematical restriction.

**H.** For fixed-buffer repeated calls, add `Ksize, mall_bytes →
COLD_STREAM_FLOOR → TIME`:

    V = 2(MK + NK + MN)
    E = [V > MALL] max(0,V/BW − H)

If one scan escapes the last level, the non-overlapped excess of the
compulsory stream over hot work is shared; splitting does not accelerate
it. This is an abrupt capacity hypothesis on **input and D only**, not
a claim of measured residency, the workspace crossing rejected in
`notes/graph-mag.md` §5, or an assumption that cache pressure causes
the witness. The shared term has zero direct signed contribution but
reduces the normalized magnitude. Each pair crosses capacity. K1–3
short minus long forecast −20.14/−10.63/−22.76 pp; D4−D5 −2.50 pp,
right sign but much too small on this exposed example. Removing E
forces positive differences on all four (`tools/codex_struct/test_struct.py:
Projection.test_cold_order`). A constant scaling of all time terms
could not change the ordering.

### 3.4 ID and stopping rules [P]

`tools/codex_struct/identify.py:reduce_blocks,solve,estimate`. At median
block ratio y, subscript 0 reference, 1 edit:

| case | prior Δ % | single unknown | solve |
|---|---:|---|---|
| IC | −10.7873 | λ | C(1−y)/(yD₀−D₁) |
| IF | +20.8479 | π | (H+E)(y−1)/P₁; both I=0 |
| IU | −37.4983 | η | ((H+E)(1−y)+πP₁)/(yI₀−I₁) |

Require admission §1, sign as predicted and effect larger than both
median nulls on the **full seven blocks**. Require a strictly positive
denominator and physical, finite estimate (0<λ,η<1; π>0) on all seven
and after dropping each one block. R55 clarification before device use:
the deletion gate tests physicality, **not** direction or nulls. Report
those deletion sensitivities separately without changing the rule. IU
also checks each identified IF leave-one-out price at its own median.
Otherwise **keep the named prior**, no clipping, refitting, alternate
pin or controls promoted. A missing/invalid receipt stops analysis.
R53 additions: compare all controls and priors on the very same tests,
report equal-pin intervals and leave-a-pin-out point gaps, no refits.
One-pin-out is descriptive; thresholds remain those of §1.

## 4. Acquisition contract [F, P]

No change to kernel assembly, library, tuning logic or host code. The
CPU assembly A/B for codegen changes does not apply (`projects/hipblaslt/
harness/ab.md`); the two arms use the same main symbol and code object,
with different launch words. No harness database, pattern check skipped.
The only build is `python3 tools/codex_struct/device.py build`: specialize
`tools/codex_graph2_device/incumbent.cpp` with `tools/codex_struct/probe.patch`
and `device.py:plan`, verify the original release and linked host, and
seal the source, binary, metadata and object digests in
`graph/codex-struct/build.json`. Both arms use this one pinned build.

* Cap: verify the original 0x22200001; the launch hook copies the
  packet, replacing just the argument word with 0x02200001 (reference)
  or 0x02020001 (edit). **Forced device words, not a measurement of
  host support, host computation or the handoff guard.** Split: no
  patching, USO1 and explicit g on both, require word 1 and direct
  output vs word g, FP32 scratch and matching PostGSU g VW4. Check
  names, grid, pointers, dimensions, scalars and split on every launch,
  and **main leading strides**. The post hook does not check strides
  (R57; `tools/codex_graph2_device/incumbent.cpp:125-145`)
  (`probe.patch:hipExtModuleLaunchKernel,Arm`; packet layout
  `T/src/ContractionSolution.cpp:2150-2162,4535-4598,4961-4973`).
* `device.py gate BATCH` then `measure BATCH` for `id`, later `cap`,
  `pairs`, `under`, `full`. All go through `orchestration/gpu-lock.sh`,
  `rocm-smi --showuse`, no dxg users and the shared busy guard before
  and after. `device.py:read` enforces the schedule and the same gate
  records in the timing process. No correctness checks in the hot loop,
  but launch binding remains active in both arms. Compare within batch
  only. No repeated run to fix noisy samples.
* Both arms: full output against an exact CPU reference varying in K,
  factors 1 or 2 in periods 101 and 103 multiplying the row and column
  weights. Products scaled by 1024 and every positive partial fit in
  24 bits (`device.py:reference`, `probe.patch:Problem,Arm::gate`).
  Dense TN f16, FP32 accumulation, alpha=1 beta=0. Independently compare
  **bytes** within D on replicated columns (also rows for split) of
  pseudo-random data; require finite, nontrivial outputs, two prefills
  and stable digests. Neither timing nor a digest alone establishes
  correctness. Not equality between launch words or a universal USO claim.

**F. Pre-timing correction.** The first `gate id` at `e2da3598d5a`
stopped at the hook's packet-length check, before launching the first
GEMM. The parent's 208-byte main packet assumption is wrong on five
of 13 symbols. `python3 tools/codex_struct/abi.py` unbundles the
same release, reads each kernel's last `batchOffsetB` field and checks
the per-symbol receipt. On 10536, 10580, 10582, 10642 and 10650 the
field ends at byte 204, even though the ELF segment is 208. The other
eight end at 208 (`graph/codex-struct/abi.json:sizes`;
`T/src/ContractionSolution.cpp:1243-1258,2581-2584` and
`T/src/hip/HipSolutionAdapter.cpp:1400-1404`). Require the exact packed
length **per pin**, not an acceptance range. No prediction, pin, launch
word or timing rule changed. The acquisition host reports no amdgpu
management module; the WSL busy and exclusive-open checks still apply.

**R56 before timing.** The cap arithmetic uses `FillSlots×occupancy`,
not the default `CUCount` shortcut in its original path list. Correct
that provenance at export without modifying the frozen bytes or any
price. D1 ends with a 32-group half-cohort (32/4 phase pairs, not
64/4); its forecast is representative-first-cohort, not a full grid
average. K3 alone separates CU-only from the metadata cap among new
tests. The cold term also moves F2–4; an under-only proposal must
explicitly gate out full grids.

### 4.1 Identification [M, D, December 16, 2026, local time]

One locked `gate id` then one locked `measure id` at `0fe321ab1b3`,
18:18 PST (the receipts start 02:18 UTC December 17). Local gfx1201,
ROCm 7.2 runtime/driver 70226015, reported clock field 2,520,000 kHz,
not a measured frequency, clocks not locked. Both commands exit 0,
management driver unavailable as above, two signal-pool warnings on
cleanup (two leaked signals reported on each exit). Source:
`graph/codex-struct/raw/id-gate.txt:1-46` and `id-measure.txt:1-130`,
same directory. Packed words and per-launch checks per §4. All six
arms passed the applicable reference and byte-uniformity gates. All
84 slot calls retained. SD is over seven block ratios, not slot noise.

| contrast | reference / edit µs (medians) | observed % | SD pp | nulls % | implied service |
|---|---:|---:|---:|---:|---:|
| IC | 1348.44 / 1485.89 | +10.346 | 3.496 | .182 / .738 | λ=−.04050 |
| IF | 156.09 / 56.60 | −63.181 | 10.836 | .979 / 1.420 | π=−1.59501 |
| IU | 170.50 / 86.55 | −49.875 | 2.849 | 1.558 / 1.151 | η=1.11424 at prior π |

**No coefficient identified.** The 10580 cap **hurts**, while 10450
g2 on a nominally full grid **helps**. Neither sign is representable
by the proposed nonnegative costs. IU has the expected sign but needs
more than ideal private exposure with the retained prior pass price.
Do not call these estimates physical constants or switch to a better
control. All test prices therefore stay at the pre-ID priors. Large
IF dispersion warrants human review, not another ID run. ID results
do not count as held-out gains or failures.

### 4.2 Held-out freeze [P]

`python3 tools/codex_struct/freeze.py` verifies original inputs at
`00d4a3b0861` and ID receipts at `4973b4d0177`. See
`graph/edits/codex-struct-identification.json:decisions`: all seven
deletions per ID still pass both null thresholds, IC and IF remain
wrong-sided, IU still resolves in the expected direction. No new fit.
`graph/edits/codex-struct-frozen.json:predictions` has the 22 same
test prices byte for byte, including controls; `:overlay` replaces
only the cited CU shortcut in cap traces with FillSlots and occupancy
derivations. Both remain live inputs to the resident window. The
shared default graph and the original prior record are untouched.

For each scoped comparison vs zero in §1, use the **whole frozen
contrast** in that family, zero outside it, not an isolated contribution
or a learned gate. Also report the corresponding replacement of repaired
p3 inside the guard, leaving p3 unchanged elsewhere. No score-based
choice of subcases. The frozen split control cuts are joint-arm cuts
with the same background and constants. No claim for standalone idle or
post cost from a win by the combined contrast.

### 4.3 Prospective acquisition [M]

`219c57353ff` (18:20:08 PST) on both sides of every pair. Ran §4's
`device.py gate` then `measure` once each, in order `cap`, `pairs`,
`under`, `full`. Gate started 18:20:23; last timing command finished
18:21:37, December 16. Same local device, clock limits, build and WSL
warnings as §4.1. Eight short exclusive acquisitions; no concurrent
throughput tests or retries. Raw `graph/codex-struct/raw/` records:

| batch | cases | gate lines | measure lines | slots |
|---|---:|---:|---:|---:|
| cap | 6 | `cap-gate.txt:1-71` | `cap-measure.txt:1-239` | 168 |
| pairs | 6 | `pairs-gate.txt:1-95` | `pairs-measure.txt:1-263` | 168 |
| under | 4 | `under-gate.txt:1-65` | `under-measure.txt:1-177` | 112 |
| full | 6 | `full-gate.txt:1-95` | `full-measure.txt:1-263` | 168 |

All 44 test arms passed their exact comparison and replicated-column
byte gates. All 32 split arms also passed the replicated-row check.
All 616 slot calls and every repeated gate accepted by `device.py:read`;
zero exclusions by the two median nulls. No bitwise assertion across
arms, across shapes, or for any untested operand distribution.

## 5. Held-out verdict [M, D]: reject all proposed magnitude replacements

Run `python3 tools/codex_struct/score.py` (offline, no release binary
required). `graph/edits/codex-struct-heldout.json:edits` gives the
registered operation, path, prices, measured delta, seven ratios,
dispersion, admission and raw line range **per problem**. Join by name
to `219c57353ff:graph/edits/codex-struct-frozen.json:predictions` for
both arms. `graph/codex-struct/scores.json:primary` gives all panels,
cuts, controls and decisions. No prices changed after ID. Primary =
all-valid, not a post hoc subset.

**Evidence boundary (R58–59).** `tools/codex_struct/score.py:chronology,
verify_start,locked_forecast,held_out` checks the ancestry chain,
both Git dates bracketing the gate and timing starts, exact run tags,
and the ten raw blobs against the two result commits (`4973b4d0177`,
`cc8990e3b50`) before replaying the build, gates, ID and frozen prices.
Reject zero, all-55 and all-FF f16 buffers by hash (prefills:
`tools/codex_graph2_device/incumbent.cpp:268`). Bare `device.py:read`
does not establish publication order or authenticate an opaque digest;
even a correctly formatted replacement must fail archive equality. The
in-process byte checks in §4 matter. Timestamps are recorded starts,
not an independent attestation of device use. On IU, even η=1 gives
−48.4364% with retained π but −50% with free passes. The point −49.875%
rules out the former, **not** every cheaper pass (`model.py:contrast`,
`graph/edits/codex-struct-identification.json:edits.IU.arms`).

### 5.1 Registered comparisons

`tools/codex_struct/stats.py:score_panel,paired,rank_statistics,decide`.
Lower median absolute log error is better. Gap = structural minus zero,
paired 95% problem bootstrap per §1. ρ uses signed latency deltas;
zero's ρ is undefined. Intervals on ρ, with counts of nonconstant
resamples, are in `scores.json:primary.panels.*.problems.*.rank`.
The p3 column is **repaired, unanchored and ungated** (§2).

| panel | problems/pins | structural | zero | gap [95%] | ρ | p3 |
|---|---:|---:|---:|---:|---:|---:|
| pooled | 22/11 | .17882 | .23419 | −.05537 [−.36588,+.05498] | .78769 | .11018 |
| cap | 6/2 | .22889 | .13412 | +.09477 [+.03190,+.13816] | .54286 | .12681 |
| split | 16/9 | .14978 | .39709 | −.24731 [−.50792,−.03820] | .86176 | .10041 |
| under | 10/6 | .11436 | .57747 | −.46310 [−.55912,−.14692] | .72121 | .07062 |
| full | 6/6 | .17882 | .21229 | −.03347 [−.15334,+.14011] | .48571 | .17454 |
| grid 8 | 6/3 | .18986 | .62962 | −.43976 [−.57398,−.19327] | .08571 | .04083 |
| grid 40 | 4/4 | .08139 | .20117 | −.11979 [−.22153,+.08211] | .80000 | .12688 |

**Combined fails twice:** pooled interval includes zero and cap is
worse. The repaired p3 control itself beats zero here (−.12400
[−.45528,−.02181], ρ=.83964), not necessarily on another panel.
Structural minus p3 is +.06864 [−.02320,+.15389] pooled and +.14903
[+.04091,+.31275] on grid 8. Good rank need not mean good magnitude
or sign: all six C prices predict faster, all six measurements are
**slower** (+1.915 to +27.133% vs uncapped column mode).

**Full is unresolved.** In `...heldout.json:edits.F1–F6`, F2 g8 is
+204.78% vs +25.14% predicted; F4/F5 g2 improve −2.39/−23.59% despite
positive forecasts. F6 +3.08% has SD 5.61 pp. No per-g constant or
guard learned from these cases. No extrapolation from split overall
to full-grid pass cost.

**Under beats zero but fails both additional K requirements.**
`stats.py:ordering` → `scores.json:primary.k_order`. Short minus long,
pp, within pin; a point contrast, not a confidence interval:

| pair | observed | model | no cold | p3 |
|---|---:|---:|---:|---:|
| K1 | +5.877 | −20.141 | +.632 | −1.400 |
| K2 | +.772 | −10.627 | +.386 | −1.406 |
| K3 | −2.485 | −22.757 | +1.220 | +3.160 |

Only 1/3 directions, .18986 vs .06802 error without the cold edge
(gap +.12184 [0,+.33035]). K2s SD 13.596 pp and U3 −1.734% inside
its larger 3.541% null are cautions, not exclusions. The old 10591
reversal is **not** a portable K rule. Do not promote the no-cold cut
or a new grid-only guard on the strength of this test.

### 5.2 Dependence, scoped replacements and mechanism cuts [D]

Median error within pin, then median and paired resampling over sorted
pins. Last column instead omits each pin from the **problem** analysis,
one at a time (`scores.json:primary.panels.*.{equal_pin,gap_omitting_each_pin}`).
Only two cap pins; 10431/10495/10501 cross under and full. Intervals
are conditional on the fixed identification outcome, test frame and
measured block summaries, not device-to-device uncertainty.

| panel | equal-pin model / zero | equal-pin gap [95%] | omitted-pin gap range |
|---|---:|---:|---:|
| pooled | .18792 / .26964 | −.08172 [−.43187,+.03190] | −.09869 to −.02236 |
| cap | .22889 / .14386 | +.08503 [+.03190,+.13816] | +.03190 to +.13816 |
| split | .18721 / .27742 | −.09021 [−.50792,−.04039] | −.39540 to −.09922 |
| under | .18096 / .55100 | −.37004 [−.53745,−.15902] | −.50000 to −.42557 |
| full | .17882 / .21229 | −.03347 [−.15334,+.14011] | −.08191 to +.01496 |
| grid 8 | .26231 / .64440 | −.38209 [−.48757,−.31515] | −.48757 to −.34858 |
| grid 40 | .08139 / .20117 | −.11979 [−.22153,+.08211] | −.16514 to −.07444 |

Whole-contrast replacements per §4.2, leaving all other problems at
the stated comparator. Pooled gaps vs that comparator, not differences
between individual mechanism contributions (`...panels.pooled.problems`):

| scope | on zero [95%] | on p3 [95%] |
|---|---:|---:|
| cap | +.02845 [0,+.09975] | +.01919 [0,+.08529] |
| under | −.09272 [−.39852,−.00891] | +.01054 [−.04175,+.11040] |
| full | −.02643 [−.06738,+.08558] | +.00541 [−.02979,+.05973] |

`...panels.under.problems.*.model_minus_control` shows structure worth
investigating even though the whole proposal fails: −.49766
[−.60230,−.21653] vs no idle, −.16902 [−.26236,−.03364] vs WGP-only,
but +.03298 [0,+.06915] vs CU-only. At 40 groups WGP-only equals no
idle and the gap is −.20199 [−.26236,−.06316]; at eight groups the K3
pin alone separates CU-only from the occupancy cap. This challenges
hard saturation at 32 in **this model**; it does not identify a device
limit. No ablation, combined split score or after-the-fact subset is an
accepted edit. Independent replay `7e2087b2d10:notes/codex-review-4.md:R60`
agrees on the primary table and decision.

## 6. Which failures are structural? [D, post hoc, not new tests]

`python3 tools/codex_struct/diagnostics.py` verifies the score at
`e0cc1a380f9` and reproduces `graph/edits/codex-struct-limits.json`.
No change to §1 decisions, coefficients, supports or forecasts. Compare
each median with the **best possible boundary**, not a fitted price.
For a descriptive sensitivity only, move the observation toward that
boundary by the larger median arm null, in pp. This is **not** a
confidence interval or a way to exclude a case.

* Cap: in `diagnostics.py:envelope`, C is common and D₁≤D₀. For every
  nonnegative λ, `(C+λD₁)/(C+λD₀) ≤ 1`. Even the most favorable
  boundary for a slowdown (λ=0) misses all six observations after the
  allowance. Reuse **alone** has the wrong monotonicity on these pins.
* Split: write A=H+E, common to the two arms. `P₀=0`, `P₁≥0`,
  `I₀≥I₁≥0`. For any π≥0, first drop πP₁; the ratio then decreases
  as η rises from 0 to 1. Hence the lower bound
  `(A+I₁)/(A+I₀)`. It is 1 on full grids: no choice of the split
  constants can explain F4 and F5. Underfill can help, but even with
  free passes and ideal exposure the gain is bounded. For adjusted
  observed ratio y<1, the largest compatible common excess E/H is
  `[y(H+I₀)−(H+I₁)]/[H(1−y)]`. A negative bound excludes *any*
  nonnegative common excess at the assumed slot counts.

| case | lower bound % | measured % | null pp | proposed E/H | maximum E/H with allowance |
|---|---:|---:|---:|---:|---:|
| K1l | −33.175 | −52.200 | 3.576 | 4.057 | .226 |
| K2l | −42.107 | −47.887 | .250 | 1.500 | .397 |
| K3l | −24.820 | −42.612 | 1.639 | 4.058 | .881 |
| U2 | −37.500 | −40.817 | 1.057 | 0 | −.091 |

Thus **12/22** cases miss even with that allowance (six C, F4/F5 and
these four). K1l's point even exceeds a 50% gain, but not by more
than its larger null. The three long K cases contradict the amount of
**common** cold service in §3.3 conditional on the other equations;
they do not prove residency or that memory traffic is free. U2 has no
cold charge to remove. **H:** distinguish split-sensitive service or
overlap from compulsory traffic, and competing phase-spread benefit
from co-issue reuse, before trying another constant. These data do not
identify those effects.

**R67 sensitivity.** Independent replay `64215bd84f2:notes/codex-review-4.md:R67`
also moves *both* arms favorably: for observed ratio r and median
mirror discrepancies n₀,n₁ as fractions, try the endpoints
`r(1−n₁)/(1+n₀)` and `r(1+n₁)/(1−n₀)`. The same twelve observations
remain outside the model; C1 by only .496 pp. Neither perturbation
estimates a confidence level. This is a limitation of the equations,
not a violation of a physical law by the device.

**Robustness, not selection.** For forecast and observed ratios p,y,
`(ln p)(2 ln y − ln p)>0` iff the case beats zero in absolute log
error. `diagnostics.py:diagnose` → `...limits.json:panels,edits`:
0/6 cap, 9/10 under, 3/6 full beat zero; correct signs 0/6, 10/10,
4/6 respectively. No ABBA vs BAAB median sign flips; first vs last
three do flip on F6 (−2.10/+3.42%). K2s changes −65.39 to −47.03%.
Only U3 lies inside its larger null. **Not** a general negative for
graphs: repaired p3 (R64, `a5ba12bd797:notes/codex-review-4.md:R64`)
wins 19/22 and gets 21 signs, but ranks the six grid-8 cases at
−.943 and gets 0/3 K directions. See §5.1 for its actual scope.

## 7. Recovery patterns and product handoffs [F, M, D]

`python3 tools/codex_struct/recovery.py` →
`graph/edits/codex-struct-recovery.json:pattern_updates,edits`.
Evidence amendments keyed by native pattern ID, with `source_commit`,
source SHA, JSON patch of the sign/limits and keys into measured
recoveries. Graph-core can apply these qualifications to the three
source patterns when regenerating its catalogue. Apply only `patch`;
the sibling `measured_recovery` strings index this record's `edits`,
**not** replacements for the native measurement pairs (R67). They do **not**
change its guards, menus, evidence pins or default prices. No accepted
product fix, new patch series, handoff branch edit or dispatch change.

**Export convention (R63).** `...heldout.json:edits.*.groups` is the
first resident **cohort** for cap (C1/3/5: 64 of 128 launched groups;
C2/4/6: 32 of 64), but the reference **grid** for split. `stats.py:
in_panel` uses it for grid strata only in underfilled split. In the
new record `recovery.py:counts` checks both `launch_groups` against
the raw BIND rows, with separate `cohort_groups` (null for split).
No change to any price, arm or panel.

* **Remove the N-tile driver ⇒ cap StaggerU at two**
  (`graph/patterns/graph-core-col-band-cap.json:handoff_guard,limits`).
  Keep the exact 10555 UID, three (M,K) pins at N512 and all other
  conditions. **Update** `6a55be3ebd7:handoff/col-band-cap.md:Evidence`
  by appending paired MAG host F/C +1.97% (unresolved), −8.68%,
  −11.31% in that note's order, separate from its forced F/A panel.
  The original no-pair warning also in `graph/patterns/col-band-cap.json:status`
  applies to the original panels only. Source:
  `34a55cd11db:graph/edits/graph-mag2-m4-cap.json:edits.F/C`,
  `notes/graph-mag-2.md` §6.2. One-sided F/A floor, **not** equivalence.
  The new six forced F/C harms are outside the guard. No extension to
  “two N tiles”. No packing, workspace, extra device instructions or
  helper; host +672 B `.text` for that patch, API cost unmeasured
  (`handoff/col-band-cap.md:Costs and tests`).
* **Remove excess column-mode starts ⇒ keep shipped count**
  (`graph/patterns/graph-core-uso2-keep-start-count.json:expected_recovery`).
  `34a55cd11db:tools/graph_core.py:e1_start_count` returns 2 on C1–6.
  This is **one** forced word change, not independent recoveries to
  stack. **Add a limitation** to `423a131c1c6:handoff/uso2-start-count.md`:
  matching the count can lose +1.915 to +27.133% vs COL on these two
  other f16 pins. No test of E1/OFF, the patched host, grouped launches
  or automatic selection; do not rewrite its measured E1/OFF table.
  No packing, new device code, scratch or launches; its own host grid
  calculation, clamp loop and ABI caveat remain (`:Costs`).
* **Remove StaggerU under USO1 ⇒ add deterministic split**
  (`graph/patterns/graph-core-uso1-split.json:compensation,costs,handoff`).
  The ten underfilled g2 gains vs clamp justify *checks*, not parity
  vs shipped, a hard occupancy threshold or full-grid enablement. No
  packing; each g2/g8 edit requires 4gMN bytes of FP32 scratch, one
  existing conversion helper and 8gMN logical partial bytes, not a
  DRAM measurement. No separate split handoff note to correct.

Bitwise scope in §4 applies to **each** new measurement; never infer
cross-arm equality or another mode from a recovery percentage.

## 8. Graph replay and integration [F, D]

**Keep D0 consistency, not a new magnitude rule.** In the reconstructed
MAG graph, remove exactly `perf:GRID_FILL->TIME` at fixed p3 constants,
then restore it. `tools/codex_struct/integration.py:cut,fill_cut` runs
the Python edit algebra for both arms. The cut exactly reproduces all
22 stale controls registered at `0cb92e8c984`; only the ten underfilled
tests change. The cut label in a prediction is local to the affected
terms, not a global list of graph differences. This is retrospective
attribution (R65, `f1357dbe150:notes/codex-review-4.md:R65`), not a new
acceptance endpoint. `graph/edits/codex-struct-replay.json:panels`:

* Cut vs zero, pooled −.00404 [−.07205,+.06310]. Restored vs cut,
  pooled −.11997 [−.48412,−.02252]; equal pins −.15911 [−.60972,0].
  Equal pins underfilled −.48412 [−.64190,−.04494]. This supports
  retaining the **term** on this panel, not the WGP basis or a claim
  that restoring a serialized edge made a kernel faster.
* Under a separate, sealed projection only, `integration.py:proposal_cuts`
  first checks the regenerated overlay against the **pre-test** hash.
  `graph_core.py:time_terms` then reads four deliberate single-edge
  cuts. Repricing both arms recovers all 88 corresponding frozen control
  values exactly. `...replay.json:preview.terminal_cuts` lists the rows
  that move: B-phase loss 6, cold excess 6, private deficit 10, pass 16.
  This is not an interpreter for arbitrary formulas or upstream cuts.

**Reproduce offline** from the project folder after fetching the
session and `pt/graph-mag-2` histories. The controlled comparison uses
the same MAG snapshot `34a55cd11db` throughout, **not** whatever
graph happens to be in the checkout. Full CPU release and UID checks
additionally need the original objects (`panel.py --release`, `abi.py`).

```sh
python3 tools/codex_struct/test_struct.py
python3 tools/codex_struct/score.py
python3 tools/codex_struct/integration.py
python3 tools/codex_struct/viewer.py --browser --keep
```

29 CPU tests pass, including altered edge, sign, formula, constant,
UID, packet and evidence refusals. `tools/codex_struct/viewer.py:stage,
render,preview` uses the pinned `tools/graph_viz/generate.py:build_payload`
on the pristine snapshot first, with its evidence manifest and additions
ledger intact. The native schema-2 base plus graph-v2/3 overlay renders
533 nodes / 4,239 edges, 15 patterns and 1,027 cases including the
unmeasured example (`tools/graph_viz/replay.py:export_cases`).

For inspection only, the script uses `generate.py:check_graph,check_links,
render` on the sealed extended map (89 overlay nodes / 266 edges;
539 nodes / 4,289 edges including base). The separate **Rejected
hypotheses** page shows the 22 comparisons in the help dialog; all
historical prices and menus remain the originals. It is **not** a
new graph-core evidence ledger or a proposed default. Both pages passed
the pinned `tools/graph_viz/check_browser.py` offline Chromium checks
with GPU disabled: exact SVG IDs, pattern links and controls, no browser
errors or external requests. Omit `--browser` to render without
Playwright. `--keep` saves only the marked preview under session scratch
as `structural-preview.html`. No generated HTML in git.
