# Phase 11 independent review — December 17, 2026

Paths relative to polymorphic-tensile unless prefixed by shared/ or projects/.
S1 contract: CPU audit only. Reconstruct registrations and launches, verify
receipt chronology and commitments, then replay scores from released data.
No new prediction, optimization, dispatch choice, timing or label release.
Publication observations are upper bounds, not Git author dates. Pool time
needs the offset in dfcad6a9bee:notes/claude-steer-11.md:S0.

## R1 — FP8 cannot identify the pressure edge under the frozen rule

Verified before registration: tools/busyrate9/reduction.py:pressure returns
None unless cell.dtype is f16 or bf16. See tools/ga3_10/forecast.py:121
and b0309d26486:notes/codex-cover11.md:C1. Under this rule the X1 GA3
Fp − F0 contrast in dfcad6a9bee:notes/claude-steer-11.md:D2 must be a
structural zero. Treat it as a vector equality control, not evidence for
or against transfer. Predeclare the native bill versus zero-change as
the informative accuracy contrast. Do not alias FP8 to half to activate
pressure or choose a new primary after seeing results.

## R2 — reconcile the comparator and empty sampling frame before drawing

c40d280a469:notes/codex-eval11.md:E1 proposes F2+GA3 minus F0 on
GA2c, whereas steering D2 specifies minus Fp. These arms are not in
general interchangeable (notes/codex-review-11.md:R37). Lock one primary,
the restrictions and the other contrasts before timing. E2 reports no
remaining L-eligible GA2 additions. Freeze any broadened frame with a
separate regime name and exclusions; do not relax identity, reuse an
exposed body, or count an empty cell as confirmation. D3 requires A
registered before timing GA2c and all open forecasts published before
reveal, even if a panel's own forecast is already frozen.

**Disposition before timing.** c33e6a87947:notes/claude-steer-11.md:S2
adopted R1 (D7: GA3 Fp versus zero with exact F0 equality) and R2
(D6: GA2c withdrawn; other GA2 strata are secondaries, not confirmation
in the exhausted regime). Do not report GA2c as run.

## R3 — S1 and source ledger reconcile; not launch coverage

Verified `python3 -B tools/review11_census.py` against dfcad6a9bee and
f504201acb3. `tools/review10_census.py:audit` verified 859 source hashes;
`tools/review11_census.py:reconcile,check` re-aggregated the ledger receipt
(`orchestration/ledger/ledger.jsonl:cover11-baseline`, artifact SHA-256
47396e4cc5b985638a27fcc7967d0b9b2807c9c5721bd4f88de9938c31549505),
496 baseline strata and all 33 `graph/steer11-abi-census.json` groups
(262 files, 26,107,516 keys). Counts from ProblemType and solution entries:

| Gate | Files | YAML entries | ExactLogic keys |
|---|---:|---:|---:|
| Baseline | 30 | 21,601 | 6,130,048 |
| Scalar AB without CD | 47 | 50,892 | 13,689,790 |
| Scalar AB with CD | 32 | 34,952 | 9,316,625 |
| Vector AB without CD | 5 | 5,371 | 1,450,691 |

X1 adds at most 79 files, 85,844 entries and 23,006,415 keys. Distinct
screened files, built releases, gated bodies and timed incumbents need
separate denominators. The 180 CU variants are not 304-CU evidence.

## R4 — correct S2 traffic units and distinguish native support

At equal shape and split, FP32 partial bytes do not change with A/B
precision. Their ratio to logical A+B bytes doubles, not quadruples,
from two-byte to one-byte operands (c33e6a87947:notes/claude-steer-11.md:D7).
This is arithmetic, not a prediction of transferred bytes. At
aae621c0749:shared/origami/src/origami/gemm_extensions.cpp:474 the native
pressure API rejects FP8. Frozen Fp = F0 requires a deliberate baseline
path, not native pressure support. A separately measured profile would
be a new secondary. S2 heading postdated my first origin observation
(20:08:57 PST); timestamp corrected in 760cbab1e54.

## R5 — P1 exact, conditional on the serialized GA3 path

Verified with the device hidden: `orchestration/bin/ptq check-frozen`
on the four `graph/eval10/*-release.json` receipts and `python3 -B -m
eval10.report` for E/G/L/L2 reproduced published scores. Extracted only
90d06a53960:tools/{graph_origami/gsu.py,add11} onto PYTHONPATH with the
archived aae621c0749 binding per `notes/codex-add11.md:A2`. All 15 tests
passed. `tools/add11/adopt.py:replay` matched the entire parsed record
1df0c28938f:graph/edits/codex-add11-p1-adopt.json. E/G/L/L2 checked
1,012/1,512/1,886/3,974 GA3 endpoints, preserving 57/13 GA2 rows on L/L2.
G's 256 forced sensitivities are not primary. This is archived parity,
not four new validations; E was exploratory. `tools/graph_origami/gsu.py:
validate,endpoint,predict` binds both packets via `tools/perfwave9/protocol.py:
validate`, prices T minus S once on the same recipe and does not add M.
The default is for the new `tools/origami_eval.py:main` gsu subcommand,
not stock Origami, deployment or selection. 750 W is a caller assertion,
not telemetry. Initial masked `orchestration/bin/ptgate smoke`: 33 suites,
893 tests, zero failures (149 s). R1–R5 sent to steering.

## R6 — through-L2 exclusion set exact; distinguish empty strata

`python3 -B tools/review11_panel.py` independently reconstructs the
published `f3e3214129a:graph/eval11/history.json` identities. The union
of UIDs, symbols, ELF body hashes and problems is 55,092 tokens with
no missing or extra tokens (macro geometry is not identity). The book
includes multiple architectures: 9,584 of 10,922 problems have the gfx942
prefix. `tools/review9_panel.py:prior,inspect_table` uses the phase 5–7
ledgers, waves, calibration, prior panels and six device releases. Separate
`tools/review9_panel.py graph/eval10/l2-plan.json` checked 102 images,
2,000 distinct L2 rows and zero collisions before adding L2. This does
not yet establish disjointness of an undrawn panel. E3 in
`f3e3214129a:notes/codex-eval11.md` proposes a *different* GA2 frame
with at most seven distinct problems. Do not extrapolate that to batch
or large-dimension cells without observations, or to L's empty GA2c.

## R7 — TypeH source keys are neither bodies nor shapes

Verified 1540589fcf9:tools/cover11/inventory.py:index_table's TypeH
counts independently. Decoded four mapping tables with
`tools/codex_review_library.py:read,unbundle`; matched every serialized
index via libraryLogicIndex to its YAML SolutionUID and every ExactLogic
key to a release pick (`projects/hipblaslt/library/src/amd_detail/rocblaslt/
src/Tensile/Logic/asm_full/aquavanjaram/gfx942/GridBased/*_F8NHS_BH_BiasSH_HAS_SAB_SAV_UserArgs.yaml`).
4,369 UIDs, 2,089 distinct ELF texts, 1,164,578 keys but 320,770 distinct
M/N/batch/K tuples. All serialized ProblemTypes agree within table,
FNUZ → half, scalar AB, no CD. Close exposed proof aliases across the
expanded release set before drawing. Not a live gate. R6–R7 sent.
