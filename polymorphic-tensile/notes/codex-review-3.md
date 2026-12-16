# Magnitude review: can a held-out price support a decision?

Paths below are relative to `polymorphic-tensile/`. [V] denotes a source or
history check, [R] an independent CPU reduction, [D] an inference and [H]
a hypothesis. No new measurements. Deltas are latency relative to the named
control, positive = slower. The protocol and the admission edge were committed
in `2fa7a4c713e`; this is not a new product or dispatch change.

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
