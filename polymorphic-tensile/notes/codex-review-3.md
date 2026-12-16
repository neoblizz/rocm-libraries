# Magnitude review: can a held-out price support a decision?

Paths below are relative to `polymorphic-tensile/`. [V] denotes a source or
history check, [R] an independent CPU reduction, [D] an inference and [H]
a hypothesis. No new measurements. Deltas are latency relative to the named
control, positive = slower. The protocol and the admission edge were committed
in `2fa7a4c713e`; this is not a new product or dispatch change.

## Verdict and replay guide

[D] **Use the graph for prioritizing same-incumbent checks, not for
automatic enablement.** The ID problems are distinct, the recorded
price freezes precede their published results, and the arithmetic of
both historical scoreboards holds. That does not make old labels new
measurements. Graph-mag misses the rank criterion and narrowly loses to
zero by problem. The service model's split-cost win reverses against the
actual clamp. The additional split model also loses on recovery; even
deleting its three penalties cannot express the six g4 gains. The
re-anchored stream model wins by row on the mixed gfx942 panel but loses
by problem and on pure Stream-K. Neither model establishes parity or
general bitwise USO.

| Question | Primary evidence in this review |
|---|---|
| Which observations were independent? | R2, R5, R8, R12, R16, R24, R31 |
| Were the actual launches, units and controls checked? | R6–9, R12, R28; bitwise scope in R7 |
| Do the frozen magnitudes and scores reproduce? | R9–16, R19, R23, R30–31 |
| Can the graph justify a compensating action? | R10, R17–18, R21–22, R27, R57 |
| Does the new split rule generalize or recover the clamp? | R33–42, R46–48, R52, R58, R60, R66 |
| Are the Stream-K anchors, signs and magnitudes supported? | R43–45, R49–54 |
| Which milestones are immutable? | R32, R47, R52, R56, R71–72 |
| Does the viewer preserve Python prices and work offline? | R50, R55, R59, R61–68, R70 |
| What was corrected? | `sessions/codex-review-3/STATUS.md:Done`; original counterexamples kept below, portability note R71 |

[V] All commands run from `polymorphic-tensile/` using Python 3.12,
NumPy and SciPy. Review trusted Git snapshots only; some scripts load
historical graph code or parsers. `--compare --regenerate` additionally
requires the local release and v2 timing archive described in R8/R12.
The historical commands below start with the R32 positive suite. Use
the merged service revision `5343069f177` in place of `6891f2fc2c8`.
After coordinated history cleanup, first run
`tools/codex_review_pub3.py origin/pt/graph-mag 5343069f177 --extended --guide`.
Substitute the six `guide OLD -> NEW` revisions in these commands (R72).
If the branch was removed, use its final commit **before** the merge,
not the merge commit. Discovery maps individual evidence markers; it
does not confer trust on arbitrary code at a new revision.

```sh
export OPENBLAS_NUM_THREADS=1
mag=46a7d98a2c9
service=5343069f177
tools/codex_review_pub3.py "$mag" "$service"
tools/codex_review_disjoint.py gfx1201:4352:128:16384:1:10613 gfx1201:3968:128:15872:1:10613
tools/codex_review_mag.py d2d1e99a1d7
tools/codex_review_mag_info.py "$mag"
tools/codex_review_mag_raw.py "$mag" --compare --regenerate
tools/codex_review_mag_id.py "$mag" --supplement
tools/codex_review_mag_score.py "$mag" --routing
tools/codex_review_mag_score.py "$mag" --uncertainty
tools/codex_review_cap2.py "$mag"
tools/codex_review_mag_catalog.py 4c85216db80
tools/codex_review_support.py "$mag"
tools/codex_review_serial.py "$mag"
tools/codex_review_service.py "$service" --strict --peer "$mag"
tools/codex_review_graphp3.py d41ad64c59a --production d41ad64c59a
tools/codex_review_archive2.py "$service"
tools/codex_review_dispatch2.py "$service"
tools/codex_review_address2.py "$service"
tools/codex_review_common2.py "$mag" "$service" --recovery --support
```

[V] Extension suite (R33–56). The four raw reductions and fault
injections use the local evidence directories described in R8, R12,
R36, R44 and R49, not a network connection. Faults are applied on
temporary copies only. `--routing` intercepts solvers, not a refit.
The last command is a **diagnostic**: add `--strict` to require no
admitted faults (expected to fail at this revision; see R52).

```sh
export OPENBLAS_NUM_THREADS=1
mag=7681cdafd90
service=5343069f177
tools/codex_review_pub3.py "$mag" "$service" --extended
tools/codex_review_mag_guard.py "$mag" --strict
tools/codex_review_mag_guard.py "$mag" --amendments --strict
tools/codex_review_mag_guard.py "$mag" --aggregates --strict
tools/codex_review_mag_guard.py "$mag" --comparison "$service" --strict
tools/codex_review_tier3.py "$mag" "$service"
tools/codex_review_tierraw.py "$mag" --times
tools/codex_review_tierscore.py "$mag" --published
tools/codex_review_tierfit.py "$mag" --routing
tools/codex_review_tierfaults.py "$mag" --pipeline --strict
tools/codex_review_tierback.py "$mag"
tools/codex_review_tierrecovery.py "$mag" "$service"
tools/codex_review_skprobe3.py "$mag"
tools/codex_review_skdesign3.py "$mag" "$service"
tools/codex_review_sktime3.py "$mag" --published
tools/codex_review_skbounds3.py "$mag" --detail
tools/codex_review_skfit3.py "$mag" --routing
tools/codex_review_skback3.py "$mag"
tools/codex_review_vizcases.py 9963a3679ea
tools/codex_review_offline3.py --self-test
tools/codex_review_skfaults3.py "$mag"
```

[V] Corrected targets and viewer controls. Start from the same working
directory. `--cut` and `--mag` change separate temporary copies only.
R69 ran the viewer on `0ddf003481a` without `--mag` or `--previews`;
the commands below include R70's checks on the final viewer. The browser checks
require Playwright and a local Chromium executable (R61). R58's
`catfaults` is diagnostic at `633e770ca98`; the next command requires
the correction in R71.

```sh
export OPENBLAS_NUM_THREADS=1
mag=633e770ca98
viewer=aaff456df89
tools/codex_review_pub3.py "$mag" 5343069f177 --extended
tools/codex_review_catalog2.py "$mag"
tools/codex_review_catfaults.py "$mag"
tools/codex_review_catfaults.py 908344ac276 --strict
tools/codex_review_tierrecovery.py "$mag" 5343069f177 --published
tools/codex_review_tiershape.py "$mag"
tools/codex_review_skfaults3.py "$mag" --strict
tools/codex_review_skfit3.py "$mag" --routing
tools/codex_review_skback3.py "$mag"
tools/codex_review_vizcases.py "$viewer" --support
tools/codex_review_offline3.py --self-test
tools/codex_review_browser3.py --self-test
tools/codex_review_vizfaults.py "$viewer" --strict
tools/codex_review_viz3.py "$viewer" --menus --cut --mag "$mag"
tools/codex_review_vizheld.py "$viewer"
tools/codex_review_vizdom.py "$viewer" --previews
```

## Round 1 — December 16, 2026

[V] The first available tip `811511a6c4b` differs from its base only at
`sessions/graph-mag/STATUS.md` (setup). No independent session ref on the
first fetch. No ground to assert freeze, timing or disjointness yet.

[V] `orchestration/finalize-history.sh codex-review-3` returned
`pt/codex-review-3 tip=2fa7a4c713e contains_old_base=no host_hits_in_history=5`.
All five lines are in base commit `6b6fb711d5e`, not a session change.
The per-file counts for `orchestration/specs/{graph-mag,codex-graph-2,codex-review-3}.md`
are 2, 2, 1 (lines 7/25, 8/17, 13). Reproduction without printing names:
use the checker's expression on additions in `git log -p --format= d41ad64c59a..6b6fb711d5e`,
then `6b6fb711d5e..2fa7a4c713e`. The counts are 5 and 0. They indicate
instructions in the base, **not** evidence that compute was used. Removing
text at a later tip would not clean that history.

## Round 2 — what is actually held out?

[R] The two reservations in `c9fbaf77bb8:sessions/codex-graph-2/STATUS.md:10`
pass the problem test, **not** a new-kernel test. `811511a6c4b` is unchanged.
Run from `polymorphic-tensile/`:

```sh
tools/codex_review_disjoint.py gfx1201:4352:128:16384:1:10613 gfx1201:3968:128:15872:1:10613
tools/codex_review_influence.py 35924204c7c 5e91e25c6a3
tools/codex_review_influence.py 35924204c7c 5e91e25c6a3 --floors
```

`tools/codex_review_disjoint.py:historical,audit` reads the last pre-spec
tree `d41ad64c59a`. Keys are architecture, M, N, K, batch; changing types,
layouts or labels does not turn an old problem into a new one. The extra
screen ignores architecture and batch and also tests interchanged M/N.

| Set | Rows | Distinct problems |
|---|---:|---:|
| `graph/measurements.csv` / usable in `graph/eval/predictions.csv` | 1,026 / 893 | 218 / 208 |
| `graph/codex/measurements.csv` / `scope=test` | 1,394 / 720 | 351 / 91 |
| Union of complete ledgers / scored subsets | — | 351 / 208 |
| Add `data/benchset_gfx1201.csv`, P2/P3 frozen menus and parity cells including D1 | — | 584 |

Neither reservation collides even on the extra screen. The expanded set
(514 gfx1201, 45 gfx942, 25 gfx950) is an exclusion list, not a set of valid
timings. Inputs `gfx1201:4096:128:4096:1:10613` and its M/N swap, an exact
duplicate of the first reservation, zero M and an absent index all exit
nonzero. No live dispatch is inferred from a reservation.

[V/R] The core ledger already names 10613 on 70 rows / 15 problems, including
all 12 option-B rows. `graph/kernels_gfx1201.csv:solution=10613` records
64×64×64, SU32, PGR2. See `notes/uso-column-mode.md:467–487` for the scoped
729 mapping and the unchanged stored UID even when the split changes.
Check the actual library, name, split, coalescing, USO and reduction path,
not just the UID. An input held out by shape can test transfer on a known
kernel; it cannot establish transfer to a new kernel or architecture.

### Prior scores are baselines, not a new test

[R] `tools/codex_review_influence.py:core,interval,compare,floors` reproduces
the original *difference of medians* (model minus zero; smaller is better).
Problem weighting first takes each problem's median loss for each method.

| Frozen arm | Row gap | Problem gap | Row gap range deleting one whole problem |
|---|---:|---:|---:|
| Core LOCO structure | +.0054979 | +.0090898 | +.0036716 to +.0063578 |
| Core LOCO anchored | +.0052497 | +.0079181 | +.0035466 to +.0063500 |
| Independent signed interval | −.0001221 | +.0008824 | −.0007995 to +.0006225 |

Only 559/893 have a core floor under the prior definition. On the 299
paired observations with both recorded tolerances, the signed interval
ties zero on hits (91 each, 4 gained and 4 lost). This is not an equivalence
test. Keep native-panel scores distinct from the common comparison. Neither
the studies nor different arms on one problem are independent replications.

## Rounds 3–4 — admission before timing

[V] `92ba39c99cd:graph/edits/codex-review-3-roof.json` froze the isolated
roof comparison and `a89227f6512:sessions/codex-review-3/STATUS.md` flagged
the driver, probe and exclusion issues. `9cf188e1c55:bench/gfx1201/graph_mag_id.sh:62–75`
allowed an arbitrary DONE prefix on resume. In `565becef833` the same
driver's `cellrun,terminal` now check completion, occupancy of the shared
device by named processes and harness exit; the lock covers a separate
configuration process followed by timing. That is stronger evidence, not a
packet capture of timed launches. `bench/gfx1201/uso_timing_harness.cpp:516–617`
validates twice then probes twice; VALID is sampled, not a bitwise test.
`565becef833:sessions/graph-mag/STATUS.md` limits its claim accordingly and
records setting aside the original timing files. A machine identifier added
in `9cf188e1c55:sessions/graph-mag/STATUS.md:35` is gone at the new tip but
was still in history. No inference of compute use from a textual hit.

## Round 5 — replay the ID freeze, not the fit

[V] Each arrow below passes `git merge-base --is-ancestor LEFT RIGHT`;
`git diff --stat` shows no intervening change to the listed frozen prices.
These are publication-order checks only; neither Git nor file timestamps
can prove the absence of earlier launches, reads, or unreported attempts.

* `9cf188e1c55` design → `d2d1e99a1d7` probes and
  `graph/edits/graph-mag-id-frozen.json` → `565becef833` v2 timing driver;
  no committed ID timings at this tip.
* `168ce826162` model and `graph/codex-2/prior.{csv,json}` → `f0f097719a4`
  gate → `e74c8632d24` local timings and remote guard → `ec576e6a2fc`
  remote timings and `graph/codex-2/identified.{csv,json}`. No scored
  historical output in this range. The historical labels already existed.

[R] Run `OPENBLAS_NUM_THREADS=1 tools/codex_review_mag.py d2d1e99a1d7`.
`project,disjoint` enforce the pre-spec 61-file, 1,029-triple, 398-weight
frame, explicitly exempting only nine aggregate records. All 580 distinct
triples from the extended 584 problems in round 2 are included (also
checks the `rows,cols,depth` ledger). The two peer problems and all 76 ID
problems are disjoint from history and each other even swapping M/N; no
same-role (M,K) reuse. One (M,K)=(3072,8192) does occur as historical
**(N,K)**. Of 39 ID indices, 23 occur in the core ledger (79/108 ID cells).
This is index overlap, not proof of binary or UID identity.

[R] `launch,frozen` reproduce all 432 percentages at six decimals from the
four input hashes, including the actual `tools/graph_core.py` hash
`2c6d02f0d8fd7664…` and `graph/constants-v2.json`. The field `model_commit`
is the **parent HEAD**, not a sufficient replay pin (`tools/graph_mag_id.py:cmd_freeze`).
`git show 9cf188e1c55:polymorphic-tensile/tools/graph_core.py | sha256sum`
starts `85bd6a92b362d0a7`, identical to `d41ad64c59a`. It lacks the explicit
`resident_wg` input (`d2d1e99a1d7:tools/graph_core.py:_mechanism_state`).
Using that parent instead changes 28 calibrated and 2 prior probe-window
prices, no primary prices. Keep the frozen file untouched; bind the replay
to the containing tree and hashes. All probes have split 1; WGM is 1 on
eight, 8 otherwise. Occupancy is metadata, not observed concurrency.

[R] `roof,level,derivative,report`: with common operand weights, the isolated
contrast at r=1 is +31.948798%, not +25%. At priors the two camping-only
formulas differ by >1e−6 pp on 494/602 historical removal rows (median
absolute difference .53816 pp; largest +14.49798 pp, `m2358af064b`). This
is a **description** discrepancy, not a change to prices or GPU measurements.

For `r=rho/rho0`, `f=I0/(I0+iters)`, `x=kappa_camp*f*imbalance`, let
`a(z)=z^4/(1+z^4)` and `g=a(r*(1+x))*x/(1+x)`. The camping log-level
gradient in log parameters `(kappa_camp,rho0,I0)` is
`(g, a(r)-a(r*(1+x)), g*(1-f))`. Subtract base from edited. The last
column is proportional to the first within a fixed iteration count (all
28 historical groups have rank ≤2). On the ID design, maximum discrepancy
vs centered differences at step 1e−5 is 4.36e−11 or less. Primary, 101/108
moving, rank three at tolerance 1e−10:

| Constants | Singular values | Condition number |
|---|---|---:|
| priors | 1.49702, .65888, .14764 | 10.14 |
| phase-1 calibration | 1.03895, .47664, .00503 | 206.72 |

[D] Numerical rank doesn't establish a resolved phase decay. Near the old
upper bound `I0=8192`, `1-f` is small. Compare sensitivity to observed
noise and report bounds, not just a count of nonconstant prices.

## Round 6 — timing guard challenge, before aggregation

[R] `tools/codex_review_mag_guard.py 565becef833` reads only a terminal v2
`time_id-f16-8960x16x1536_rep0` timing, stderr, and probe from the local
`~/pt-data/graph-mag/raw2` archive. `reader` imports the indicated trusted
snapshot into a temporary directory. The original frame passes before and
after. `faults` changes one property per copy (all occurrences for coherent
errors); `--strict` fails until all faults are refused. **Synthetic reader
failures, not evidence of corruption in the measurements**:

* [R] `tools/graph_mag_id.py:parse_time` accepted 7/12 damaged timings:
  zero calibrated calls, malformed or inconsistent estimate, NaN or
  impossible relative error with pass=1, changed workspace, contradictory
  `same`. `bench/gfx1201/uso_timing_harness.cpp:465,553–597,635–637`
  computes `same` by equality, compares against a finite tolerance and
  prints the 10 ms iteration budget clipped to [3,5000]. Allow for rounding
  `est_us` to three decimals before testing the budget.
* [R] `tools/graph_mag_id.py:parse_probe` called through `parse_time`
  accepted 14/18 damaged probes: `pass=10`, two OFF validations, preceding
  failed SUPPORTED or spare PIN, changed split bytes, ON still packed OFF,
  wrong K in all four dumps, wrong kernel symbol, extra launch, missing K,
  equal-product but wrong grid, wrong stride, validation/probe disagreement,
  different timestamp. As a concrete example, replace `01 00 00 00 (1)`
  by `01 00 20 01 (18874369)` for both ON internalArgs. Both low words are
  1; the packed stagger is now nonzero despite printed USO1. Sloppy fields
  bypass the comparison because `strip` removes them before comparing.
* [D] Bind all four packets, including sampled validations, to the TN
  shape, fixed index/name, split and **full** argument words, not just
  OFF↔ON equality. Require one exact record in order and identical header
  with time. This is possible offline; no new timing or refreeze needed.
  Recheck the input hashes, key sets and derived retention fields on
  ingestion as well (`load_probe,load_rows` currently key or filter CSVs
  without testing completeness). The independent reduction will test the
  actual packets and distinguish them from this fault injection.

## Round 7 — independent service identification audit

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_service.py 3c43faad9d2`
checks the committed `graph/codex-2/{gate,measure,service}.txt` bytes,
all identification hashes, both manifests and their prediction hashes.
`publication,local,gates,remote,measure,verify` do not call the target's
reader or fitter. `challenge` alone imports its raw reader. The score
commit follows `ec576e6a2fc` without changing those bytes. No new device
run. Keeping model prices out of the review feed until both freezes.

[V/R] `tools/codex_graph2_device/incumbent.cpp:86–149,210–298,311–345`
binds actual main and post function, launch count, geometry, pointers,
split, packed words, dimensions and scalar values. The two shapes use
scoped index 729, UID 366143595342083825 in **both** arms. Main groups
136→136 and 124→992; the latter needs the post kernel and 16,252,928 B of
workspace. The packed main word changes from 18874369 to 1 or 8, not a
change of incumbent. `getAlgosFromIndex` establishes a pinned probe, not
that the full release heuristic would select this solution on either new
shape. Do not generalize the pin to top-1 dispatch.

[R] `exact_digest` reconstructs the complete expected half matrix from
`Problem::fill` in column-major order: all four exact controls per problem
match in gate **and** timing logs (hash prefixes `7a81fec906edc45e`,
`ba6fb547fbad4f36`). `Arm::gate` checks every finite element by bytes on
replicated inputs and compares independent prefill digests. Edited rows
and columns have zero differences; OFF row controls have 6,464 and 4,224.
The recorded counts support both axes on those fills and pins only. This
is not an accuracy test of arbitrary random inputs.

[R] 72 local slots (9 mirrored four-slot blocks per contrast), 942 mains
per arm including 6 validations, 942 posts on split only. For the separate
90-slot service trace, `tools/codex_graph2_device/service.cpp:25–65,101–153`
and `signature,remote` agree even on the last launch's returned ticket
sum: each bank contributes the integers from `(R-1)*38*steps` through
`R*38*steps-1`, R=64. All durations round-trip as single-precision event
milliseconds converted to µs/call, 48 or 64 timed calls. Medians use paired
arithmetic means, not ratios of marginal medians:

| Measured edit/control | latency % | median abs control % | paired SD pp |
|---|---:|---:|---:|
| USO1/same pin OFF | +12.187586 | 1.562099 | 1.285483 |
| USO1+split8/same pin OFF | +81.326923 | .885676 | .773878 |
| dependent 128/64 | +87.912237 | .565456 | .549694 |
| ticket 128/64 | +94.889128 | .082963 | 1.028105 |

[R/D] `coefficients,solve,prices` solve the two declared linear constraints
and recover both service estimates and prior/inverse prices. Centered
log-log differences agree with the published Jacobian (det .0339211,
condition 2.62). This is conditional on the fixed exposure assumptions,
not validation of them; two equations leave no independent residual.
For the remote increments the **maximum** implied intercept over nine
blocks is 1.16643 or 2.55333 µs, both below the **minimum** zero-step
4.52190 µs. The ticket and empty probes are not even the same kernel or
grid. No common dispatch intercept or GEMM transfer is established.

[R] **Four of 18 synthetic contradictions pass** the pre-digest
`tools/codex_graph2_probe.py:read_local` when gate and timing are damaged
consistently. Substitute another 64-hex digest throughout one exact fill;
set nonzero=1 with zero differences for all rows or all columns; or set
OFF row differences to 557,055. A uniform axis forces the nonzero count
to be a multiple of its length, and each column has at least one matching
row (the origin). Require the exact digest and these necessary count
bounds. The actual recordings pass. `tools/codex_graph2_identify.py:admitted`
also checks the original bytes by hash: these are **not** bypasses of
that post-publication check. Recheck with `--strict` after correction.

## Round 8 — cross-operand amendment and first complete pass

[V/R] `00eec6548bf:data/graph_mag_idset_amendments.csv:2–5` excludes
exactly the four cells predicted by the cross-operand test in round 5.
`data/feature_enable_p2_frozen_gfx950.csv:27` and
`data/feature_enable_p2_measured_gfx950.csv:36` have M,N,K = 1024,3072,8192,
not a matching GEMM and not a scored core or independent problem. The
stricter weight rule leaves 104/108, 72/76 problems. This **was** an
amendment during collection, not part of the initial design. It follows
deterministically from the pinned pre-experiment data. `notes/graph-mag.md`
§1.9 discloses the smoke read, repeat and discarded v1 frames; §1.10
at `f827f3b0c6a` adds overlap and paired-support diagnostics. No evidence
of a performance-dependent exclusion. Git cannot verify non-access.

[R] `tools/codex_review_mag_guard.py f827f3b0c6a --amendments` confirms
`tools/graph_mag_design.py:used_problems`' 185-file manifest
`53a310956a8a9066…`. On isolated copies `main --check` refuses a missing,
partial, duplicate or out-of-design A1 but accepts an extra **valid** ID
or changed reason. `amendments()` itself refuses only the duplicate of
those six corruptions. `tools/graph_mag_id.py:cmd_cells` calls that reader,
not the design check. Pin the amendment digest **and** require equality of
amendment IDs and the mechanically excluded set, not just containment.

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_mag_raw.py f827f3b0c6a --first`
uses the local release metadata and completed v2 process-0 files only.
`provenance,identities` reproduce the recorded harness, both libraries and
device-tree hashes; the compiled index→UID→index round trip succeeds for
39 unique UIDs on all 108 probe pins (`tools/codex_review_r2pins.py:metadata`).
Stored GSU 1 on 84 and **−1** on 24; the launch word, not that stored
sentinel, gives the effective split. See
`../projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:693–694,2144–2163`.

[R] `packet,decode,audit` check all 416 full configuration/validation
packets on 104 included processes (12,480 timing slots), exact first-pass
order, calibration, mirrored block schema, provenance and exit. They
reject all 30 faults from round 6. Process headers span 12:21:32–12:31:50
PST; ordered timing/probe/stderr file-hash digest
`958c5982b60139d7c125ff0d1833e72b64683d7b942e641c1f4cb9f724ec4f9f`.
This is a control, **not** a single-repeat result. The compiled UID check
is external to the timing stdout; paired reduction still needs process 1.

## Round 9 — reader retest and archive arithmetic

[V/R] `dec10e63122` closes R7. `tools/codex_graph2_probe.py:exact_digest,read_local`
now checks the known exact digest and count bounds. `tools/codex_graph2_identify.py:admitted`
pins the revised reader separately; the original acquisition hash, raw logs,
identification JSON and both price files stay unchanged. Run from here:

```sh
tools/codex_review_service.py dec10e63122 --strict
tools/codex_review_graphp3.py d41ad64c59a --production d41ad64c59a
tools/codex_review_archive2.py dec10e63122
```

[R] 18/18 corruptions rejected with both original controls still passing.
`codex_review_archive2.py:panel,metrics,score,recovery` checks the immutable
inputs (including `codex_review_graphrows.py:audit`'s 1,394-row independent
reduction and the separate P3 replay). 720 and 89 test rows only; all
809 joins agree on geometry citation, scope, key, pin, reference, method,
percentage endpoints and matched outcome. All 218 score rows agree at
published precision, including undefined ranks on ties, one vote per
problem, paired gains/losses, and deletion of whole problems. No row is
marked release-eligible. No substitution turned into a measured recovery.
20 of the 21 P3 problem keys already occur in the predecessor; never pool
them as 112 independent problems. Interpretation and quantitative comparison
with the other arm wait for its held-out freeze.

[V] In `7dc10c5ed81`, `tools/graph_core.py` and `graph/graph-v2.json`
replace both legacy performance formulas with `roof_log` and add the
launch, reduction and split forms. `git diff d2d1e99a1d7 7dc10c5ed81 --
polymorphic-tensile/tools/graph_core.py` changes node and edge descriptions,
not cost functions. Keep using the original evaluator hash at ID freeze.

[H] Before any new diagnostic, `graph/edits/codex-review-3-dispatch.json`
declares the intersection check. The prior endpoint test allows a different
dispatch time per contrast. Nonempty intervals need not admit the same
dispatch time, even on one device. This is an analytic falsification test,
not a fit, parameter search, or validation of the launch-count scenarios.

## Round 10 — stronger bound on a dispatch-only explanation

[R] `tools/codex_review_dispatch2.py ad065ffd835` implements the check
declared in `83f428a1caf`. `schedule,service` independently reconstruct
150 stream costs under each of the two frozen service sets: ceil K steps,
grid, static cuts, queue tickets with terminal misses, separate operand
widths, four-real-product complex rate, µs units, and S/Q versus S/A.
These are the **declared models**, not proof of actual issue or transfer
counts. `counts,audit` reproduce launch scenarios, nonlaunch terms, prices,
limits, refutations and median errors in `graph/codex-2/dispatch{,-summary}.csv`.
Source guards are in percentage points; they need not be pure noise SDs.

[R] `interval` inverts both guard inequalities from the graph record.
`bound` counts the largest intersection by ordered starts/ends (starts
before ends at equality). There is no chosen dispatch, fit or repricing.
Each entry is **observations / individually compatible / maximum jointly
compatible**, separately within each archive. The last column assumes
one shared dispatch across both architectures, as in the frozen formula.

| Archive / launch count scenario | gfx942 | gfx950 | Shared |
|---|---:|---:|---:|
| predecessor / frozen | 36 / 28 / 16 | 25 / 20 / 14 | 61 / 48 / 27 |
| predecessor / conditional | 36 / 29 / 19 | 25 / 16 / 10 | 61 / 45 / 24 |
| P3 / frozen | 49 / 33 / 26 | 40 / 36 / 15 | 89 / 69 / 35 |
| P3 / conditional | 49 / 34 / 28 | 40 / 34 / 15 | 89 / 68 / 40 |

[D] Frozen per-contrast endpoints alone rule out 13 and 20. Even allowing
**separate constants per device** rules out at least 31/61 and 48/89
jointly. Witnesses: `dispatch.csv:3,11` and `:72,63` each give disjoint
nonempty intervals on gfx942 under either count scenario. The evidence
rules out a scalar dispatch repair with all other graph edges fixed. It
does not identify which other edges are wrong or which count model to use.

## Round 11 — local curvature is not an out-of-sample guarantee

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_mag_info.py 1865f96daae`.
`slopes,information,check` use the pre-spec model and reconstructed
contrasts from `tools/codex_review_corev3.py:prepare,replay`, not the
target's information solver. With the declared steps and noise scale
`sqrt((noise_pct/100)^2+.01^2)`, all 24 sets of support counts, information
diagonals, nominal errors and maximum absolute correlations agree with
`graph/eval/graph-mag-identification.json` (SVD of J instead of pinv of
JᵀJ). 849 training rows, 208 problems. Condition numbers are 6,809 and
7,875 for **J**; the reported 46.36 and 62.01 million are for **JᵀJ**.

[D] These diagnostics assume row-wise constant standardized error scale,
not a covariance estimate from the repeats. RMS standardized residuals are
7.74 anchored / 9.90 structure, not one. `I0` sits at the upper limit,
`launch_us` and `kappa_local` at the lower. `graph_core_eval.py:identification`
tries a **positive** 0.1% step even there. With an inward 1% change in I0,
363 of 543 training rows with a recorded floor move by >1e−9 pp, **none**
by more than its own floor. Even halving I0: 18 exceed floor, none 1 pp.
These are sensitivity witnesses at frozen parameters, not new fits.

[R] Dividing each J row by sqrt(rows on that problem), log-I0 nominal
inverse-information scale goes .484→1.904; one problem supplies 42.4%
of the original diagonal. For anchored `ws_probe_us`, `split_wg_cost` and
`launch_us`, the largest problem supplies 96.0%, 81.5% and 77.1% respectively.
These are marginal information shares, not independent trials. The
weak-support labels stand. `tools/codex_review_corev3.py:split` leaves only
61 stream rows for removal LOCO and **zero** stream rows for stream LOCO.
A full-data `IDENTIFIED` label does not carry over to that family's fold;
the nominal errors ignore shared problems, the soft-L1 weighting and the
one-sided parameter bounds (`tools/graph_core_eval.py:fit,BOUNDS`).

## Round 12 — complete timing pairs and address bounds

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_mag_raw.py 1cd187f13c2 --compare`
reproduces `data/graph_mag_id_cells_gfx1201.csv:2–109` (SHA-256
`cd8db31749c87407a27c22bada710b1365cd6c6a50a2fc3a80173305e05b5fde`).
Four A1 rows have no estimates and were **not** opened. `decode,audit`
verify all 208 included v2 processes, 832 packets and 24,960 slots in
forward then reverse cell order. Digest of the ordered binary SHA-256s
of timing/probe/stderr, per included ID in design order, then rep 0/1:
`5771fd581a30d22a00225ee1f3742d867a6d3831231cae7eb74ab512f8405a39`.
Headers span 12:21:32 to 12:42:07 PST. Commit times on December 16:
freeze `d2d1e99a1d7` 12:13:04, v2 driver `565becef833` 12:24:51,
A1 `00eec6548bf` 12:31:03, secondary checks `f827f3b0c6a` 12:33:25,
cells + blind score + fit `1cd187f13c2` 12:43:00. The **forecasts**
precede the v2 headers, not every driver or protocol amendment. No
claim about the exact time of execution or reading the data follows
from Git alone.

[R] `reduce_pair` agrees on all numeric fields at published precision.
12/104 fail controls: NUL rep 0/1 fail 6/5 times, POL 1/3 (overlap),
host 0. Retained 92 on 67 problems; median absolute null .56721 pp,
median effective floor .58151 pp. Across-process SD sets 24 floors;
9 pairs disagree in sign, 43 estimates resolve against max(1 pp,
3 × floor). These are **timing** checks, not correctness evidence for
USO. The intact frames pass a stricter reader. `1cd187f13c2` still uses
the R6/R8 readers. `tools/graph_mag_id.py:load_rows` trusts retained
IDs, grouping, bands and pin metadata without binding the full ledger.

[R/D] `tools/codex_review_address2.py 11e61e57534` independently
reconstructs **659 RDNA rows per freeze**, complementing R10. `Geometry`
uses bit sets of 256-byte classes touched in each 4096-byte period,
singleton and intersecting mask pairs, issue and reload bounds, packing,
and split traffic. `replay` matches all interval ends, nine certificate
groups and the three split witnesses in `graph/codex-2/{exposure,split-bounds}.csv`.
Distinguish `tools/codex_graph2.py:Price.pct`'s **projected point** from
an arbitrary level in its interval. For a clamp interval containing 1,
the projected denominator is 1 for every nonnegative coefficient. For
the full ratio interval the lower endpoint divides by the *upper* clamp
level instead. The point proof is valid, not an interval or hardware
sign guarantee. No replacement prices, calibration or peer comparison.

## Round 13 — publication boundary and two different trust checks

[V] `git merge-base --is-ancestor` succeeds for each arrow:
`1cd187f13c2` (ID results) → `5f3004ab67b` (893-row historical freeze) →
`0debb36c51c` (scoreboard only). The first two also contain the prior
measurements; this is a **back-test**, not prospective timing. The other
historical freeze `ec576e6a2fc` precedes `3c43faad9d2` (scores). Both are
now public. `git diff 5f3004ab67b 0debb36c51c -- graph/eval/graph-mag-predictions.csv`
is empty from this directory. `graph/edits/graph-mag-heldout-frozen.json:predictions`
binds SHA-256 `d0b00ace74e0b87285b46524435d26d7db0667597fb40dea796d1768eeed1d68`.

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_mag_guard.py 5f3004ab67b --aggregates`
tests `tools/graph_mag_id.py:load_rows` and `tools/graph_mag_eval.py:load`
on temporary copies (`variants,aggregates`); before/after controls load
92 and 893. The ID reader accepts **17 of 18** corruptions: even a
duplicate first retained row, changing its M to 8192, or reinstating a
control failure by toggling one flag. It rejects a NaN. That can change
the fit population, LOPO partition and band decision without changing
the pinned kernel. Bind the approved cells digest at downstream reads.

[R] The forecast reader rejects **all 10** changes with the original
sidecar. If a producer rewrites CSV **and matching sidecar**, the same
reader accepts six: problem, family, kind, floor flag, price and abstention
flag. This does **not** bypass the published Git hash. Require the frozen
digest, not just a checksum regenerated by the producing command. Pin
measurements and ID inputs for `kernel_split` too. All corruptions are
synthetic; no sign of altered published records. R6/R8 also reproduced
unchanged on the freeze revision.

## Round 14 — memory gate supported, pooled advantage fragile

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_mag_id.py 3e6a377d572`.
`support,blind,score` reproduce all 52 blind summaries against the
immutable pre-timing prices, including midranks, sign and direct floor
hits (`graph/eval/graph-mag-id-blind.json:arms`). Calibrated primary:
median absolute log error .024490 vs zero .019544; 21 vs 29 of 92 within
one floor, 41/43 resolved signs correct. Primary priors .032938.
Probe window gives the **same medians**, not identical forecasts or
ranks (calibrated ρ .43026 vs .43289; see R5). Direction alone cannot
support parity.

[R] `fit` at both triples from `graph/graph-mag-constants.json:windows`
reproduces 184 fitted contrasts, soft-L1 objectives (175.118891 primary,
175.119005 probe), support counts, bound flags and in-sample scores.
For the primary the noise-scaled log-parameter Jacobian has condition
389. The log-I0 gradient of cost is −.0941 at the upper bound; the
outward sensitivity counts 38 rows / 31 problems but a 1% **inward**
change moves no price by even .004 of its measured floor. No 1% decrease
in either other parameter moves a price by its floor either. Local
sensitivities at fixed constants, **not** validation of a fitted law.

[V/R] `tools/graph_mag_id.py:lopo` excludes all dtype variants of the
same triple. `cmd_fit` saves only 4-decimal LOPO percentages, not fold
constants. `codex_review_mag_id.py:lopo` bounds the median log loss error
by `max_i -log(1−.000050001/(100+p_i))` (about 5e−7). **Both** windows'
six-problem, strict-improvement gates agree even allowing this error.
Gap is graph median minus zero median using the rounded saved LOPO
predictions. Delete one whole problem from scoring only, never refit.

| ID band | Rows / problems | Row gap | Problem gap | Delete-one row gap range |
|---|---:|---:|---:|---:|
| memory | 51 / 32 | −.011040 | −.008162 | −.015443 to −.005859 |
| transition | 33 / 27 | +.002061 | +.002061 | +.001111 to +.004688 |
| compute | 8 / 8 | +.000014 | +.000014 | +.000008 to +.000020 |
| pooled | 92 / 67 | −.000264 | +.001755 | −.001082 to +.000434 |

[D] Primary compute ρ is .131739 from the rows vs .214286 reported:
`id-f16-8960x2048x1536` and `id-f16-6144x2048x6144` tie at .0026% after
rounding. Pooled .435719 vs .435856. Not evidence of a wrong gate. A
supplemental, hash-bound **unrounded** LOPO and fold manifest would
permit exact reconstruction without a refit. No change to the freeze.

## Round 15 — held-out graph-mag replay, not a deployment rule

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_mag_score.py da25511fb4e`.
`freeze,replay` bind both frozen manifests and the pre-spec measurements,
rebuild training eligibility and purge by problem and source across all
nine families, and reproduce 3,572 numeric fields plus 1,786 abstention
flags. See `tools/codex_review_corev3.py:prepare,replay,split` for the
independent anchored and structural denominators including S/Q. Checked
the saved fit support, named free parameters and all fixed triples, not
optimizer convergence. `summary,compare` match **every field** of
`0debb36c51c:graph/eval/graph-mag-scoreboard.json`, including phase-1
comparators, undefined ranks, priced-only zero and macro overlap.

[R] `checks` uses the same forecasts and labels; no new model selection.
Columns: median absolute log error of model vs zero, then median of
within-problem median errors for each, then hits at one recorded core
floor (unavailable floors omitted from hits only).

| Slice | Rows | Row | Problem | Hits model : zero / known |
|---|---:|---:|---:|---:|
| ID anchored | 893 | .023268 : .025656 | .022758 : .022456 | 174 : 187 / 559 |
| ID structure | 893 | .023489 : .025656 | .022921 : .022456 | 175 : 187 / 559 |
| Gated anchored, zero on abstain | 893 | .023545 : .025656 | .022696 : .022456 | 180 : 187 / 559 |
| Gated anchored, priced | 488 | .050428 : .074008 | .043586 : .043586 | 84 : 91 / 350 |
| ID anchored excluding substitution, kring and failed nulls | 849 | .022968 : .025424 | .022921 : .022696 | 166 : 179 / 543 |
| ID anchored removal | 602 | .022406 : .024590 | .020486 : .020996 | 95 : 107 / 312 |
| ID anchored memory removal | 277 | .048014 : .084524 | .037985 : .033570 | 34 : 39 / 161 |
| ID anchored no macro/index overlap | 409 | .025823 : .025434 | .024068 : .023647 | 80 : 88 / 230 |
| Same, gfx1201 only | 348 | .022940 : .022416 | .021856 : .021377 | 64 : 69 / 169 |

[D] The headline row gain survives deleting any one problem (anchored
gap −.003709 to −.001282), but **not** weighting each problem once. The
preregistered rank condition in `notes/graph-mag.md:§1.7` fails for both
arms: anchored .54318 vs .55163, structure .54068 vs .54931. Comparing
anchored to structural exaggerates neither score but understates the
like-for-like drop. A small positive gap is a narrow loss, not evidence
of equivalence. Gated **priced-only** does tie by problem (127 problems).
The win does not imply more predictions at a measured noise floor.

[V/R] Corrections to `e2a3be20c1b:notes/graph-mag.md:§§2.1,2.4` and
`sessions/graph-mag/STATUS.md:Summary`: §1.9 says A1 rows were never
parsed. Distinguish 216 terminal timings from **208** complete frames
credited here. §1.10 was added *during* acquisition, before the published
results, not before timing. Only **camping** is gated to memory. Of 488
non-abstentions 425 are memory, 47 transition and 16 compute (33 column,
28 stream, one remap and one substitution outside memory); 134 prices
are zero at saved precision. `tools/graph_mag_eval.py:gated` cuts a
term, not an entire band. Of the 484 overlaps, 286 match both pin and
macro and 198 macro only. Call it macro overlap, not 484 identical
kernels or certified UID matches. No transfer benefit demonstrated on
the other 409, even the 225 still priced (.054772 vs .050123).

## Round 16 — compare like with like

[V/R] Both historical forecast freezes precede either comparison
(`5f3004ab67b` → `da25511fb4e`, `ec576e6a2fc` → `dec10e63122` →
`db2c0f3fba5`; between branches this is publication order, not ancestry).
`OPENBLAS_NUM_THREADS=1 tools/codex_review_common2.py 4c85216db80 db2c0f3fba5`
checks both directions. `roster,pair,option` reconstruct 349 matches
from `d41ad64c59a:graph/codex/v3-prices.csv` (334 minus `m23298ba0c4`:
singleton 4+1), plus all strict option-B `source,edit_id` pairs. No
matching by outcome. Verified source lines, geometry, component types,
transpose, pin, actual edit, grid, split, runtime flag and **S/Q**, not
S/A. For option B the scoped index is 729 vs 10613 in the global table.
`graph/codex-2/common-roster.csv` SHA-256 `0fba287aab89eb15…` predated
the peer freeze; 330 indexed and 3 legacy heuristics, separately 12
splits and 4 clamps. Local geometric reductions and canonical medians
of the two strict repeats differ by up to .084919 pp (historical
differences ≤.000497 pp). Kept one canonical observation per contrast.

[R] `compare,service_scores` match all fields of both
`graph/eval/graph-mag-vs-codex-graph-2.json:panels` and
`graph/codex-2/peer-{rows,scores}.csv` (349 and 168 rows). Median
absolute log errors; **gated** here means anchored with abstentions
scored as zero. No mixing the best arm in each family.

| Support | Zero | Graph-mag anchored | Gated | Service ID |
|---|---:|---:|---:|---:|
| Indexed 330 | .020979 | .019206 | .017800 | .018941 |
| Same, one vote per problem (84) | .036493 | .031109 | .031554 | .035663 |
| With heuristics 333 | .020498 | .018763 | .017653 | .018897 |
| Indexed removal 232 | .015307 | .014616 | .013024 | .014345 |
| Indexed stream 61 | .065630 | .077424 | .077424 | .084919 |
| Splits only 12 | .357113 | .241754 | .241754 | .044944 |

[D] Indexed, graph-mag anchored beats service ID on 149, ties 46, loses
135, **but has higher median error**. Three legacy heuristic rows or a
problem vote reverse the median ordering. In `notes/graph-mag.md:§2.6`
specify **gated** for the removal median win. Service prior alone beats
zero by row on stream (.060085), but .129196 vs .058337 by problem.
These are not 61 independent wins. The split difference persists under
geometric labels (.242094 vs .044952); only two problems, and pricing
cost vs incumbent is not evidence of recovery vs clamp.

[R] On its **own** 720 rows, service ID .016603 vs .017027 zero, ρ .5567,
.019026 vs .019742 by problem (`tools/codex_review_archive2.py db2c0f3fba5`,
`graph/codex-2/scores.csv:family/all`). For P3, .041050 vs .073994,
but prior .027394 and 33/89 ID vs 34/89 zero within the source guard.
`recovery` finds all six g=4 signs wrong against matched clamp. The
R12 all-c bound +10.37037% is for the **projected** ratio. Allow the
full identified clamp interval and its lower ratio endpoint is +2.42644%
for interleaved, −.56853% for coalesced (both still miss roughly −33%
in `graph/codex-2/split-bounds.csv:2–4`). Do not promote either path.

## Round 17 — do not score an unmeasured recommendation

[V] At `4c85216db80`, `tools/graph_mag_patterns.py:one,main` asks
`tools/graph_core.py:pattern_lookup` for a **pattern** on the trigger
cell. The latter expands `_variants` and returns the best representative.
This is not a price of `compensation_mid`. `graph/eval/graph-mag-patterns.json:1926,1977`
reports the same +7.03664% for `m1eaad7c229` and `m45cc72fc5c` (g4 and
g8, observed −32.785% and +7.860%). `graph/patterns/graph-core-uso1-split.json:compensation`
always has GSUC=0, including when the measured row used GSUC=1.
`graph/patterns/graph-core-streamk-ws.json:trigger` also omits the
measured queue grid and parts. And `main`'s `sg` includes the priced
rows, not just the rank-only ones.

[H] `graph/edits/codex-review-3-catalog.json` predeclares an exact
action check. Replay the two archived edits, holding each stated
constant vector fixed. Separate the structural proposal, handoff guard
and bitwise evidence. This is a diagnostic on existing observations,
not a new forecast competition or a way to pick an alternative kernel.

## Round 18 — the exact split comparison loses to zero

[R] Reproduce `7aa00d40333`'s check (from `polymorphic-tensile/`):

```sh
tools/codex_review_support.py 4c85216db80
OPENBLAS_NUM_THREADS=1 tools/codex_review_mag_catalog.py 4c85216db80
```

`matched,check` bind actual trigger and compensation rows, including
coalescing and explicit queue grid and parts. Use the full phase-1
calibration and then replace just the triple, no base-time anchors.
`proposals` uses copies of the patterns **without** their outcomes.
The primary price for each comparison is the latency ratio, not a
subtraction of percentages or a positive recovery in pp.

* Of 102 scored representatives **86 match**, both constant sets.
  All 12 split representatives are g=2; *none* was measured here. In
  `graph/eval/graph-mag-patterns.json:1889–1902` the apparent gain
  .304516 vs .309949 zero reverses: .340749 phase 1, .338109 ID.
  `m45cc72fc5c` ID +40.67905% vs clamp, not +7.03664%; observed
  +7.860%. The runtime flag is not a separately priced mechanism.
* All four `ws_QA` triggers name **queue** with explicit parameters,
  not the default static assignment (`tools/graph_core.py:1248–1252`).
  Three numbers happen to agree. `mac7af7e2ed` S/Q changes 0 →
  +.79697% vs +.197% observed. Exact phase 1 .007147 vs .006319
  originally, zero .008675. Memory-only ID .011483 on two. The camping
  triple does not affect stream costs; a catalogue-wide memory filter
  is not the historical scorer's term-specific gate.
* `graph/patterns/graph-core-streamk-enable.json:measured_recovery[0]`
  has **37** valid `sk_sk3` observations vs incumbent, `trigger_mid=null`
  by construction. `graph_mag_patterns.py:main` drops all 37 because
  null is not a MID (`graph/eval/graph-mag-patterns.json:453–463`).
  Use the compensation row's **base** cell, empty trigger, reference
  level 0%: phase 1 .053246 vs .058080 zero. No substitute solution.
* Column sign agreement **on rank-only rows** is 15/24; priced 31/33;
  46/57 combines them. `sg` uses |observed|>1 pp, not measured floors.
  `tools/codex_review_support.py:paired` flags 18 column pairs without
  solution labels, three layout pairs with failed nulls, 39 pairs with
  partial strict support. Distinguish archive from qualified evidence.
  Substitutions stay unpriced (20). The seven E1 checks and three cap
  pins are shape `unknown`. A structural proposal is not a host match,
  and a column-only rewire is not a both-axes USO proof.

## Round 19 — independent uncertainty check and comparison guard

[R] `tools/codex_review_mag_score.py 4c85216db80 --uncertainty` checks
the explicitly post-hoc diagnostics of `notes/graph-mag.md:§2.5`.
Resample the 208 problems with replacement 2,000 times (first-seen
ledger order, NumPy `default_rng(20261216)`, paired errors, linear
percentiles). 95% interval of anchored minus zero median loss:
−.009715 to +.001412 on rows and −.002674 to +.002913 on problems.
Both include zero. Close to, not exact reproductions of, the endpoints
in the note; specify the RNG, ordering and percentile rule. The declared
post-hoc diagnostic (ID removal only, phase-1 LOCO anchored elsewhere)
reproduces .023927, ρ .565765, problem .022689. It is **not** a frozen
result and cannot rescue the rank criterion. This resampling describes
the stored panel, not the uncertainty of a refit or a new architecture.

[R] `tools/codex_review_mag_guard.py 4c85216db80 --comparison 11e61e57534`
executes `tools/graph_mag_compare.py:load` against temporary copies.
The 349 controls match before and after. A changed roster, wrong key
or changed local frozen price is rejected. Changing **one** of the
peer's identified/prior/interval prices in the scored table, or the
phase-1 LOCO anchored price locally, changes the loaded inputs without
refusal. Pin `graph/codex-2/scored.csv` SHA `e14e4cfbadd5f8f6…` and
`graph/eval/predictions.csv` SHA `820e795e63e94183…`; require equality
of identified price and the roster field. Again these are synthetic
faults, not discrepancies at the recorded revisions (R16).

## Round 20 — window metadata is not measured residency

[V] `../projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:2500`
prints `sizeMapping.CUOccupancy`. Under that component,
`tensilelite/KernelWriterAssembly.py:393–410,3098–3105` computes the
resource-limited maximum per RDNA WGP. `4c85216db80:tools/graph_mag_id.py:graph_cell`
changes two graph inputs: the resident window to 32 × this metadata and
the WGM to the probe value. `tools/graph_core.py:1681–1694` already says
neither is measured concurrency. Call this a **metadata proxy comparison**
in `notes/graph-mag.md:§2.2`, not a test against the real resident set.

[R] `tools/codex_review_mag_id.py 4c85216db80` (`blind`): on 55/92 the
configuration is WGM 8 and occupancy 2, identical to the 64-workgroup
proxy. Six have WGM 1 and occupancy 2. Calibrated prices change on
25/92 (7 memory, 14 transition, 4 compute); largest .775668 pp on
`id-f16-1536x16x8960`. Priors change on two compute rows only. **None**
exceeds its measured floor; no isolating either input's causal effect.

[V/R] `c13154f902b:tools/codex_graph2_compare.py:peer_revision` adds
freeze rediscovery on history rewrite; `peer_files` still checks digests.
R16 replay on this tip is unchanged. `graph/codex-2/peer-rows.csv:55,59`
and `graph/measurements.csv:448,455` confirm the reported skinny-stream
discrepancies. The held-out stream fold has no fitted stream coefficients
(`graph/eval/graph-mag-predictions.json:LOCO:streamk+ws`); all four
service priors are zero (`tools/graph_core.py:166–180`).

[H] `graph/edits/codex-review-3-serial.json` freezes a stronger question
than the prior miss: could **any** of the allowed signed service values
cover each anchored direct contrast at its source guard, without changing
the nominal critical path? Invert the graph envelope, no solver, search,
choice of constants or timing. Do not apply the incumbent denominator to S/Q.

## Round 21 — scalar re-anchoring cannot fix every path

[R/D] `OPENBLAS_NUM_THREADS=1 tools/codex_review_serial.py 4c85216db80`
checks `3b80faa31d9`'s anchored envelope. `bounds,interval,audit` bind
the original signed parameter box and verify all 57 frozen direct prices.
With base T µs, W = max(.05T, T − t_fixed) and floor F, the variable part
is `max((r−1)W, F−W)`. Two lines: extrema at endpoints or at W=F/r;
the serial terms are affine with nonnegative multipliers. Respect the
inert-path overrides and −99% clamp. Do not include the four S/Q ratios.

| Direct | Rows | Outside for all t_fixed alone | Outside for full signed box |
|---|---:|---:|---:|
| gfx942 g=1 | 21 | 10 | 1 |
| gfx942 g>1 | 11 | 6 | 3 |
| gfx950 g=1 | 15 | 7 | 0 |
| gfx950 g>1 | 10 | 2 | 2 |

[D] Even allowing **different** constants per contrast, the box misses
`graph/measurements.csv:428,436,448,454,482,483` beyond their source
guards (six rows on five problems). At :448 (g65>I64) T=10.572, so
W≥1.572. Even with a −2 µs fixed and −1 µs single-segment offset,
`100*((8+2/3−1)*1.572−3)/10.572` = +85.6224% minimum vs +4.21% with
36.63 pp guard. At :436 even **g=1** has maximum −15.0136% vs +32.46%
with 1.01 pp guard. In contrast, :455 is individually feasible. The
test falsifies a universal scalar repair of this **path**, not Stream-K
as a feature. It does not establish which components issued, the new
service constants, or performance on a different architecture.

## Round 22 — same split actions, different question

[V/R] `c13154f902b:sessions/codex-graph-2/STATUS.md:Next` precedes
`36d0b0833e1:graph/codex-2/recovery.csv:2–13`. The diagnostic follows
the archive scores and R18. Reproduce from `polymorphic-tensile/`:

```sh
OPENBLAS_NUM_THREADS=1 tools/codex_review_common2.py 4c85216db80 36d0b0833e1 --recovery
```

[R] `option,roster,recovery` check all 12 splits and their four **own**
clamps on matched strict repeats. For each service vector, subtract the
two predicted log ratios to the incumbent. Compare to (a) the ratio
derived from the rounded canonical deltas, or (b) the geometric mean
of the two within-repeat `*_mean_pct` ratios to `uso1_mean_pct` in
`bench/gfx1201/results/uso_col_optb_ab_summary_gfx1201.csv:2–3,7–8`
and `uso_col_optb4c_ab_summary_gfx1201.csv:2,5,6,8`. All rows and six
reported medians match `graph/edits/codex-graph-2-transfer.json:recovery_pattern`.
Do **not** divide different graph-mag LOCO folds.

| Recovery loss | Zero | Service prior | Service ID |
|---|---:|---:|---:|
| Canonical, rows | .309949 | .372202 | .347590 |
| Within-repeat, rows | .309894 | .372008 | .347647 |
| Canonical, two problem votes | .307232 | .413660 | .325484 |
| Within-repeat, two problem votes | .307200 | .413610 | .325497 |

[D] Both service vectors overprice all 12 recoveries; ID beats zero on
only three, for either reduction. The small ID error vs incumbent in R16
does **not** carry over to the decision to add a split after clamping.
This confirms the service branch's correction, not new measurements.

## Round 23 — R14 closed by the unrounded supplement

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_mag_id.py 46a7d98a2c9 --supplement`.
`supplement` binds `graph/eval/graph-mag-lopo-supplement.json` SHA-256
`17c998f421fa5978…` to the original constants hash. No optimizer call.
Across 67 folds × two windows, all left-out cell sets, training counts,
training objectives at the saved triples, bound flags, 184 held-out and
184 in-sample predictions match, including all published rounded values
and summaries (overall, band, token, dtype). Every fold has I0 at the
upper bound. Primary compute minimum gap .00002417571 pp; unrounded ρ
.214286, rounded .131739. The original reported rank is **correct**.

[R/D] Primary mean loss within each problem, median across problems:
.019946 vs .018191 zero, gap +.00175550; median of paired differences
−.00021311. Different estimands; neither makes the row advantage
robust. `46a7d98a2c9:notes/graph-mag.md:§§1.9–2.4` clarifies R5, R11,
R12, R14, R15. Two qualifications remain: §2.2 still describes
metadata as measured occupancy (R20), and 198 macro-only matches are
**not** established same kernels. A small local sensitivity to 1% of I0
at the bound does not rule out effects of larger changes (R11).

[V/R] The service `f01735171eb:graph/edits/codex-graph-2-transfer.json:stream_counterexample`
agrees with R10 and R21. `graph/codex-2/peer-rows.csv:47` maps
`m29b8705b87` to `dispatch.csv:7`. For either count scenario the
nonlaunch ratio `36.88593286/36.54713962` gives a +.9270% maximum at
zero dispatch; any positive dispatch reduces it. Even without a split
conversion, neither frozen path accounts for +32.46% ±1.01 pp.

## Round 24 — content and ancestry, separate from wall time

[V/R] `tools/codex_review_pub3.py 46a7d98a2c9 6891f2fc2c8`: `chain`
requires one addition and **no subsequent edit** per listed blob, including
temporary edits, one commit per group, and strict ancestry between groups
since `d41ad64c59a`. Five historical ledger/price paths (`ARCHIVE`) show
no changes. SHA-256 of sorted lines `blob_sha256  path` with newline:

| Branch | Milestones | Files | Manifest prefix |
|---|---:|---:|---|
| graph-mag | 8 | 14 | `bc38a4689a4ad44a` |
| codex-graph-2 | 10 | 18 | `37c615736909f065` |

[V] The groups in `MAGNITUDE,SERVICE` enforce R5/R12/R13/R16 order.
Notably the service ID vector and remote trace share one commit; **the
prior**, not that vector, preceded the trace. Similarly the blinded ID
score, cells and triple share a commit; **the 432 prices** preceded it.
The two archives already existed. No way to prove non-access across
branches from the topology. `before,introduced,chain` reject
equal, unrelated and reversed histories, missing supplements (tip
`4c85216db80`), a mutable `tools/graph_mag_id.py`, and a wrong digest.
`introduced` now locates the containing commits for R14–18 and R22–23,
keeping content checks even if post-spec commit IDs are rewritten. The
manifest **does not** assert that commentary, evolving diagnostics or
the erroneous R17 catalogue must remain unchanged.

[V] `git log -p --format= 6b6fb711d5e..TIP` additions against the R1
checker: one hit as in R4 for graph-mag, zero for service and this
review. Zero in the three tip diffs. No prohibited compute command in
these patches. `tools/codex_graph2_device/service.sh:6–10,18–39`
checks scheduler allocation when present, card type and idleness, not
machine provenance. `graph/codex-2/service.txt:1–5` is evidence of a
service probe, not independent proof of its location. No remote run here.
`6891f2fc2c8:sessions/codex-graph-2/STATUS.md:Blockers` reports stop for
inherited history only. `46a7d98a2c9:tools/graph_mag_design.py:BASE_REF`
still names `6b6fb711d5e`; if that object disappears, use the matching
pre-spec CSV tree and retain the full `MANIFEST_SHA` test.

## Round 25 — comparison checks in the service direction

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_service.py 6891f2fc2c8 --strict --peer 46a7d98a2c9`.
`comparison` tests the service branch's `tools/codex_graph2_compare.py:peer_revision,peer_files,read_peer,comparisons`.
With the old ID made unavailable to the reader, Git rediscovery finds
the same unique freeze as R24. All 893 original controls match before
and after changing one temporary input at a time. Even appending just a
newline is rejected for each of the five primary blobs, three tools,
ledger, constants and service roster (11/11). R7 also stays closed
(18/18). This is **not** a retest of the opposite reader in R19.

## Round 26 — preregister a phase-2 cap check

[H] `graph/edits/codex-review-3-cap.json` extends the phase-1 ordering
test of `notes/graph-core.md:§8.1` to the two frozen ID cap-fold vectors.
Do not refit, sweep, mix vectors or multiply independent improvements.
Reconstruct E1 and COL increments on all seven active cells, the two
different archived reductions and their tolerances. Test the shared
reuse edge by a nonnegative polynomial inequality on the two K8192
pins. `handoff/col-band-cap.md:34–42` explicitly disallows claiming
that its separate panels are a paired F/C experiment.

## Round 27 — improving the camping triple does not rescue cap pricing

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_cap2.py 46a7d98a2c9`
replays `989e3bfb236`'s test. `observations,assess` check each of the
ten pins' two × nine summaries of 15 rounds and reproduce the two
reductions and the guards within .002 pp from rounded run data
(`data/uso_col_parity_inproc_{runs,summary,intervals}_gfx1201.csv`,
`tools/codex_review_inproc.py:reduce_runs`). Seven changed words, not
ten active edits. Cost is E1/OFF and recovery is E1/COL, with the
**cap fold** on both arms (`graph/eval/graph-mag-predictions.json:88–150`).
Both vectors price E1/OFF at zero to saved precision: 4/7 within the
recorded floor. But E1/COL: **0/7** either using the 9×9 cross-median
or the nine matching repeat IDs (not paired in time). One price is
inside the matched order-statistic interval. Three eight-bit contrasts
have exactly the same reuse polynomial and non-reuse cost before and
after, hence no incremental prediction at any coefficient.

[D] For each arm set `P(k)=1+(rho/rho0)^4(1+k*reuse_excess)^4`.
At fixed other terms the gate/q ratio of E1/COL latency factors is
`exp(other_gate−other_q) × (P_gate,E1 P_q,COL / (P_gate,COL P_q,E1))^.25`.
The polynomial ratio is a weighted mean of the coefficient ratios
with nonnegative weights for every k≥0 (`polynomial,product,certificate`).
On both vectors this gives **≥.99991219**, whereas the most favorable
matched endpoints including rounding give **≤.98496966**
(`data/uso_col_parity_inproc_intervals_gfx1201.csv:8–9`, gate high
−8.059%, q low −6.655%). ID predicts +.05036%, +.05915%; matched
medians −9.583%, −5.419% (`graph/measurements.csv:1016–1020` for
the corresponding arm labels). This falsifies a shared scalar repair
on the fixed path, not a new reuse mechanism, hardware or USO claim.

## Round 28 — lock the positive control for reader retests

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_mag_raw.py 46a7d98a2c9 --compare --regenerate`.
`audit` now enforces both R8/R12 ordered archive digests; `regenerate`
also copies all 624 reviewed v2 input files (timing, probe, stderr for
208 processes) into isolation, no discarded or A1 data. Running just
the target's `tools/graph_mag_id.py:cmd_cells,cmd_score_frozen` there
recreates **both** committed outputs byte-for-byte (cells `cd8db317…`,
blind summary `b0dcde2a…`). `--first` on `f827f3b0c6a` still matches.
This protects against false rejections or silent changes during fixes;
it does not close the independent negative controls in R6/R8/R13.

## Round 29 — specify an archive sensitivity before calculating it

[H] The support counts in R15–18 leave a question about the pooled
margin. Keep the published scores. Split all 893 and the common
historical indexed 330 on presence/absence of the **core** floor
(`tools/codex_review_corev3.py:FLOOR,prepare`). Within the former
also report the subset marked trainable, explicitly pinned to a numeric
solution, with no partial `x strict of y` flag
(`tools/codex_review_support.py:partial`). Apply the same rule to both
panels, same labels for every arm. This is a diagnostic on metadata, not
a certification of complete records or a new primary metric. The screen
is in `graph/edits/codex-review-3-admission.json:archive_sensitivity`.

## Round 30 — check the loss and the floor separately

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_common2.py 46a7d98a2c9 6891f2fc2c8 --support`
implements `aeada366c0d` (`sensitivity`), without changing a forecast.
Below: row median absolute log error. Gated = anchored, zero on abstain.
The last columns count hits at one **core** floor, not at a universal
margin. Dashes denote no common service panel or no recorded core floor.

| Panel | Rows/problems | Zero | Anchored | Gated | Service ID | Hits zero : anchored : gated : service ID |
|---|---:|---:|---:|---:|---:|---:|
| Core floor | 559/87 | .024556 | .022000 | .021458 | — | 187 : 174 : 180 : — |
| Core no floor | 334/151 | .026174 | .024682 | .025479 | — | — |
| Core screen | 362/77 | .018174 | .017985 | .016892 | — | 119 : 105 : 113 : — |
| Indexed floor | 296/77 | .018860 | .018164 | .016810 | .018661 | 90 : 77 : 83 : 90 |
| Indexed no floor | 34/16 | .054058 | .052115 | .052111 | .028317 | — |
| Indexed screen | 284/77 | .018238 | .017957 | .016621 | .017923 | 87 : 74 : 80 : 86 |

[D] The 34 common observations without a core floor are all removal.
On the other 296, the R16 service-vs-anchored row order reverses.
On the 284 it reverses again by only .000034. That last step removes
12 stream-family rows: `tools/codex_review_common2.py:pair` accepts
symbolic WS cell identifiers, while this screen requires numerical
solution labels. They have separate slot evidence, not necessarily
poorer evidence. The screen is not a reliability ranking. On that
screen by problem: .029664 anchored, .030432 gated, .033260 service
ID **and** zero. None improves on zero's floor-hit count. Historical
window or source tolerances need not measure pure timing variance.

## Round 31 — trace the fitting inputs without fitting

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_mag_score.py 46a7d98a2c9 --routing`.
`routing` runs the **original** `tools/graph_mag_eval.py:cmd_run,fit_pinned`
in isolation. At `graph_core_eval.py:purge` it replaces the current
held family's working outcome and noise with NaN; incumbent time and
output-only CSV fields remain intact. The optimizer is intercepted,
**not run**. Check the exact test, purge and trainable IDs in order,
the pinned triple and the standardized residual vector at the stored
coefficients for both requested starts, returning those same coefficients.
All 18 fold arms, 11,180 train-row × arm occurrences match. The complete
forecast CSV and fold metadata reproduce. This tests routing, **not**
the origin or optimality of the constants or blindness to raw data.

[V] `tools/graph_mag_design.py:WEIGHTS,DESIGN` fixes shape, type and
token strata, not a per-cell kernel menu. The two starts of `fit_pinned`
minimize an aggregate model loss; they are not two candidate solutions
run on a GPU. The service branch's `tools/codex_graph2_freeze.py:population,forecasts`
passes geometry, fixed action, services and parts to the price function,
not the archived delta. The independent price replays R10/R12/R15 found
no need for selection, extra performance labels or retuning. These are
checks of the published paths, not proof of unrecorded activity.

## Round 32 — positive suite and remaining negative controls

[R] All 18 commands in the replay guide completed on `2e2b091cb37`.
Ruff and `git diff --check 6b6fb711d5e..2e2b091cb37` passed. Each of the
six JSON records has unique keys, a distinct ID, declared edit nodes,
predicted and measured diagnostic results and no claimed latency change.
At `46a7d98a2c9` the four modes of `tools/codex_review_mag_guard.py`
without `--strict` reproduced R6 (21/30 admitted), R8 (5/6 direct, 2/6
design), R13 (17/18 ID, 0/10 original sidecar, 6/10 replaced sidecar)
and R19 (4/7) respectively. Do not confuse a successful **diagnostic**
with closing those faults. R1 history count still five, all inherited.

## Round 33 — split review protocol and immediate corrections

[V] At `960f6e755f4`, `notes/graph-mag.md:479` says no probe timing,
but `bench/gfx1201/graph_mag_split.sh:92-115` requests timed iterations
for HEUR, ARGS and VERIFY. The first 1792 probe header predates the
commit and contains `us` columns (`probe_sp-f16-1792x128x12800.txt:1,13,78`).
Distinguish **before adaptive timing** from **before any timing**. This
is not evidence of selection or of reading the values. `cmd_freeze` in
`tools/graph_mag_split.py` only checks for `time_` files. Its anchored
rule references `score`, absent from `main` there. Specify across-repeat
base mean, MAD convention, aggregation, ties and cliff handling explicitly.
Also, `notes/graph-mag.md:390,436` uses .0579 on 16 rows including clamps,
not the 12-split .044944 (R16). The 6144 N comparison changes the pin,
tile **and** DU; the two rows share (M,K). LOPO is not leave-one-weight-out
(`notes/graph-mag.md:459-469`).

[H] `graph/edits/codex-review-3-split.json`: remove only the DRAM-priced
term on the gated cells. Ten split cells should change and only five
doublings should get a **larger** gap. The largest observed step need not
move there. A miss rejects at most the particular hard gate or universal
cliff rule, not every tier or g dependence (`notes/graph-mag.md:543-547`).

[D] Before reading any split timing values: count finite positive probe
`us` fields only; bind set, reservations, SHA inputs, chronology, compiled
index↔UID, launch bytes, arguments, grids, reduction, verification and
terminal status. Challenge reader with isolated mutations. Replay all 112
structure prices/terms. Once complete, reduce every adaptive call from raw,
including cv and null failures. Compare all eight arms against zero and
each other by published primary rules, plus matched changes on gate-active
splits only. Report paired doubling gaps and the recorded cliff tests,
without tuning a threshold. Check any subsequent LOPO and 12-row pricing
against their own pre-score commits. No use of probe times for scoring.
Separately re-run R6/R8/R13/R19 and byte regeneration after `2fb3dad5a67`.

## Round 34 — hardened readers and probe chronology

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_mag_guard.py 2fb3dad5a67 --strict`
on original then damaged copies: **closed** R6 default 0/30 admitted, R8
`--amendments` 0/6 at each of two entry points, R13 `--aggregates` 0/18
ledger and 0/10 predictions both with and without replacing the sidecar.
R19 `--comparison 6891f2fc2c8` still admits 4/7 including both service
prices. `tools/codex_review_mag_raw.py REV --compare --regenerate` passes
at both `2fb3dad5a67` and `46a7d98a2c9`. `regenerate` now supplies the
Git working directory for `tools/graph_mag_design.py:_git`; the new
`verified_amendments` actually reads the pinned history. Both output
digests unchanged. These tests concern the original ID set, not §5.

[R] At `960f6e755f4`, seven terminal `split/probe_sp-*.txt` files, SHA256
of binary SHA256s in filename order
`014b6e6a8e5d8b67080bb60c32decf74adcd9f7f0679fadf117ae6c6f05f47d2`.
Read `ts=` on line 1: 13:10:32–13:12:21 PST Dec 16 vs committer time
13:14:56. In each `==` block, zip `[0]:` fields to the next CSV row,
count finite positive `us`: 7 HEUR, 35 ARGS and 35 VERIFY. Thus 77
timing outputs accessible, not merely a possibility. No inference about
use. **My** `84bb8edaeb7` is a review protocol before inspecting values,
not an acquisition freeze. Only the peer's commit can qualify as such.

## Round 35 — what the split freeze predicts

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_tier3.py 7d228fe86a7 6891f2fc2c8`:
`archive,reservations` bind all six input hashes and the separate driver,
the original ID inputs, pre-spec 185-file manifest, explicit dimensions,
and all three service artifacts. No prior problem or weight collision,
even checking the other operand. Seven new problems, six new (M,K), **all
seven pins already present** in the ID probes, including 10434 four times.
This is not a new-kernel test. `tools/graph_mag_split.py:reserved,cmd_design`
by themselves take any nonempty union of BINDs from moving refs and print
rather than verify the manifest. That is a reproducibility risk, not a
collision in this set.

[R] `profile,price` apply USO and the requested split to the original
graph, not via the split wrapper. All **112** structure prices, sparse
term maps and base estimates match the frozen JSON. With 640,000 bytes/µs
and `reduce_eff=1` the largest relative cut vs E0 is 17.159116% in
structure time. R33 counts exact: 10 smaller, 5 larger and 6 unchanged
adjacent log increments. The 9216 problem's first crossing is invisible
to this model comparison. `graph/constants-v2.json:generated_by,constants`
is the **in-sample** anchored calibration, also used as the non-triple
background in `tools/graph_mag_split.py:constants`. The new problems are
out of sample; the old 12 require a separate training-overlap audit.

[V] `7d228fe86a7:tools/graph_mag_split.py:643-656` uses a geometric mean
across base repeats and `expm1(median(log ratio))`, then takes the maximum
of 100 × **log** MAD and a null in **percent**. For four repeats the former
median is a geometric, not arithmetic, midpoint. `notes/graph-mag.md:5.4`
says median and MAD **of deltas**. `cmd_cells` counts only arm cv's, not
base or null. `cmd_score` reports `by_arm`, not §5.5's per-problem view,
and collapses duplicate retained IDs without checking the cell input.
S1 is explicitly an acquisition-time amendment, not a pre-launch freeze.

[D] Replay both S1 and primary, both conventions (published log aggregation
and literal percent; R33 anchor sensitivity separately), both anchored
constant sets and all slot cv's. Test the score reader on isolated duplicate,
missing, mismatched and nonfinite ledger rows. For any later 12-row
forecast trace **all** fitted constants back to their training support,
not just the three new coefficients. No fit or tuning here.

## Round 36 — split acquisition and the time being measured

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_tierraw.py 7d228fe86a7 --times`:
`identities,packet,result` checked release hashes and the inverse compiled
UID map, full launch bytes, names, shapes, grids, post workspace pointers
and strict verification rows. 35 main and 21 post packets, 35 checks,
77 probe listings. The four indices map to 10434 `0uR2wNKAtUGk`, 10435
`0uR2wNKB2exK`, 10472 `0uR2wNK975T9`, 10514 `0uR2wNK5z22U`. Every split
solution name has the matching custom GSU suffix. The 10514 stored GSU
is −1, launched as 1 unsplit. No test of uniform rows/columns: strict
compares the first D against a CPU reference, **not** the timed launches
or bitwise equivalence (`0fa366b43fb:projects/hipblaslt/clients/bench/README.md:95,134-157`).

[R] `timings,parse_time,sample`: all 28 adaptive headers **after** the
13:14:56 freeze (13:15:10–13:23:36 PST). S1 `7d228fe86a7` at 13:18:06
falls during rep 1. Neither timestamps nor Git prove private read order.
Combined SHA256 as R34, `time_sp-*`:
`c5ad92c55445cc5411fd6d015ee4bfdb38b553147af095a0ed3a22411ec8f91e`.
27 successful frames, 1 terminal failure: `time_sp-f16-9216x128x12800_rep2.txt:95-97`
slot 5 s8 RC/EXIT 139. No attribution of cause. Quarantine the entire
problem; **no** onset-2 observation remains. All 329 available result
rows match UID, index, solution names, split, problem, adaptive settings,
sample arithmetic and median/throughput units. Of 288 in the six complete
problems, 276 converged, five stable, seven noisy; 12 cv > .20 (four
base, three uso1, two s2, one s4, two s8). No slot deletion.

[V] All report `use_gpu_timer=0`: **synchronized wall time** per iteration
of a batch, not isolated event time (`0fa366b43fb:projects/hipblaslt/clients/common/include/testing_matmul.hpp:8017-8021`,
`benchmark_hooks.hpp:31-33`, `projects/hipblaslt/library/src/benchmark/hipblaslt_benchmark/benchmark_timing.hpp:151-183,390-409`).
`bench/gfx1201/graph_mag_split.sh:84-90,117-126` assigns USO, but the
adaptive result does not print it. Base vs uso1 is **driver/marker**
evidence, not independently decoded from each timed launch. The same
limitation applies to the `nA,nB` controls. R34 regeneration passed again
after extracting `tools/codex_review_mag_raw.py:deployment` for reuse.

## Round 37 — the split background is not held out

[V] `7cb4ffc7f0e:tools/graph_mag_split.py:471-477,909-945,971-981`
uses phase-1 in-sample predictions in model choice, and the in-sample
background with an ID triple for the new fit and old-menu prices.
In `tools/graph_core_eval.py:69-78,90-93,259-277` family lists **enable
coefficients**; they do not subset the residuals per coefficient. All
12 `graph/measurements.csv:case=option_b` are valid and free of null
failure tags, six per problem. `graph/constants-v2.json:120-149` lists
option_b in `kappa_reuse.identification.families`, though not in
`informed_by_families`. Thus even replacing the split triple and camping
triple does not remove a path from test labels. `5f3004ab67b:graph/eval/graph-mag-predictions.json:folds[LOCO:option_b]`
already has a purged anchored background (785 trainable; 58 same-problem
purges). Use that or fixed priors **throughout** an independent check;
do not overwrite the frozen experiment. LOPO after choosing E0/E1 on
the whole split set is conditional on that choice, not nested validation.
Publish the fold coefficients as well as the predictions to audit it.

[V] §5.4 S2, committed `7cb4ffc7f0e` at 13:22:41 PST, is **during** rep 3,
after the first three headers (13:21:58, 13:22:16, 13:22:30) but before
the affected 9216 header (13:23:19); see `time_sp-*_rep3.txt:1` in R36.
`tools/graph_mag_split.py:630-637,653-661` accepts even a two-line
`RC 1`/`EXIT 1` as a crash, without checking the invocation. Restrict
that sensitivity to the exact archived failure, not arbitrary nonzero
exit pairs. I did not inspect system logs or infer a cause from exit 139.

[H] Predeclared in `graph/edits/codex-review-3-split.json:predicted_delta.background_sensitivity`:
substitute **only** the already published LOCO reuse coefficient, holding
the ID and split terms fixed. Report its analytic price movement, not a
new corrected score. Also replay S2 in isolation: use 9216 repeats 0, 1
and 3 only for that sensitivity, never to repair the primary or fit.

## Round 38 — the leakage path has nonzero leverage

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_tier3.py 7cb4ffc7f0e 6891f2fc2c8`,
`background`: R37's coefficient contrast raises predicted edited/base
time on **all 12** rows. +1.450913% relative on six llama-down rows,
+1.456352% on six qwen-down. Evaluate `log1p((r*(1+k*excess))^4)/4`
edited minus base, then new minus old; the normalizer cancels. This
matches the actual log-price difference. Neither reduction nor launch
terms enter this contrast (`tools/graph_core.py:1752-1756,1770-1795`).
No substitution in the peer's files or reinterpretation as a clean score.
The effect is not a causal estimate of including the 12 labels: other
rows were purged and the camping triple was constrained in the LOCO fold.

## Round 39 — negative controls for the second acquisition

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_tierfaults.py 7cb4ffc7f0e`:
`faults,challenge` on isolated copies of 1792 probe/rep0. Intact controls
pass before and after. The peer accepts 34/39 probe mutations and 21/31
time mutations; the independent reader refuses all 70. Examples:

- [R] Change only `--Solution UID` to `0u1`, remove it or add a second
  one. Both entry points accept all three. Also accepted: `b_type=bf16_r`,
  `beta=1` or `use_gpu_timer=1` (`tools/graph_mag_split.py:result_row`).
- [R] ARGS s2: set `internalArgs` to `02 00 20 01 (18874370)`, reverse
  launch order, change the workspace pointer or change post geometry
  from 224 groups to one while multiplying out. VERIFY s2: `atol=failed`,
  `norm_error=1` or `splitK=8`. Each passes alone (`parse_dump,parse_probe`).
- [R] SLOT 2: `samples=0`, `us=1` below `min_us` or `rel_iqr=nan` passes
  `parse_time`. S2 `crashed_call` accepts 4/5 damaged frames, including
  a bare `RC 00`/`EXIT 00` pair. This is not evidence of real corruption.

[D] Bind the exact archived input digests **in addition to** checking
semantics at read time. The time-only fields already allow checking
batch × samples, reported median vs throughput, status vs relative SE
and the declared budget; see `tools/codex_review_tierraw.py:sample`.
Use `--strict` on the negative controls as a regression check.

## Round 40 — the hard gate misses its criterion

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_tierscore.py 6a80d3a64f0 --detail`.
All 35 raw hashes in `data/graph_mag_split_raw_manifest.txt` agree.
Independent ledger, 12 price series including the median anchor, Spearman,
by-arm and per-problem scores and matched increments agree with running
`cmd_cells,cmd_score` on isolated copies, **not** yet a check of published
scores. Five reductions; all entries below are split-only anchored median
absolute log errors. S1 uses slot medians, S2 adds only the three intact
9216 repeats, L uses the old log center and scatter, not the old anchor.

| Reduction | Problems / splits / gate-active | Zero | Phase 1 E0 / E1 | ID E0 / E1 | H-tier / H-g8 hits |
|---|---|---:|---:|---:|---:|
| Primary | 5 / 15 / 9 | .279849 | .164553 / .164553 | .123990 / .123990 | 2 / 4 |
| S1 | 6 / 18 / 10 | .253435 | .155746 / .165334 | .110525 / .145429 | 2 / 5 |
| S2 | 6 / 18 / 9 | .257628 | .155470 / .155470 | .129671 / .129671 | 2 / 5 |
| S1 + S2 | 7 / 21 / 10 | .227031 | .148297 / .163195 | .095148 / .125901 | 2 / 6 |
| L | 5 / 15 / 9 | .279873 | .164589 / .164589 | .123999 / .123999 | 2 / 4 |

[R] On nine changed primary splits ID E0/E1 .325936/.272634 **both lose**
to .235407 zero. On all splits by problem .055437/.066799 vs .165746.
On 6144x128 the median absolute null 3.0347% fails the 3% cutoff; S1's
2.1633% passes. S1 therefore changes the population, not just the slot
statistic. Median primary floor 1.9047 pp; median sample SD across four
repeats 5.8735 pp (all 20 cells). Changing percent to log scatter moves
a floor by up to 4.2612 pp. No tie on any matched cliff. At fixed pin
10434 both K cases peak at 8 rather than 4, absolute increment ratio
1.8479; the only primary 6144 case peaks at 2. No unconfounded N test.

[V] `6a80d3a64f0:notes/graph-mag.md:5.3-5.7` corrects R33–35 and S3
clarifies timing reduction **after acquisition**. `tools/graph_mag_split.py:base_vectors`
now starts from priors and purged vectors and `cmd_fit` groups by weight.
But `base_vectors` still calls `constants()` to check the triple (reads
the file, not the offending reuse coefficient). More importantly,
`cmd_fit` still takes `choose_model(a.score)` from §5.5, whose decision
inputs include the in-sample background. A purged fit **conditional** on
that decision does not by itself certify an independent model choice.

[H] Next test: the one purged LOCO vector in `choice_check`, not another
fit. Also separate the R39 direct reader from end-to-end admission:
challenge rehashed ledger, manifest, option sidecars, score routing and
the proposed held-out joins. Check the actual published blobs once present.

## Round 41 — publication and purged choice sensitivity

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_tierscore.py 07645f67d7e --published`:
`publication,compare_blobs` verified 12 immutable ledgers/sidecars/score
files in one commit after the raw manifest. Primary, S1, S2, L match
independently, including all **1,056** prices (88 retained cell occurrences
× 12) and every aggregate in R40. S1 + S2 was my check, not a published
peer panel. The 9216 failure stays excluded from the primary. The two
6144 arms of the N comparison never enter that primary together.

[R] Under `c578d91ba38`'s single fixed `choice_check` the purged anchored
LOCO vector plus prior split defaults yields **.218425/.218425** E0/E1
on the same 15 primary splits, Spearman .13929/.34286. This replicates
the no-strict-win decision without feeding the old labels to that check.
It doesn't erase the R40 dependency in the published choice rule.

[D] Next independently check the two `07645f67d7e:graph/graph-mag-split-constants.json`
objectives at their published values, nominal Jacobian information,
held-weight routing and loss with no optimizer invocation. Check all 24
prices under `graph/edits/graph-mag-split-heldout-frozen.json` before
testing the 12-row joins and zero/rank/per-problem scores. Also check
the same-incumbent recovery comparison against the USO clamp, not just
split cost against on. R16's control and roster remain fixed.

## Round 42 — what the new fit identifies

[R] `OPENBLAS_NUM_THREADS=1 tools/codex_review_tierfit.py 07645f67d7e --routing`:
all 24 prices in `graph/eval/graph-mag-split-heldout.csv` reproduce
using the respective purged vector plus only the three split terms, as
do the 14 recorded sensitivity traces. `freeze_at` binds the forecasts,
sidecar, code, coefficients, original 12 IDs and S3 primary. The exact
costs at the published vectors are 82.843428 anchored and 83.098971
structure. For features `(g-1, 1/T, 2W/(640000 T))`, coefficients `x`
and standardized residual `r`, use derivatives `f/(1+fx)` divided by
the residual scale, then weight each Jacobian row by `(1+r²)^(-3/4)`
for soft-L1. `evidence` reproduces the nominal local uncertainties
without numerical differentiation. Both launch terms are at the lower
bound, SEs 5.73 and 6.11 µs. Cost/reduction absolute correlations
.90222/.90691. A narrow SE **relative to a wide box** is not a resolved
launch penalty.

[R] The two stored leave-one-weight-out score reductions each give
.170487 vs .279849 zero on 15 splits. `routing` exercises the original
`tools/graph_mag_split.py:cmd_fit,fit_split` with optimizer interception:
two full and ten held-weight designs, 150 training residuals per start.
Both starts receive the expected rows and residuals at the stored **full**
vector. The optimizer never runs. No claimed replication of unpublished
fold vectors. The held-out menus were already historical at forecast time.

[H] `recovery_bound` in the review split record: because the three explicit
penalties are nonnegative, deleting them gives a pointwise lower bound
for either tier rule at the frozen purged background. Compare it to the
largest matched split/uso1 ratio over complete repeats times one plus
the largest absolute null, and separately to R41's two chosen vector
prices and historical clamp contrasts. A **retrospective** structural
check motivated by R40, not independent confirmation on unseen labels.

## Round 43 — Stream-K protocol and choice of controls

[V] `e62129940a2:notes/graph-mag-sk.md:9-14,115-130,227` says the probe
recorded no time. But `bench/remote/fe2_run.py:844-846,911-913,947-960`
runs `-i 1 -j 0`, writes discovery, launch summary and validation stdout
to the cell log **before** checking `--no-time`. Distinguish the dedicated
six-block ABBA phase from the benchmark's timed probe iterations.

[V] `tools/graph_mag_sk.py:cmd_heldout_freeze` emits `meas_pct` and
`noise_pct`; it does read labels, even if not used for pricing. More
importantly `k=dict(k1, **cst["constants"])` carries the all-row
`graph/constants-v2.json:305-321` **fitted** ws_probe_us=.45073905.
`tools/graph_core_eval.py:239-246,259-277` uses it on the stealing paths
and trains on the same historical rows. For the 36-row comparison show
a fixed-prior sensitivity and the pure SK panel separately; the mixed
panel with the fitted probe is not fully held out. Do not revise the
original protocol or prices. §1.8.5 tests a frozen sign, not every
possible constant. `check_disjoint` also skips parse/read errors in
its supplemental working-tree scan; recheck the actual pinned inputs.

[H] Before inspecting any new Stream-K timings: `graph/edits/codex-review-3-sk.json`
gives the exact row envelope under the declared signed bounds, including
the two floors, and a no-fit sensitivity at the **existing** queue prior.
Verify both axis orders and other branch menus, implementation vs design,
probe times **count only**, validation skips, UID↔index, GSU and path,
coverage and chronology. Check local copies only, no remote connection.
Recompute all available ABBA contrasts, null, retention, ID objectives,
fold/stratum scores and held-out joins when published. Distinguish
incompatible structure from wrong sign at a point; never tune a constant.

## Round 44 — launch probes are not a blind timing archive

[R] `tools/codex_review_skprobe3.py e62129940a2` verifies the frozen
five code/data inputs, descriptors and metadata, and hashes the 30
copied `probe1/logs/cell*.log` files as in `tools/codex_review_tierraw.py:receipt`
(sorted names, SHA256 of concatenated binary digests; root in the SK
record). The probe `timing.csv` is header-only. But **152 positive us
fields** are present: 50 discovery, 60 summary and 42 validation. These
are printed rows, not 152 independent timings. Ten discovery calls list
index 28 twice identically. `bench/remote/fe2_run.py:844-879,911-960`
binds names, not speeds. No evidence of using those times to select a
kernel; cannot certify they were unread. No ABBA data used here.

[R] Against `data/graph_mag_sk_idset_gfx942.csv:101-130` (cell IDs), the
index pairs for source cells 8/11/14/19/26 are 8:9, 24:25, 40:41, 44:45,
28:29. All ten UIDs distinct, consistent across sizes and strict calls;
`data/feature_enable_p3_measured_gfx942.csv` arm sk3 matches both names
and **edit** UID. This is not an independent inverse lookup in the
compiled library. Correct `notes/graph-mag-sk.md:§1.3`: **21** validations
per arm and **9**, not 12, size skips (105,108–110,114–115,118–120).
These agree exactly with M×N×K > 3e10. Every skipped shape has another
validated shape of its kernel and stratum. This is not a validation on
the skipped shape. No bitwise implication even for the strict passes.

[H] At `c6ff583f449`, repeat R39, test the new raw and score bindings
and reconstruct LOWO from the newly published coefficient vectors. Also
continue the R43 SK replay and R41–42 recovery tests as declared.

## Round 45 — frozen Stream-K design vs the graph

[R] `tools/codex_review_skdesign3.py e62129940a2 6891f2fc2c8` verifies
all 30 source mappings, resolved GSU=1 (`tools/feature_enable.py:auto_gsu`),
graph transitions, path variables and **240** prices (30 × two vectors
× structure plus three illustrative anchors), including the R43 bounds.
Source 8/11 are Equality; 14/19/26 GridBased
(`data/feature_enable_p3_cells_gfx942.csv:cell`). Ratios include the
single fixup; all tier labels MALL. No claim these are the new top-1s.

[R] `history` checks 185 pinned CSVs plus all 12 later CSVs at the
freeze parent `e9a9944fe9b`, reproducing 1,936 symmetric problems and
571 operand pairs. The 192-file count in `notes/graph-mag-sk.md:§1.2`
fits `6a80d3a64f0`, not that parent. The recorded `model_commit_parent`
is `07645f67d7e`; the intervening commit changes neither CSVs nor SK
inputs. Even adding the service `graph/codex-2/{measure,gate,service}.txt:BIND`
facts (1,940/575) there is no collision on either axis. Internal
operand sharing: 103:104, 108:109, 109:110, 112:116. LOPO is not a
weight- or kernel-disjoint test. `tools/graph_mag_sk.py:DESIGN,cmd_design`
stores chosen sizes and verifies eligibility, not the search order
that made them first eligible. No tuning evidence in the code checked.

[D] **The W formula is conditional.** `tools/graph_core.py:streamk_structure,streamk_from_structure`
sets `whole=False` for eight W cells (S2w), despite no interior cuts.
Equal paths do **not** cancel t_fixed when the tier floor binds. The
published 0.5× phase-1 example for cell 102 gives +30.417949% at
18.888178 µs, not the overhead-only +2.459062%. Four priors and five
phase-1 W examples at 0.5× depart from that simplification. Report
active floors and Jacobian rank at the actual anchors; do not change the
frozen prices. The S panel also mixes four parallel(DP) and three tree
reductions (`data/graph_mag_sk_idset_gfx942.csv:probe_reduction`).

[H] Additional diagnostic predeclared in the SK record. Compare the
`j*ceil(T*I/G)` fixup-count approximation and coarse `segs` against
the static first-remainder mapping, preserving all prices as controls.
`../projects/hipblaslt/tensilelite/src/StreamK.cpp:computeParallelReductionSplit`
overloads skTiles with the factor in parallel mode. Otherwise use
`../projects/hipblaslt/tensilelite/tensilelite/Components/StreamK.py:skKGranularity,skAssignItersGlobal`
under unit granularity and default USO off, adding full tiles for the
DP suffix. Conditions, not disassembly of the measured binary. Rewire
only the segment and boundary counts in the two specified edges, not
the constant vector. No SK validation timing contrasts inspected yet.

## Round 46 — direct reader fixed; the choice still trusts the caller

[R] `tools/codex_review_tierfaults.py 5fc2b5c7090 --strict`: R39 **closed**,
0/39 probe, 0/31 time and 0/5 S2 admitted. In `c6ff583f449` only the
S2 count had changed. `--pipeline` also checks byte regeneration of
all four 28-cell panels, original E0 route and the published held-out
report. They pass. `--pipeline --strict` should fail until the following
10/22 temporary-copy faults are closed. No real file mutation, optimizer
or device call, and no evidence that the recorded results were changed.

| `tools/graph_mag_split.py` at `5fc2b5c7090` | Reproduction and fix |
|---|---|
| `load_cells` | Admits incorrect manifest hash, cells path, and string `"false"` on the S2 receipt (truthy). Compare both full bindings and enforce enum/boolean types. Direct missing/duplicate/changed cells are refused even with new receipts. |
| `check_manifest,cells_table` | Change `VERIFY s2` atol to `failed` and regenerate manifest: original cells accepted. Change a time and refresh manifest, ledger and receipt: new cells accepted. Pin manifest `5293b8ecda9c3055…` outside the chain. Raw-only substitutions fail. |
| `cmd_fit,choose_model` | A real S2 table reaches the primary fit with the primary score. Or keep the original primary cells, set both E1 anchored split median errors to zero in **only** the score, and observe E1 at the intercepted `fit_record`. Regenerate or pin primary score `graph/eval/graph-mag-split-score.json`, enforce primary options before selecting. |
| `cmd_heldout_score` | Change first anchored price from +33.878433 to 0, append a conflicting duplicate, or change its M to 4097: all refused alone but accepted with refreshed `.sha256` and edit. Pin edit `7b57c5a3a4178531…` externally, validate raw row count, unique mids and exact problem before building a dict. Apply the same binding in `cmd_composite`. |

[D] A regenerated local receipt is not an immutable publication. These
are different risks from changing the score **alone**. For historical
reproduction use the original Git objects; the externally bound controls
in `tools/codex_review_tierfit.py:freeze_at` require the original freeze.

## Round 47 — correct split aggregate, six wrong published prices

[R] `tools/codex_review_tierback.py f08bcb6f74a --diagnose` requires the
exact six historical errors. Omit `--diagnose` for a fail-closed reader.
`graph/eval/graph-mag-split-heldout-score.json:by_row` mislabels these
second `optb_b4` occurrences. All numbers in percent, printed → frozen:

| mid | split anchored | §2 anchored | phase-1 LOCO anchored |
|---|---:|---:|---:|
| m2fd9e8d811 | 33.878433 → 33.848604 | 24.876649 → 24.792210 | 40.939386 → 40.844086 |
| m8ad848399a | 22.606035 → 22.581771 | 12.768723 → 12.698726 | 13.357545 → 13.287182 |

[V] `e9a9944fe9b:tools/graph_mag_split.py:1233-1266` builds the correct
aggregate lists by mid but emits the **first** price matching edit_id and
problem. `graph/measurements.csv` has distinct anchors per experiment:
242.8015 vs 244.2055 µs and 267.165 vs 268.878 µs. Join by unique **mid**,
not even by `(problem, solution, edit)`; all 12 pins are 10613. Regenerate
the report only, not the freeze. Recompute summary from the emitted table
as an invariant. Its wrong anchored prices give ranks .866219, .704243,
.725370; the **reported aggregates are correct** at .861172, .699482,
.720572 respectively. Row and problem medians also reproduce for all
six arms and zero. All six get all 12 **cost** signs (all slowdowns).

[R] `independent_folds` reproduces all ten published objectives and 30
held-out prices from `c6ff583f449:graph/eval/graph-mag-split-lowo-folds.json`,
and both purged choice summaries. LOWO ranks .303571 and .285714. The
old-menu freeze `07645f67d7e` precedes `e9a9944fe9b`. Median anchored
error .161059 vs §2 .241754 and zero .357113; by problem .136368 vs
.220582 and .396752. `graph/eval/graph-mag-split-composite.json` matches
all reported fields. Post hoc replacing those 12 **worsens** pooled row
error .023268 → .023411; rank .543204 still misses .551626. By problem
.022758 still loses to .022456. This does not score recovery vs clamp.

[R] R19 closed: `tools/codex_review_mag_guard.py f08bcb6f74a --comparison 6891f2fc2c8 --strict`
detects all seven faults and preserves the unmodified join.

## Round 48 — the split penalties cannot express the observed recovery

[R] `tools/codex_review_tierrecovery.py 17423e34fef 6891f2fc2c8 --detail`
tests the R42 prediction. `tools/graph_core.py:log_cost` adds three
nonnegative split penalties to the log cost, zero at g=1. At fixed
background, subtracting all three gives the minimum feasible ratio to
the same-pin USO clamp for both E0 and E1. Compare to **the largest**
per-repeat split/clamp ratio times `(1+max|nB/nA−1|)`, not the smaller
median floor. This is an observed sensitivity, not a confidence band.

| 1792×128×12800 G | minimum ratio | primary point | matched median | expanded max | S1 expanded max |
|---:|---:|---:|---:|---:|---:|
| 2 | 1.000245 | 1.076939 | .784621 | .914030 | .898176 |
| 4 | .986764 | 1.196906 | .694496 | .959350 | .872269 |
| 8 | .986784 | 1.479241 | .721583 | .960286 | .879617 |

[R] These are the only three lower-bound violations among 15 primary
and the same three among 18 S1 splits (`data/graph_mag_split_cells*_gfx1201.csv`,
`tools/codex_review_tierscore.py:ledger`). The fitted point predicts
no gains against the clamp on either panel; each has four measured.

[R] Historical split prices match the R47 **mid** join. Reprice the
corresponding `optb_run_uso1` on the same `LOCO:option_b` background,
same split coefficients and same anchor, not an unrelated removal fold.
Match `6891f2fc2c8:graph/codex-2/recovery.csv:2-13` to its strict repeat
citations and `graph/measurements.csv` (729 source index, 10613 graph
pin; crosswalk R16). **All six g4 gains** violate the lower bound even
after this null allowance: minimum across them .987699, largest expanded
observation .932940. The model predicts no gains, 6/12 signs right.
Median absolute recovery log error anchored .345494 vs zero .309949,
by problem .408809 vs .307232; structure .344830 vs .309949. Using
geometric means of within-repeat ratios: anchored .345645 vs .309894.

[D] The R47 cost improvement does not identify **recovery**. Changing
only the three split penalties, even per row, is insufficient on this
background. This is retrospective, not a new LOCO fit, and a gain vs
the clamp is not parity vs on. `17423e34fef:notes/graph-mag.md:§2`
also clarifies macro-only overlap, occupancy metadata and bootstrap order.

## Round 49 — ABBA archive and limits of an accepted-slot echo

[R] `tools/codex_review_sktime3.py e62129940a2` uses the local `time1`
copy, not yet a tracked table at `17423e34fef`. Meta, timing and the
30-log root digests are in the SK record. Six blocks per cell alternate
inc/sk3/sk3/inc and sk3/inc/inc/sk3. All 720 `us` fields are finite,
positive, uniquely positioned and identical to their log echoes with
the **expected** index and UID. Iterations 38–2000, consistent within
cell. Summary, identity, common args and problem match `probe1`;
timing-run verification skipped by design. No missing blocks. Local log
mtimes 13:46:33–41 PST follow the 13:35:52 freeze, but these date the
copies, not the first benchmark or any private observation.

[V] `bench/remote/fe2_run.py:969-1004` checks individual process output
and writes **only the accepted-slot line** on success. Thus the CSV and
log agree, not two independent listings. No independent decoding of
each timed launch, warmup, timer, GPU reservation or host from those
echoes. `tools/graph_mag_sk.py:cmd_cells` takes provenance as an argument.
The runner hash and probe binding are verified, not wrapper execution.

[R] No incumbent A/A failures. Of 30 retained, 15 use the minimum 1%
floor. Median latency deltas W −.7296%, P +2.80385%, C +4.2167%, S
−34.9304% (medians of the rounded cell ratios of means). **Edit** nulls
121=6.6928%, 130=5.8628% exceed 5%, not a reason to revise the declared
mask. The R43 sign/envelope replay will add a labelled sensitivity at
max(both nulls, 1%). No new measurements.

[H] Test `cmd_cells` and `load_cells` with temporary single- and
paired-copy changes to slot identity, ordering, repeat coverage, logs,
metadata, summary/launch flags, verification, stale digests and ledger.
Require rejection before fitting. Compare to the unmutated controls.

## Round 50 — steering and viewer protocol

[V] Acknowledged the December 16 steering labelled 13:58 PST. The base
replacement `6b6fb711d5e` → `faae7cef967` changes only five lines in
the three specs. `5343069f177` is merged into `83c929fb84d` and differs
from `6891f2fc2c8` only in these specs. No session-side history rewrite;
the orchestrator owns the final replay. No viewer ref on this fetch.

[H] `graph/edits/codex-review-3-viewer.json` freezes the projection
invariant before inspecting any viewer. Against the eventual published
tree, extract the document payload, bind the source graph, compare
node/edge and edit identities, independently replay the Python algebra
and check the display path, sign, units, refusal/abstention and controls.
Inspect static resources, CSS, script code, decoded attributes and
embedded data for external URLs or runtime fetching. Challenge with
synthetic omitted/changed prices and offline violations on temporary
copies. Do not execute uninspected code or request resources. Treat
schema fallback, stale generated output and missing provenance separately.

[R] `tools/codex_review_sktime3.py 9a3303156a0 --published` matches
all 630 published fields. `9a3303156a0:notes/graph-mag-sk.md:28,99,149,153,258,293`
addresses R43–45 wording and predeclares a queue-prior control. The
113-row forecast `b0eff0eb0c6` is now published, before a score on this
fetch. Still test R43, R45 and R49 as declared.

## Round 51 — six correct skinny signs, seven unattainable magnitudes

[R] `tools/codex_review_skbounds3.py ff05ee23631 --detail` evaluates
R43's analytic envelope and verifies the extrema by substitution into
the anchored equation at the endpoints and the clamped floor crossing.
Bounds from `tools/graph_core_eval.py:BOUNDS`; fixed frozen paths and
incumbent medians. Every row may have its **own** constants. The upper
bound is the slowest SK delta still allowed, not a fitted forecast.

| cell | slowest % | measured % | outside by pp | max(both nulls, 1%) |
|---|---:|---:|---:|---:|
| 124 | −19.839 | +2.093 | 21.931 | 1.846 |
| 125 | −46.506 | −11.081 | 35.425 | 1.577 |
| 126 | −59.160 | −34.930 | 24.230 | 3.579 |
| 127 | −78.800 | −65.749 | 13.051 | 2.678 |
| 128 | −36.535 | −33.564 | 2.970 | 1.455 |
| 129 | −60.721 | −45.087 | 15.634 | 1.767 |
| 130 | −89.133 | −87.999 | 1.134 | 5.863 |

[R] All seven miss after **one declared floor** (1 pp); six after
R49's two-null sensitivity. Correct phase-1 signs on 6/6 resolved by
`notes/graph-mag-sk.md:§1.8.5`. 124 is inside **3** pp, not the 2.3
printed in `9a3303156a0:notes/graph-mag-sk.md:§2.3`. Outside either
floor on P: 114–118 and 120; none on W or C. Frozen anchored phase-1
median log error WPC .045496 vs .029945 zero; S .646024 vs .429713.
ID point S .650244. This is a stronger, conditional magnitude failure,
not a sign or statistical test, and it needs no parameter search.

[R] R45 boundary diagnostic `corrected`: at default static first-extra
mapping, the max-iteration path is unchanged on all 30. Exact interior
cuts or maximum touched tiles differ for **all ten P** and three S.
Example 113: 150 not 268 cuts. 111: two not three segments. Parallel
126: 266/1 instead of 299/2. At measured anchors changing only those
counts moves the frozen prior by ≤.021739 pp and phase 1 by ≤.726961
pp, **none** beyond floor. The same contrast at the later ID vector
exceeds floor only on 111 (1.559520 pp). Not transferable to other
anchors: phase 1 moves by up to 22.261853 pp on the illustrative inputs.
Counting cuts correctly is not the missing large penalty on S.

## Round 52 — split fixes accepted; Stream-K evidence still mutable

[R] `tools/codex_review_tierfaults.py 939aa02960f --pipeline --strict`
now rejects **97/97**. `tools/codex_review_tierback.py 939aa02960f`
passes without `--diagnose`. R46–47 closed. The report changes only
the six expected values; original forecasts and aggregates are intact.

[R] `tools/codex_review_skfaults3.py 939aa02960f --strict` fails as
expected. Use without `--strict` to inventory substitutions. All 67
raw hashes checked. On temporary copies the original table regenerates
byte-identically and the original scoreboard reproduces before and after
the tests. No optimizer, no changes to the real archive, no evidence
of an actual substitution. `tools/graph_mag_sk.py` at this revision:

- `check_manifest,cmd_cells,read_run,contrast`: 0/28 admitted with
  original manifest, **19/28** if also refreshed. Admit a changed
  probe validity, wrong time index in CSV + echo, repeated position,
  non-ABBA order, fallback and failure indicators. Pin `72df02bc5029ec96…`
  **outside** this chain. Check exact slot index, order, iterations,
  status, launch and validation. See `tools/codex_review_sktime3.py:slots`.
- `load_cells`: **13/13** changes admitted with no manifest change:
  missing UID, wrong edit UID, 0 slots, label, anchor, floor, null,
  stratum, provenance, failed reason, retention, duplicate or missing
  cell. Require `bd0719a2d1cfe51e…` and a full schema/roster, or regenerate
  from pinned inputs before training. A structural match on a subset of
  columns does not validate outcomes.
- `cmd_score`: **6/11** admitted. Altering only phase-1's price passes.
  Pin `graph/eval/predictions.csv` (`820e795e63e94183…`). With refreshed
  sidecar and freeze JSON, changed price, outcome, shape, missing or
  duplicate row pass too. Pin `230e3ae3ab5cda48…` and check the joins.
  Do not rewrite the original forecasts or rerun acquisition.

## Round 53 — Stream-K objective and the boundary parameter

[R] `tools/codex_review_skfit3.py 7681cdafd90 --routing` verifies the
`9a3303156a0:graph/graph-mag-sk-constants.json` primary objective
77.993098, all 23 LOPO vectors, costs and forecasts against the exact
22-row complements, plus `graph/eval/graph-mag-sk-lopo-folds.json`.
`routing` intercepts both solver calls on each of 26 designs including
the two secondary designs. All 1,144 standardized residuals at the
published vectors agree. Substituting those fixed vectors reproduces
the whole fit JSON. The solver never runs. This verifies the supplied
points and training masks, not global optimality or independent measurement.

[R] Pooled median absolute log error .022666 vs .029945 zero. W
.008934 vs .007323, P .110188 vs .069610, C .020012 vs .041302.
Only the three C cells win by stratum. Both phase-1 and ID primary
points have zero active floors on the actual 23 anchors; the conditional
R45 caveat still applies elsewhere. `tools/graph_mag_sk.py:jac,ident_report`
uses the forward difference of the scaled **unweighted** residual at
step .001, even at the upper bound. That is the declared local Fisher
diagnostic, not robust curvature. For affine pre-log prices its exact
column is `log1p(.001*dT/T)/(.001*scale)`. This reproduces rank 3,
condition 363.452 and SEs 1.765/.285/.180 µs. Only ten P rows move
t_fixed. As a sensitivity, use the analytic derivative multiplied by
`(1+r²)^(-3/4)` at the same point (soft-L1 Gauss–Newton, not a new
fit). Corresponding SEs 30.576/.332/.224 µs. Neither calculation gives
sampling uncertainty or identifies an optimum beyond the 9 µs bound.

## Round 54 — Stream-K held-out scores and control provenance

[R] `tools/codex_review_skback3.py 7681cdafd90` verifies the unique
publications `9a3303156a0` fit → `b0eff0eb0c6` freeze → `ff05ee23631`
score. Against `graph/measurements.csv` and the pinned Python graph,
`tools/codex_review_corev3.py:prepare,replay` reconstructs the 113 IDs,
including the base-A anchor for composed S/Q, label and pure/stealing
split. All 565 prices, all 22 matched summaries (including correlations)
and comparator digests agree. All 61 shared older graph-mag prices agree
with their phase-1 LOCO controls. No graph-mag extrapolation to the 52
excluded rows. This is historical replay; labels are in the forecast file.

| panel | n / problems | anchored / queue prior / zero, rows | same, equal problem votes |
|---|---:|---:|---:|
| gfx942 | 36 / 24 | .036073 / .039720 / .041603 | .058857 / .058857 / .047976 |
| gfx942 pure | 28 / 24 | .058857 / .058857 / .047976 | .058857 / .058857 / .047976 |
| gfx950 | 25 / 10 | .061042 / .061042 / .095492 | .027450 / .027450 / .076997 |
| pooled | 61 / 34 | .051850 / .046349 / .065630 | .052331 / .052836 / .058336 |
| phase 3 | 52 / 13 | .028243 / .032534 / .026144 | .058837 / .058837 / .056852 |
| phase 3 pure | 26 / 13 | .081218 / .081218 / .075978 | .061419 / .061419 / .056852 |

[D] R43 queue prior changes exactly 8/36, 0/25 and 26/52 prices, in
both modes. No pure SK shift, all incremental S/Q prices become zero.
The mixed gfx942 row win survives but **not** the problem vote, and the
pure rows lose both. Criterion 4 is triggered. No deployment implication.

[V] `9963a3679ea:graph/edits/codex-graph-viz-projection.json` declares
an exact Python receipt, with the independent graph projection distinct.
Only protocol and status have landed. No HTML verdict yet. [H] Before
code lands, test a local external-reference detector against synthetic
URL/markup encodings and check which graph API and recorded deltas are
interchangeable; exercise the viewer's exact scope once available.

## Round 55 — controls for the Python → document projection

[R] `tools/codex_review_vizcases.py 9963a3679ea` compares the Python
graph API to the historical evaluator on 1,026 recorded cells at the
same phase-1 vector, including excluded rows as *test cases*, not
observations for training. All 843 camp and 136 direct stream paths
agree. Two display traps, not findings against unpublished code:

- `tools/graph_core.py:predict` returns 0 on 20 KRing cases with an
  explicit **unpriced** path. Do not show that as estimated parity.
- All 27 S/Q increments differ between `tools/graph_core.py:_sk_transition`
  (anchored on the measured queue cost Q) and
  `tools/graph_core_eval.py:prepare,predict_row` (both arms composed
  from incumbent A). Example `graph/measurements.csv:mdb59259d62`,
  Q=17.799 µs → +2.532384% vs A=13.595 µs → +4.103672%. Structural
  prices agree. Both computations are legitimate; distinguish the
  references and do not attach the evaluator's error to the other price.

[R] `tools/codex_review_offline3.py --self-test` accepts six inline
controls and rejects 26 nonlocal, active-loader or malformed fixtures.
Scans decoded markup, script strings, JSON and CSS. It never opens a
resource and does not print raw addresses. A static pass cannot rule
out arbitrary JS reconstruction. [H] On the generated file also inspect
source and, where feasible, exercise it with CPU-only local rendering,
network disabled and all requests outside the document blocked.

## Round 56 — one publication check for all three acquisitions

[R] `tools/codex_review_pub3.py 7681cdafd90 5343069f177 --extended`
checks 66 immutable blobs at 27 milestones by Git ancestry, unique
addition, co-publication and SHA-256 inventories. The 34 new pins
cover the two additional designs, probes where published, archive
manifests, cells, constants, predictions, sidecars and scores. No change
to the five historical ledgers in `tools/codex_review_pub3.py:ARCHIVE`.
Separately, the split score in R47 is pinned in **both** forms: added
at `e9a9944fe9b`, corrected once at `939aa02960f` after the stream score.
This is the only mutable path in the checked publication set. A change
of parent IDs need not change the manifests, which bind paths and bytes.
The check cannot establish the time of private reads or launches.

[H] Run the extension commands together at those exact pins and retain
the original historical reproductions. On the viewer branch compare
the Python compensation and pattern offers to the actual recorded edit
and control. In particular test whether an offer is merely a structural
proposal, measured on another case, or supported for this case. Do not
infer validation, dispatchability or bitwise behavior from a matching ID.

## Round 57 — catalogue /2 corrects R17–18

[R] All 39 CPU commands in the R32 and R56 guides completed at
`43c8fe86e17`, including R52 in diagnostic mode. The diagnostic still
reports 19/28, 13/13 and 6/11 admitted at `7681cdafd90`. These are
negative controls, not observed faults in the accepted archive.

[R] `tools/codex_review_catalog2.py e3851753abc` reconstructs the
159 contrasts and their summaries in `graph/eval/graph-mag-patterns.json`
from the pre-study ledger, patterns and pinned constants. Trigger and
compensation prices are differenced in log time, then converted to a
latency ratio. Separately, request each pattern on the *measured* trigger
with all stored outcomes stripped. In both vectors 127/139 final actions
agree, including 37 incumbent-relative Stream-K edits and 4 S/Q edits.
The remaining 12 are generic g=2 proposals, now explicitly separated
from the measured splits. No substitution price on 20 pairs. R18's
18 unpinned, 39 partial and three failed-null flags reproduce; categories
overlap, 94/139 have none of the three. This screen is not validation.
The seven E1 shapes and three cap pins retain unknown guard matches.

[R] The column sign counts now use the actual pattern floors and split
priced 31/33 from rank-only 12/23. Restricting to 33 qualified column
pairs gives phase 1 .0952 vs .0374 zero. The 12 exact ID split scores
still lose .338109 vs .309949 zero. [V] One wording correction in
`e3851753abc:notes/graph-mag.md:472`: the old +7.04% was **not** on
all 12. `4c85216db80:graph/eval/graph-mag-patterns.json` at
`patterns.graph-core-uso1-split.pairs[].mag_pred_vs_trigger_pct` has six
+7.036640% and six +8.361984%. All 12 do have the same g=2 **edit**.

[H] Next check the new `graph-mag-split-recovery-bound.json` in both
arms against R48 terms, including the prior vector, zero, signs and
correlations. Test temporary catalogue/recovery substitutions (duplicate,
omitted or changed pair, guard, floor, calibration or wrong contrast)
separately from correct published arithmetic. No new fit or timings.

## Round 58 — bound confirmed, two more unbound reader paths

[R] `tools/codex_review_tierrecovery.py e3851753abc 5343069f177 --published`
matches `graph/eval/graph-mag-split-recovery-bound.json` on all 72
predictions (12 historical splits × 2 arms × 3 settings), joins,
floor flags, signs, residuals and ranks. Archived recovery vs clamp,
not cost vs on. Anchored / structure median absolute log errors:
section 2 .245310 / .250106, section 5.6 .345494 / .344830,
penalty-free .305212 / .305212, zero .309949. **All six g4 gains**
are unreachable in both arms. Their incompatibility also survives the
more permissive R48 repeat envelope. No new measurements.

[R] `tools/codex_review_catfaults.py e3851753abc` tests one temporary
input substitution at a time. Both unmodified reports regenerate
byte-for-byte before and after; no evidence of archive corruption.
`--strict` requires zero admissions. The counts include a reordered
pair assignment, ignored metadata and a custom calibration, **not**
eight and five independent scoring errors.

- `tools/graph_mag_patterns.py:main,bind,score_pattern` admits 8/13
  (7 change the emitted bytes). Removing a pair, replacing one with
  a duplicate at fixed count, or changing the split pattern schema
  still publishes a report. In the last case the whole pattern vanishes
  via `tools/graph_core.py:load_patterns`. A changed cap guard or either
  changed calibration also publishes. If custom vectors are intentional,
  distinguish exploratory output from a reproduction of the default.
- `tools/graph_mag_split.py:clamp_pairs,cmd_recovery_bound` admits 5/10
  (3 change the bytes). In particular a duplicate in place of another
  pair preserves the 12 count and **floor_pct=99** on one g4 pair
  changes resolution and reachability. A modified observation file and
  modified split fit both correctly fail.

[D] For a replay of this study, bind the full expected roster and
parent group, not just valid individual rows. Verify unique MID pairs,
solution, problem and maximum row floor. Alternatively pin the ten
`graph/patterns/graph-core-*.json` inputs (SHA-256 of sorted
`<sha256>  <relative path>\n` entries: `76f2b8d23c094412…`, split
alone `54d204d317868544…`), `graph/constants-v2.json` (`dc3b469b4916b78e…`)
and the ID vector (`bc4df1a6c453af09…`) for published runs. Preserve
the historical R17/R18 results and original frozen prices.

[H] For the viewer, contrast *same problem* support with actual
same-action evidence from R57. Check whether a generic proposal inherits
measured support for a different solution or action. The graph can return
contextual evidence legitimately; the error would be to label it a
validation of that proposal, not to display it as context.

## Round 59 — contextual support is not a validation join

[V] `9963a3679ea:tools/graph_core.py:_measured_support,pattern_lookup`
explicitly returns same-problem MIDs (arch, M, N, K, batch) separately
from ranking. [R] `tools/codex_review_vizcases.py 9963a3679ea --support`
uses the 139 admissible pattern pairs of R57 as query seeds. Collapse
duplicates of (pattern, trigger MID); for an incumbent-relative edit
use the compensation MID instead. Pass actual trigger edits, canonical
graph, phase-1 vector and no anchor. This is a display control, not a
selection experiment or a claim about an unpublished implementation.

- The 131 queries return 379 contextual links (counting occurrences).
  Require nonblank matching solution labels, equal graph input cells and
  equal trigger and compensation `final_action`. By first failure: 102
  lack a label on at least one side, 112 have another label or input
  cell, 24 a different final action; 141 pass this structural screen.
- 22/131 have context but no such match. All four split triggers return
  six links each to other actions; e.g. `mb9cf8a5a84` g=2 vs g=4/8/16
  evidence. None of the four is proposable. The other 18 are unlabelled
  column cases (e.g. `mfe30050953`). They include **17/88** queries
  marked proposable. Even a structural match is not proof of the actual
  UID, guard, noise gate or bitwise result. Keep the contextual label.

[H] At `aae2185ad19`, `tools/graph_mag_split.py:split_set_bound`
adds the primary-cell floor check and equal-problem summaries. Replay
the 30 new entries from R36 repetitions, account for stored precision,
check the six new summaries and re-run R58 controls on temporary copies.

## Round 60 — R48 at the published cell floor

[R] `tools/codex_review_tierrecovery.py aae2185ad19 5343069f177 --published`
checks all 30 primary-cell entries in `graph/eval/graph-mag-split-recovery-bound.json`
from the four matched repeats per retained problem, using the R40
ledger's four-decimal times and floor. R48 removes the three nonnegative
terms analytically; the target evaluates the zero-penalty vector. All
bounds and all maximum repeat ratios match. Unrounded times give the same
classification. In both arms the only misses are all three splits of
1792×128×12800. The six equal-problem summaries for historical recovery
also agree. The anchored .345494 vs .309949 by row becomes .408809 vs
.307232 by problem. This does not measure parity with stagger on.

[R] The earlier `e3851753abc` panel still passes. At `aae2185ad19`
`tools/codex_review_catfaults.py` regenerates both updated reports
byte-identically. R58 controls unchanged (8/13 and 5/10 admitted).

[H] Before loading a viewer, check an offline CPU browser harness on
locally generated controls. Require file-open, inline script execution,
interactive updates, no secondary requests, script errors, unexpected
navigation or popup. Challenge a missing relative resource created only
at runtime and a thrown error. Keep the static scanner as a prerequisite;
no request to an external resource, no unreviewed JS. An executed trace
is coverage on the exercised paths only, not a universal proof.

## Round 61 — offline renderer controls and the scope of a bound

[R] `tools/codex_review_browser3.py --self-test` (local Chromium,
Playwright) passed the inline interaction, intercepted and blocked a
missing relative resource created on click, and caught a thrown error.
`exercise` opens a temporary local file after the R55 static check, with
GPU disabled, service workers blocked, offline context and a request
allow-list for the main document only. The first scratch path was not
visible to this browser. Use `~/pt-data/codex-review-3/` where present,
or set `TMPDIR` to a browser-visible scratch directory. For a reviewed
file, pass `FILE --sha256 DIGEST`; this binds the file, **not** trust
in arbitrary JS. No viewer HTML on `9963a3679ea` yet.

[V/D] `39354bd9e2d:notes/graph-mag.md:1089–1093,1126–1129` reads more
broadly than the certificates. R27 uses historical **cap LOCO** rows
with the ID triple, not cap actions in the new identification menu. R48
rules out improving the six g4 recoveries and three 1792 splits by
nonnegative split penalties on one background. It does not, by itself,
exclude fitting a positive step at g=2 or g=8. R51 tests the specified
stream box, not any imaginable constant or graph edit.

[H] `graph/edits/codex-review-3-split.json:predicted_delta.split_shape`
predeclares a stronger E0 shape test on just the five R60 problems. Let
P be split/clamp divided by the non-penalty price on the same pin.
For g=2,4,8, P is a product of two increasing affine terms and a scale.
It is convex, but its square root is concave. Test both inequalities
on central values, then permit *any* matched repeat widened by each
arm's floor on its original vs-base scale. At g=2, separately compare
pin 10514 with each other pin: the common workgroup factor cancels,
and a ratio of nonnegative affine terms lies between 1 and its slope
ratio. These necessary conditions do not fit a coefficient. Failure to
exclude does not establish joint feasibility. Post hoc, no new timing.

## Round 62 — first published viewer: exact receipts, mutable history

[R] `tools/codex_review_viz3.py 22603511ba5 --menus` builds the peer
generator from a temporary Git archive, not an existing local page.
18,388,894 bytes, SHA-256 `1f7219f318df9b3b47126d200953ae7ba0bfc801769a2c86c6a8cbfc74e8b2d4`
on two builds. `parse,bind` verify the script against its three source
files and CSP digest, the evaluator and 32 input hashes, both graphs,
all 15 patterns and the constants. No static offline flags. V1 edge IDs
are derived; `tools/graph_viz/generate.py:read_codex` changes one prose
label, not a numeric field. The source hash is for the original bytes.

[R] `receipts,impact,replay_menu` reconstruct base cells from the ledger,
reapply the base edit, invoke `tools/graph_core.py:predict` with explicit
time anchors and the merged graph and compare the **entire** result.
60 edits; all 1,026 recorded cases plus the synthetic removal match.
1,006 full numeric outputs (including flagged rows), 20 partial KRing
abstentions, one synthetic refusal. Same propagation sets. Replaying
`compensate,pattern_lookup` matches all 2,092 menus, 13,046 ranked,
1,772 excluded and 3,975 pattern records after documented field removal.
All 16,110 non-null savings have sign and units
`100*(trigger_pct−option_pct)/(100+trigger_pct)`.

[V] `tools/graph_viz/replay.py:offers,export_cases` obtain these prices
in Python. `details.js:pct,metric,editPanel,recoveryMenu,heldOut` format
and select, distinguishing Q, historical A, unpriced paths and
same-problem evidence. No JS pricing or external resource loader found.

[R] **Different path:** `replay.py:evidence` checks historical identities
but trusts the price. In a temporary snapshot set only
`graph/edits/graph-core-retro-su-removal.json` first action's first
`predictions[0].pred_anchored_pct` (`mf202b41990`) from 11.010509 to
999.125. Generate normally: the page now carries 999.125 and a bogus
949.979 pp historical error. This did not affect the live Python price.
Bind LOCO rows and folds against a trusted snapshot, or check the
predictions, constants and metrics against separately bound inputs.
Self-reported input hashes alone are not an integrity check. No evidence
of an incorrect forecast on the unchanged tree from this substitution.

[H] Check all held-out records, flags, grids and summaries against the
pre-study archive. Add temporary schema, missing forecast, duplicate,
price, role, evidence and URL controls. Exercise both graphs, filters,
edit display, patterns, links, abstentions and matched errors in the
offline renderer. The R61 E0 test remains queued.

## Round 63 — isolate the viewer's historical admission path

[R] `tools/codex_review_vizfaults.py a9d56feeaaf` refuses all tested
unknown schemas, duplicate nodes and edges, dangling edges, missing
predictions, duplicate edit records and a price inconsistent with its P3
freeze. `tools/graph_viz/generate.py:render` refuses three literal
external controls. A closing-script payload round-trips as inert JSON.
No mutated page is opened. Positive preflight before and after.

**11/30** temporary changes reach `export_cases` (`--strict` fails).
The preflight probe stops there, before live replay; the R62 anchored
price is also verified via full HTML generation on this revision.

- `tools/graph_viz/replay.py:evidence,p3_scores`: changed LOCO price,
  absent structure price, duplicate fold, changed fold error, changed
  P3 validation or launch grid, changed split recovery or floor.
- `graph/measurements.csv:mf202b41990`: wrong solution, anchor or noise
  separately. These substitutions are in temporary copies only.

[D] For the shipped snapshot a sufficient independent pin is
`a0c34bf1a4879a3a65f3c6199e39fd7324dcf710f608e0805ba7a52fe5c615eb`:
SHA-256 of the 32 entries `digest + "  " + path + "\n"`, sorted by
path relative to `graph/` (`tools/codex_review_viz3.py:bind`). Pin in
code or a separately trusted record, not a regenerated sidecar in the
same tree. If new snapshots are supported, explicitly version the pins
or withhold unsupported evidence. This concerns integrity, not the
correct R62 projection of the original live prices.

## Round 64 — historical numbers in the untouched page

[R] `tools/codex_review_vizheld.py a9d56feeaaf` builds from the
published tree, requires the R63 pin and checks the page against the
pre-study tree. `loco` reconstructs all 893 × 2 leave-one-family-out
prices at unrounded fold vectors (CSV tolerance .0000005 pp), and
compares the 18 summaries before rounding. `phase3` reuses
`tools/codex_review_external.py:external,revised_audit` for planned and
realized grids, sources, 88 historical score blocks and 16 decision
cards. All 985 embedded receipts and 26 arm summaries match.

- P3: 89/92 matched. No matched error on gfx942 cell 3 sk4, sk4_ws or
  S/Q (304 priced vs 912 launched). S/Q uses the historical A anchor,
  not the new replay's Q. The 22 matched P3 S/Q anchored errors have
  median absolute log .12835 vs zero .01823. The visible P3 score is
  based on `floor_pct`, not `guard_floor_pct`. These differ on 31
  source rows (`graph/eval/p3_heldout.json:rows`).
- LOCO includes the 20 KRing historical partial sums. `details.js:heldOut`
  withholds those scores on an abstention. The presence of a historical
  number is not a complete current price. R63 concerns modified inputs
  only; there is no mismatch in the untouched data.

[H] Compare the actual rendered metric and historical error text to
the verified receipts under rounding on all cases. Exercise full map
IDs, filters, search, patterns and menus with the R61 offline guard.

## Round 65 — rendered numbers and offline behavior

[R] `tools/codex_review_vizdom.py a9d56feeaaf` rebuilds from Git with
the same HTML digest as R62 and verifies the same 32-file pin. Opened
only the reviewed page, local Chromium with GPU disabled. `controls`
exercises both full maps (530 nodes / 4,231 edges and 33 / 60, no
duplicate or missing ID), all 41 pattern views, node and MID search,
the architecture filter and reset, the three edit operations and guide.
`panels,menus` invoke the page's actual detail functions on the complete
roster and read the resulting DOM; not thousands of manual clicks.

- All 1,027 panels have the expected raw and formatted prices, control
  labels and missing-value displays. All 1,924 displayed arm/error pairs
  match within rounding: 2 × (893 − 20 partial + 89 matched). Grid
  mismatches have no error; queue increments distinguish A from Q.
- All 2,092 menus render the expected 16,110 latency/saving pairs and
  withhold unpriced offers. Checked signs as well as rounding (three
  decimals or three significant digits for nonzero values below .0005%).
- No secondary requests, redirections, popups or script errors. The
  static review, source inspection and offline trace agree. **Pass**
  on Python provenance and offline delivery of this snapshot. R63 is a
  separate issue with accepting changed historical inputs.

## Round 66 — which jumps are outside E0? Viewer trust retest

[V/R] R61 precommit `3d64c4f9848`. Run
`tools/codex_review_tiershape.py b9fe90a6698`. Same five complete
primary problems, both backgrounds, no optimizer. The key is problem
**and** pin (10434 occurs twice). For each split g>1 divide its
split/clamp time ratio by the corresponding penalty-free graph factor.
From `tools/graph_core.py:1787–1795` the remaining factor must be

`P_g = (1 + launch_us/T) (1 + a(g−1)) (1 + bg)`

where `a=split_wg_cost`, `b=8MN reduce_eff/(640000 T)` and T is the
common base duration in µs at this problem and arm. The code verifies
this identity on the published vectors. All three costs nonnegative.
P is convex in g. Its square root is concave: the geometric mean of the
two positive affine factors, times a constant. Thus

`3 P4 ≤ 2 P2 + P8` and `2 sqrt(P2) + sqrt(P8) ≤ 3 sqrt(P4)`.

[R] All five central matched medians violate the second inequality.
For a more permissive test let each split choose **any** repeat. For
split, clamp and base times S, C, B and split/clamp floors s,c in
fractions of B, allow `(S−sB)/(C+cB)` through `(S+sB)/(C−cB)`.
Union the extremes across all four repeats before normalization.
Use minima for P2 and P8, maximum for P4. The resulting minimum
left-minus-right root gaps (dimensionless) agree on both backgrounds:

| M×N×K | root gap, central | root gap, widened |
|---|---:|---:|
| 1792×128×12800 | .109685 | −.507301 |
| 3072×128×15360 | .188706 | **+.057042** |
| 4608×128×9216 | .181073 | **+.081805** |
| 4608×128×18432 | .186467 | −.256952 |
| 6144×64×10752 | .043017 | −.643401 |

The linear inequality excludes none. **Two** G=8 jumps remain too
sharp even allowing pin-specific nonnegative terms and arbitrary common
positive scaling of the normalized curve. Nonpositive gaps are not a
joint fit. This test is not a confidence interval and does not cover a
new discontinuous mechanism or the E1 gate.

[R/D] The 10514 G=2 step alone **is attainable**. P2 = 1.813506;
the continuous product over the published coefficient box spans
[1,9.869774] anchored and [1,8.282528] structure. But at fixed G=2
the common `(1+a)` cancels between problems. Against 3072×128×15360
the area MN is identical, and both other slopes for 10514 are smaller.
The model ratio is therefore ≤1, whereas the most favorable widened
ratio is ≥1.472061 (central 1.817390). No common vector on either
background fits those two. The exclusion survives against 1792 and
4608×128×9216 too. For 4608×128×18432 it survives only on structure.
This narrows the broad reading of `notes/graph-mag.md:1126–1129`:
failure to express the **joint** pattern is different from inability
to express an individual gain or cost. No unique physical cause follows.

[R] **R62–63 closed** at `0ddf003481a`.
`tools/codex_review_vizfaults.py 0ddf003481a --strict` now rejects all
30 before live export. `tools/graph_viz/generate.py:Inputs.verify_evidence`
binds 30 historical files against `tools/graph_viz/evidence.sha256`;
the v1/v2 topology remains live. `tools/codex_review_viz3.py 0ddf003481a --menus`
reproduces the original document byte-for-byte; all 1,027 live receipts
and 2,092 menus still match. No claim that the two live topology files
can change without review.

[H] On subsequent target changes retest evidence admission and rendered
HTML against the new tips. Independently check that an isolated *live*
topology change reaches the Python result, not a cached price, while
historical measurements and errors remain pinned. Use a temporary copy,
one dependency cut and no new kernel or timing. Review final tracked
deltas for compute, confidentiality and order, including rewritten refs.

## Round 67 — Stream-K hardening and live sensitivity protocol

[R] `633e770ca98:tools/graph_mag_sk.py` closes R52. Run
`tools/codex_review_skfaults3.py 633e770ca98 --strict`. **0/80**
substitutions admitted: 0/28 on raw only, 0/28 with refreshed manifest,
0/13 on the ledger and 0/11 at scoring. Original archive and score
controls pass before and after. `check_manifest,cmd_cells,load_cells,score_inputs`
bind the formerly mutable inputs. `tools/codex_review_skfit3.py 633e770ca98 --routing`
reproduces all 1,144 residuals without optimization, and
`tools/codex_review_skback3.py 633e770ca98` matches all 22 summaries.
`tools/codex_review_pub3.py 633e770ca98 5343069f177 --extended` still
passes. No earlier record or conclusion had to be changed.

[H] Viewer live-edge control on a temporary graph copy only. Cut
`perf:QUEUE_ATOMIC->TIME`. In `0ddf003481a:tools/graph_core.py:time_terms,predict,_sk_transition`
this should set the effective `ws_probe_us` to zero, not remove the
edit or change any recorded control. Predict all 27 live S/Q prices
become zero (`mdb59259d62` −2.532384 pp), every other live price
equals the intact Python graph with only that coefficient zeroed,
and no historical receipt or fold changes. Check emitted document, not
just an in-memory result. A diagnostic, not a proposed hardware change.

## Round 68 — direct sensitivity to live graph structure

[R] `tools/codex_review_viz3.py 0ddf003481a --cut` passes the
`0de822f1ef9` prediction. In a second HTML build after a temporary
terminal-edge cut, 54 prices decrease: 4 `ws_SA`, 4 `ws_SQ`, 23
`p3_sk4_ws` and 23 `p3_SQ`. All 27 increments are now exactly zero;
`mdb59259d62` moves −2.532384 pp. **Every** new price matches the
intact graph with only the probe term zeroed. The changed document
was also static-offline clean. No change to base states, flags,
abstentions, source constants, patterns, independent projection,
historical predictions, measurements or fold summaries. This tests
`tools/graph_core.py:time_terms` semantics for one actual edge, not
arbitrary edits to the formulas inside a mechanism.

[H] Re-run the combined replay guide including pinned historical
diagnostics and strict corrected versions. Check all tracked session
records for syntax, role, evidence, executable entry points, path and
history hygiene, inspect final peer changes and retest any reader changes.

## Round 69 — combined replay and final viewer protocol

[R] All 54 commands in the three replay blocks completed at the indicated
pins. This includes the two **diagnostics**, not two silent passes of
their strict gates: R52 reproduced on the old tree, closed on `633e770ca98`;
R58 still admits 8/13 catalogue and 5/10 bound faults there. On the same
tree `notes/graph-mag.md:485,519,1091,1129` and
`notes/graph-mag-sk.md:490` retain the wording issues in R51, R57 and R66.

[V] Checked the nine `graph/edits/codex-review-3-*.json` records for
unique IDs, evidence and results, and explicit endpoints for all 34
edges (including the temporary queue cut). New tools have executable
usage headers and pass Ruff. No disallowed paths or new confidential
matches in this session's changes. Tracked changes up to `633e770ca98`,
`5343069f177` and `0ddf003481a` show no new compute or history issues
beyond R31. This cannot certify private activity.

[V/H] `aaff456df89:tools/graph_viz/replay.py:export_cases` now removes
the remaining four observed fields from the unmeasured example.
Require these blanks in the final viewer, not a loose partial match.
Recheck R62–68 on that snapshot and the new top-action previews in
`tools/graph_viz/details.js:editPanel` against the first Python rank
for each requirement, including missing previews and signs.

[H] Integration control: of the viewer graph inputs and evaluator modules
only `graph/graph-v2.json` and `tools/graph_core.py` differ on `633e770ca98`.
Update those two in a temporary build. Predict different formula text for
`MEMORY_BOUNDNESS` and six performance edges but **zero** change to every
receipt, proposal and historical number: same topology and `log_cost`,
and `_mechanism_state` uses the old proxy when `resident_wg` is absent.
Verify the separate pins in `graph/edits/codex-review-3-viewer.json:predicted_delta.metadata_control`.
This is not a prediction for a recalibrated vector, or a claim about
hardware. Do not modify either peer's checkout or the canonical graph.

## Round 70 — final viewer and graph-mag integration

[R] **Pass** on `aaff456df89`. `tools/codex_review_viz3.py` verifies
18,393,137 bytes, SHA-256
`6503a31823508cce3af40038b4564f899cd35d28781df54cf0deaac50024e734`,
matching `sessions/codex-graph-viz/STATUS.md:Done`. The exact synthetic
control now contains no observed fields as required in R69. The 1,027
receipt, 2,092 menu and R68 cut results are unchanged. The old example
is accepted only with its original `tools/graph_viz/replay.py` digest.
`tools/codex_review_vizheld.py:check_history` matches all 985 historical
links and 26 summaries. `tools/codex_review_vizfaults.py --strict`
admits zero of 30. R59's same-problem vs actual-action distinction
remains; the page does not present those links as exact-action validation.

[R] `tools/codex_review_vizdom.py aaff456df89 --previews` passes R65
and all 2,181 case / requirement states (including 89 with no menu).
2,067 top checks match Python's first rank; 1,631 show a corresponding
edge saving and all match within display rounding. 114 correctly lack
a preview. No external URL flags in the document, no other requests,
script errors or unwanted navigations in offline Chromium.

[R] Precommit `6cf3ff1fe56`. `tools/codex_review_viz3.py aaff456df89 --menus --cut --mag 633e770ca98`
also passes the **separate** metadata control. The second evaluator and
32-file inventory match the declared pins. In the emitted JSON one
node and six edges change as expected; cases including complete paths
and offers, impacts, constants, patterns, folds and history are identical.
All 1,027 cases and 2,092 menus also match direct Python calls with the
new evaluator. The integration build passes the static offline check;
the interactive browser test was on the final viewer as published.

[H] Audit replay portability: identify the guide pins by immutable
evidence and introduction order from the stable pre-spec ancestor,
require the same content in the sanitized history, and distinguish
obsolete provenance strings from live `git` lookups. Check the remaining
reader changes and history again before handoff. No history rewrite here.

## Round 71 — final reader fixes and a reproducibility issue

[R] **R58 closed** at `908344ac276`. `tools/codex_review_catfaults.py 908344ac276 --strict`
admits **0/13** catalogue and **0/10** bound substitutions. Both original
reports regenerate byte-for-byte before and after. Positive independent
checks `tools/codex_review_catalog2.py 908344ac276` and
`tools/codex_review_tierrecovery.py 908344ac276 5343069f177 --published`
match all 159 pairs and both recovery panels. R56 manifests unchanged.
`tools/graph_mag_patterns.py:main,bind,score_pattern` pins the two
vectors and pattern roster, distinguishes exploratory output, and checks
block and pair identities. `tools/graph_mag_split.py:clamp_pairs` pins
the split pattern, checks uniqueness and verifies the paired floors.
These tests target the published commands, not every possible custom run.

[V] `908344ac276:notes/graph-mag.md:485–488,522,1059–1071,1146,1190–1199`
now separates the two g=2 prices, calls the cap evidence historical,
and distinguishes the single-step from joint E0 exclusions.
`notes/graph-mag-sk.md:442–452,499–500,512` now describes the SEs,
3 pp band for 124 and scope of the signed box correctly.

[V] **Live old-base reference:** `908344ac276:tools/graph_mag_design.py:172,pinned_csvs`
uses `git ls-tree` on `6b6fb711d5e`. It can fail after cleanup in a fresh
clone. Use `d41ad64c59a` or `faae7cef967` and retain `MANIFEST_SHA`.
`git ls-tree -r REV -- polymorphic-tensile`, filtered to CSV, sorted
`path blob` lines as in `manifest_sha`, gives the same 185 files and
`53a310956a8a906631e5b21690451c69332dccb5de296f2944231bfc259c4d77`
on all three. Do not just substitute the rolling base: `83c929fb84d`
has 197 files after the service merge. By contrast `5343069f177:tools/codex_graph2_freeze.py:snapshot`
uses checked bytes; `BASE` is a provenance string in the frozen outputs.
The pre- and post-cleanup service tips differ in none of `graph,tools,data`.

[H] Make the review guide replayable without dangling objects. Bind
the historical guide steps by content. Require the same CSV manifests
with and without the known service additions; reject any unaccounted
change. Verify authored freeze time against the original published
timestamp rather than moving the cut to a later rewrite time. Test the
affected CPU checks with these pins, retaining all strict controls.

## Round 72 — durable replay and terminal target check

[V/R] `d66d78d2c69` changes only `sessions/graph-mag/STATUS.md`
since R71. Both targets are finished. `tools/codex_review_pub3.py d66d78d2c69 5343069f177 --extended --guide`
passes the R56 content and order checks and finds a unique ordered
SHA-256 marker for each of the guide's six graph-mag revisions. Each
maps to itself on the original branch. The six R32 commands that take
the service revision also pass at `5343069f177` (including the 18 raw
and 11 peer/roster refusals). No historical receipt was edited.

- `tools/codex_review_mag_guard.py:baseline_csvs` redirects only the
  superseded base in the review's temporary import, and verifies all 185
  files against an independent digest. `--amendments --strict` at the
  final graph-mag tip accepts only the original in both paths.
  `tools/codex_review_mag_raw.py 46a7d98a2c9 --compare --regenerate`
  reproduces the cells and blind score byte-for-byte. This does not
  change the peer's direct CLI; R71 remains relevant in a fresh clone.
- `tools/codex_review_skdesign3.py:csv_additions,study_csvs` checks the
  exact path and content inventories of the 12 study CSVs and, if
  present, all 12 merged service CSVs. The union of the additions from
  `e62129940a2^` and `83c929fb84d` yields the same study set as the
  former alone. An extra file, one changed digest and one missing entry
  in either inventory were all rejected (5/5). Service reservations
  remain separately checked against the raw bindings in `history`.
  `tools/codex_review_skdesign3.py d66d78d2c69 5343069f177` reproduces
  240 prices and 30 disjoint designs.
- `tools/codex_review_tier3.py:committed` binds the split freeze bytes
  and the original timestamp `2026-12-16T13:14:56-08:00` (author and
  committer on `960f6e755f4`; also `908344ac276:tools/graph_mag_split.py:FREEZE_TS`).
  A replay must descend from the sanitized base and retain that author
  time; a later committer date is not a new timing boundary. At the
  final tip `tools/codex_review_tier3.py`, `tools/codex_review_tierraw.py --times`
  and `tools/codex_review_tierfaults.py --pipeline --strict` pass with
  the same quarantine and 0/97 admissions. These are checks of recorded
  chronology, not independent physical timestamps.

[V] `git log -p --format=` with the finalization checker over session
patches only: zero hits here, in the merged service and in the viewer;
two patch lines in graph-mag (the addition and removal in R4/R31).
Zero hits in all four tip additions. The five inherited matches are
separate. ORCHESTRATOR.md assigns history cleanup to the orchestrator.
No extra command indicating prohibited compute was found in the final
target changes. The audit cannot attest to unrecorded commands.
