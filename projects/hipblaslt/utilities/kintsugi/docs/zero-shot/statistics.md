# Mathematics and statistics of the outputs

The numbers in a zero-shot library record come from a performance model. This page defines each
number, says what it tells you and what it does not, and gives the reasons for the statistical
choices behind them. Read it before you quote a number from a library record or a job record.

## Notation

A kernel is written k, a size x, and the selected set of kernels S. The shortlist is the set of
kernels the library is selected from ([Selection](selection.md)). Every quantity below is a forecast
of the model that scores the library, which is Origami latency for MI (matrix-instruction) kernels
and the advisor's roofline for MAC (vector) kernels ([Scoring](scoring.md)). None is a measurement.

## What each number means

| Quantity | Definition | What it tells you | What it does not tell you |
|---|---|---|---|
| `u(k,x)` | The roofline time of the size divided by the model latency of the kernel, not clamped | The fraction of the size's roofline that the model gives the kernel | A measured efficiency |
| `E[k,x]` | `u(k,x)` divided by the best `u` of the shortlist at that size, for a size where that best value is positive. A size where it is 0 is unservable and is counted apart | The ratio to the best synthesized kernel, inside one model | The ratio to the true optimum or to shipped kernels |
| Best-member throughput loss | 1 - the maximum of `E` over S | What the selection of an MI library, the online bound and the minimum cover work on. The fallback selection of a MAC library evaluates the dispatched kernel | What the runtime launches |
| Throughput loss of the dispatched kernel | 1 - `E` of the kernel the runtime picks | The predicted throughput loss from the choice of library and from dispatch. The selection check uses it | A slowdown on a GPU |
| Dispatch loss | Per size, the throughput loss of the dispatched kernel minus the best-member throughput loss | What the runtime's order costs | A difference of two worst cases or of two 95th percentiles |
| Unseen statistics | The statistics of the throughput loss on the unseen sizes | A diagnostic of the model on sampled sizes that selection did not use. It is used adaptively to decide when to stop | An unbiased estimate, or a bound on sizes that were not sampled |
| Worst-case throughput loss | The largest throughput loss the worst-case search found | A lower bound on the true worst throughput loss under the model | An upper bound |
| `certified_ratio` | The value of the selected set divided by the online upper bound, where that bound is positive | A lower bound on the fraction of the best facility value of any set of the same size, on the fixed final matrix | A guarantee on the greedy sequence, or on the throughput loss of the dispatched kernel |
| `integer_kernels` of the minimum cover | The minimum cover at the floor `c`, solved as an integer program. `c` is 1 minus the worst-case limit, which is 0.95 | The fewest kernels any set needs to reach the floor on the training sizes, once the solve is proven optimal. Until then the count is an incumbent | A target count |

## Why these choices

Geometric means are used for the fitness of the search and for the aggregates of a GPU evaluation.
Ratios are multiplicative, so a 2x win and a 0.5x loss cancel.

M, N and K are proposed in log space, which gives every octave of an axis equal weight before
rounding. The batch count has a marginal of its own, with a fixed share of single GEMMs. The joint
limits, the removal of duplicates and the boundary strata then change the sample, so the accepted
sizes are not exactly log-uniform ([Shape sampling](shape-sampling.md)).

The throughput-loss limits are 0.05 on the worst case and 0.03 on the 95th percentile. A library
that is used without tuning must not be slow in any corner of the size space, so the limits are on
the tail. Once the tail is within its limits, a small mean costs almost nothing more, so the mean
has no limit of its own. The two thresholds are policy choices and are not derived from data.

The training, unseen and routing samples are disjoint, and the unseen and routing sizes never enter
the objective that chooses kernels. They are still not unbiased. The routing sample picks the route
of a MAC library and its number of bands. The results on the unseen sizes decide when to stop, and
they are looked at up to five times. The training sample grows with the failing sizes that the
rounds find.

## What a record guarantees

A record guarantees the following on the model, for the sizes that were sampled.

- Every training size and every unseen size is either served by a selected kernel or reported as
  uncovered.
- A size that a kernel admits while no admitted kernel has a finite model score is counted apart,
  under `missing_scores`. It is never counted as uncovered.
- The verdict of the selection check lists every failure among the checks it performs. An uncovered
  size fails the selection check, and so does a served size without a score.
- The integer program gives the true minimum size of a cover at the floor when its status is
  optimal. The count bound of the linear program, when that program solves, is a valid lower bound.
- The online bound is a valid upper bound for any set of that size, on the fixed final best-member
  matrix and the base weights.

## What the numbers do not cover

- The selected sequence carries no approximation guarantee. The (1 - 1/e) bound of greedy facility
  location needs a fixed objective, and the weights change between the steps. The online bound and
  the bound of the minimum cover stay valid, because they are computed on the fixed final matrix and
  hold for any set. The Saturate floor and the reweighting of the sizes toward failing groups are
  heuristics, and neither the minimax throughput loss nor a CVaR of it is solved exactly.
- The numbers say nothing about sizes that were not sampled. The unseen statistics are not an
  independent test, because they steer stopping. The final test sample is kept out of selection and
  scored once ([The round loop and the selection check](selection-check.md)).
- The numbers do not compare against shipped kernels or against hardware. Both sides of every ratio
  come from one model.
- The throughput loss of a MAC library is a roofline throughput loss. The roofline is not validated
  against measurements.
- The correctness of the generated code is not checked on the CPU. Kintsugi relies on TensileLite's
  validation for that ([Limitations](limitations.md)).

## Related pages

- [Selection](selection.md) defines the statistics and the bounds.
- [The round loop and the selection check](selection-check.md) defines the verdict of the selection
  check.
- [Scoring](scoring.md) describes the models behind every number on this page.
- [Shape sampling](shape-sampling.md) describes the samples the statistics are computed on.
- [Limitations](limitations.md) lists what a zero-shot build does not do.
- [The gfx1201 case study](case-study-gfx1201.md) reports measured results for one architecture.
