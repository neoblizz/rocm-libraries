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
against the original objects; omit `--release` for the git-only tables.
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
