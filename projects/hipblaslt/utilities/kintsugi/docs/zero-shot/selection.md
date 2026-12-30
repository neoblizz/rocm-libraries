# Selection

This page describes how a zero-shot build turns the legal kernels it has scored into a library. It
covers the MAP-Elites search that produces a shortlist, the definition of throughput loss, the
selection for both kernel families, and the statistics and bounds reported for the final set. The
two families are MI kernels, which use the architecture's matrix instructions, and MAC kernels,
which use vector multiply-accumulate instructions. Read this page when you need to know why a
library holds the kernels it holds, or what a number in a library record means.

The selection functions are in [`select.py`](../../advisor/zeroshot/select.py). The search and the
steps that call them are in [`synth.py`](../../advisor/zeroshot/synth.py). The utility `u(k, x)` of
kernel `k` at size `x` comes from [Scoring](scoring.md), and the regimes come from
[Shape sampling](shape-sampling.md#regimes).

The rounds that repeat this selection, the verdict of the selection check, the limits and the
request assumptions are on [The round loop and the selection check](selection-check.md).

## MAP-Elites

The search keeps an archive of the best kernels per niche and mutates them.

A niche is one regime of the training sizes. It is a mask over the training sizes that have that
regime.

The fitness of kernel `k` in niche `R` is its geometric-mean utility over the sizes of the niche.

```
fit(k, R) = exp( mean over x in R of log(max(u(k, x), 1e-6)) )
```

The geometric mean penalizes a kernel that is excellent on half the niche and useless on the rest.
The floor of 1e-6 keeps a refused size from sending the value to minus infinity. A refused size
still costs about -13.8 in log space.

The archive holds the top six kernels of each niche. A classic MAP-Elites archive holds one elite
per niche. The selection needs alternatives within a regime, so six are kept. Only one kernel per
model class competes, so copies that the model cannot rank do not fill the six slots.
[The legal kernel space](kernel-space.md#kernels-the-cost-model-cannot-tell-apart) describes the
classes. A tie goes to the kernel derived first, so the elites of a niche are the best of all
kernels seen and do not depend on which other kernels are ranked with them.

One generation works as follows.

1. Parents are drawn uniformly over the flattened archive slots. A kernel that is an elite in
   several niches therefore has several chances.
2. Mutation produces 48 offspring. [Starting kernels and mutation](starting-kernels.md#mutation)
   describes the moves.
3. The legal offspring are scored on all training sizes.
4. Every niche ranks its archive and the new kernels again and keeps the top six.

The default budget is 40 generations of 48 offspring. A Python caller can set both numbers, and each
library record states the values it used. [Shape sampling](shape-sampling.md#reproducibility) says
where.

## The shortlist

The shortlist is the set of kernels the library is selected from. It is the archive together with
the best kernel of each training size whose best utility is positive. The champions per size keep a
size's best legal kernel even when that kernel is not an elite of any niche.

The shortlist is also the reference of every throughput loss, as the next section defines.

If a round fails its check and no reason to stop applies, the search runs again on the failing sizes
that the round feeds back. [The round loop and the selection check](selection-check.md#feedback)
describes this. Those focused runs use `max(8, generations // 4)` generations, which is 10 with the
default budget. Their niches are named `failing:<regime>`, and their masks cover only the sizes fed
back in that round. The focused elites are merged into the shortlist.

## Efficiency and throughput loss

Let `F` be the shortlist and `b_x` the best utility of the shortlist at size `x`.

```
b_x     = max over j in F of u(j, x)
E[k, x] = u(k, x) / b_x          for a servable size, where b_x > 0
```

`E[k, x]` is the efficiency of kernel `k` at size `x`. It is at most 1. The weights `w` are uniform
over the servable training sizes and sum to 1.

Three losses are defined for a selected set `S`.

| Loss | Definition | Used by |
|---|---|---|
| Best-member throughput loss | `r_best(x) = 1 - f_x(S)`, with `f_x(S) = max over k in S of E[k, x]` | The MI selection, the online bound and the minimum cover |
| Throughput loss of the dispatched kernel | `r_dispatch(x) = 1 - E[pick(S, x), x]`, where `pick` is the runtime's pick and `E` is 0 when no kernel of `S` admits `x` | The verdict of each round and stopping |
| Dispatch loss | `r_dispatch(x) - r_best(x)`, per size | The record, to show what the runtime's ranking gives up |

The dispatch loss is defined per size. Subtracting two worst values or two 95th percentiles does not
give the worst value or the 95th percentile of the loss. [The dispatch replay](dispatch-replay.md)
describes the runtime's pick.

A size is unservable when `b_x` is 0, which means that no shortlisted kernel has a positive utility
there. That happens when the predicates or the launch limits refuse every shortlisted kernel, or
when the model gives none of the remaining kernels a finite latency. Unservable sizes are handled as
follows.

- They get weight 0 and are left out of the means and quantiles of the train and unseen sizes.
- They are counted separately, in two kinds. A size is `uncovered` when no shortlisted kernel is
  admitted and launchable there. A score is missing when at least one shortlisted kernel is admitted
  and launchable there and none of those kernels has a finite model score.
- The worst-case search assigns them a throughput loss of 1.

A size that the shortlist serves and the selected set does not serve is different. Its `b_x` is
positive, and it stays inside the statistics at a throughput loss of 1.

Throughput loss is relative to the best shortlisted kernel under the same model. It is not relative
to the hardware peak, to shipped kernels or to the true optimum. The model has no absolute
calibration, so a ratio within one model is its most trustworthy use. The ratio is also what makes
the kernel count well defined, because the count follows from a loss limit.

The records hold two kinds of train figure.

- The top-level `train_loss` of a library record is the final selection's own figure. For an MI
  library it is the best-member throughput loss. For a MAC library it is the routed throughput loss,
  which is the loss of the kernel the runtime picks, or of the band's kernel when bands are used.
- `rounds[].train_loss` and the train fields of the selection check come from the dispatch replay.

## MI selection

An MI library is selected in two steps. The first brings every size to a floor. The second adds
kernels while a regime is above a limit or a kernel still gains enough.

### Saturate

The first step is the Saturate algorithm of Krause et al. Its floor is `c = 1 - worst_loss`, which
is 0.95.

It greedily adds the kernel with the largest gain.

```
gain(k) = sum over x of w_x * ( min(max(E[k, x], f_x), c) - min(f_x, c) )
```

It stops when `sum over x of w_x * min(f_x, c)` is within 1e-12 of `c * sum of w`, which means every
servable size is at the floor. It also stops when the best gain is at most 1e-15.

The floor comes first because a selection that only maximizes the mean can sacrifice a regime to it.
The 0.95 floor is a heuristic for tail risk and solves no minimax problem.

### Refine

The second step starts from the Saturate set. It is a facility-location greedy with weights that
move toward failing regimes. Each iteration does this.

1. Reset to the base weights and compute the throughput-loss statistics per regime. A regime fails
   if its worst loss is above 0.05 + 1e-12 or its 95th percentile is above 0.03 + 1e-12.
2. Multiply the weights of the sizes in failing regimes by `1 + boost`. The boost is 4, so the
   factor is 5. Renormalize. This is a simple reweighting toward failing groups, in the spirit of
   DRO, the family of methods that optimize for the worst group.
3. Stop before adding a kernel in either of two cases. In the first, the best weighted gain is at
   most 1e-12, so no kernel improves any size. In the second, no regime fails and the unweighted
   mean gain of the best candidate is below `min_gain`, which is 1e-3.
4. Otherwise add the kernel with the largest weighted gain,
   `sum over x of w'_x * max(0, E[k, x] - f_x)`, where `w'` are the reweighted weights.

For fixed nonnegative weights this marginal gain is nonnegative and cannot increase as `S` grows.
That gives monotonicity, submodularity and the upper bound of [The online bound](#the-online-bound).
These properties hold for the fixed best-member matrix only. The weights change between iterations,
so no greedy guarantee for a fixed objective carries over. The dispatch replay can also pick a worse
kernel than the best member.

There is no global cap on the number of kernels. The count follows from these rules.

## MAC selection

Origami rejects a MAC kernel at every size with M above 2, and the runtime then launches the
admitted kernel of highest tile intensity. At M of 1 or 2 a MAC kernel can get a dot2 latency, and
the runtime ranks by it. [The dispatch replay](dispatch-replay.md#the-runtime-pick) describes both
cases. A selection that ignored this order could choose many kernels, and the runtime would still
launch the one that its ranking puts first wherever it is admitted. The MAC selection therefore
simulates the runtime's pick, with the scorer's own ranking.

### The fallback order

The first step grows a set under the runtime's fallback order. For each candidate `k` it simulates
the runtime's pick over the training sizes with `S` and `k` together, and sets
`f_x = E[pick(x), x]`. Among the candidates it keeps the one whose mean `f` beats the best value so
far by more than 1e-4, and adds it. It stops when no candidate does.

This costs on the order of `|F|^2 * |X|` replays for a shortlist `F` and training sizes `X`. It is
slow but exact for the runtime's fallback order. It optimizes the mean only. A MAC library has no
Saturate floor.

### Arithmetic-intensity bands

The second step tries to route sizes to kernels by the arithmetic intensity of the problem. The
predicates `AssertAIGreaterThanEqual` and `AssertAILessThanEqual` give each kernel one band of
intensity. The bands cover the intensity axis without a gap, so an intensity inside a band passes
the band predicates of one kernel only, and the runtime can launch no other kernel of the library
there. The band's kernel must still pass its other predicates and the launch limits. Where it does
not, the size has no kernel.

1. The training sizes are sorted by problem intensity. The candidate cuts are at most 160 sampled
   positions among the distinct intensity values.
2. A dynamic program finds, for each band count up to 24, the partition and the one kernel per band
   that maximize the summed efficiency. It is exact over those cuts.
3. A heuristic pass then repairs kernels that appear in more than one band. The logged `train_mean`
   is the optimum before that repair.
4. A band count is eligible when its worst loss on the routing sizes is at most the fallback order's
   worst loss there plus 1e-9. Among the eligible counts, the selection takes the fewest bands
   within `min_gain` of the best eligible mean on the routing sizes.
5. Bands are used only if that mean beats the fallback order's mean by strictly more than
   `min_gain`. Otherwise the library keeps the fallback order.

A band edge is the geometric mean of the two neighbouring training intensities. The two differ, so
no training size lies on an edge. The first band has no lower end and the last band has no upper
end. Both ends of a band are inclusive, and neighbouring bands share their edge. A size whose
intensity equals an edge exactly therefore passes the band predicates of both neighbours, and the
runtime's ranking decides between the two kernels.

The limit of 24 bands is a local cap of this route. There is still no global cap on the number of
kernels.

The routing sizes are a sample of their own, so the band count is never chosen on the sizes that
select kernels or on the unseen sizes.

Bands have three consequences for the numbers.

- The runtime's intensity includes beta. With a nonzero beta a size near a band edge can route to
  the neighbouring band.
- The dispatch replays admit a kernel only inside its band, as the emitted library does. That holds
  on the train, unseen, worst-case and final test sizes. The routing sizes go through neither
  replay. The band selection routes them by each candidate partition and compares the result with
  the unbanded order.
- The best-member reference ignores the bands. For a banded library the dispatch loss therefore
  includes what the routing gives up.

## Statistics

The statistics are computed over all sizes and per regime, from the throughput-loss values `r` of
the sizes. Batched regimes with fewer than 20 sizes in the sample are merged with other batch
buckets of their aspect, intensity and grid class, as
[Regimes in the statistics](shape-sampling.md#regimes-in-the-statistics) describes.

| Statistic | Definition |
|---|---|
| `mean` | The mean of `r` |
| `p95` | `np.quantile(r, 0.95)`, with linear interpolation |
| `worst` | The largest `r` |
| `tail_mean_5pct` | The mean of the worst `ceil(0.05 * n)` losses |

`tail_mean_5pct` is a rounded upper-tail mean and not a fractional CVaR. No CVaR objective is
optimized directly. The Saturate floor addresses the worst case, and the reweighting of failing
regimes addresses the tail.

## The online bound

For an MI library the record reports how far the selected set can be from the best set of the same
size. The bound is the online bound of Minoux and Krause.

```
F(S) = sum over x of w_x * f_x(S)
UB   = min over i of ( F(S_i) + sum of the top |S| marginal gains over S_i )
```

`UB` is capped at the sum of the weights, which is 1. The sets `S_i` are about 12 greedy prefixes of
the final sequence. The marginal gain of kernel `k` over `S_i` is
`sum over x of w_x * max(0, E[k, x] - f_x(S_i))`. Everything is computed on the fixed final
best-member matrix with the base weights.

The record holds `value`, `upper_bound_same_size`, `certified_ratio` and `certified_gap`.

- `certified_ratio` is `value / UB`. For a positive `UB` it is a lower bound on the fraction of the
  best same-size value that the set achieves.
- `certified_gap` is `max(0, UB - value)`. It is an upper bound on the additive shortfall.

Both statements are about best-member efficiency on the training sizes. Neither is about the
throughput loss of the dispatched kernel.

The record also holds `greedy_guarantee`, and its text says that there is none for the final
sequence. The classic 1 - 1/e guarantee needs a fixed objective, and the weights change between
steps. The bound above is valid for any set of this size on the fixed matrix.

When `UB` is at its cap of 1, the ratio only restates the mean efficiency. The bound then adds
little information.

## The minimum cover

The record of an MI library also reports how few kernels could bring the training sizes to the
floor. This is computed after the selection, as a bound. It takes no part in the selection. A solve
that ends as optimal gives the minimum. A solve that stops on its time limit gives a cover that is
not known to be the smallest, and a lower bound where the solver has one.

The problem is a 0/1 program over the training sizes that some shortlisted kernel brings to the
floor. It is solved with `scipy.optimize.milp`, which uses HiGHS.

```
A[x, k] = 1 if E[k, x] >= c - 1e-12, else 0
minimize sum over k of y_k   subject to   A y >= 1,   y_k in {0, 1}
```

Only the integer solve has a time limit, which is 60 seconds. The record holds these results.

- `integer_kernels` and `integer_status`. `integer_kernels` is an incumbent until the status is
  optimal. A solve that finds no cover within the limit records `integer_status` and no count.
- `integer_bound` and `integer_gap`. When the solver supplies a dual bound, the record holds that
  bound and the gap, which is the incumbent minus the bound. An optimal solve without a dual bound
  uses its proven objective as the bound. A solve that is not optimal and has no dual bound records
  both as `null`, which means unknown.
- `lp_lower_bound`, the value of the LP relaxation, and the count bound
  `lp_lower_bound_kernels = ceil(lp.fun - 1e-9)`. Both are `null` when the LP solve is not optimal.

A solve that stops on its time limit reports a result that depends on the load of the machine.
[Comparing two frozen jobs](job-identity.md) lists such a library separately.

## Related pages

- [Scoring](scoring.md) defines the utility that every definition on this page starts from.
- [The dispatch replay](dispatch-replay.md) describes the runtime's pick behind the dispatched loss.
- [The round loop and the selection check](selection-check.md) describes the rounds that call this
  selection, the limits and the verdict.
- [Shape sampling](shape-sampling.md) describes the train, unseen and routing sizes and the regimes.
- [Starting kernels and mutation](starting-kernels.md) describes where the search starts and how it
  mutates.
- [Helper processes](helper-processes.md) describes the processes that compute the trial sets of the
  fallback order side by side.
- [Statistics](statistics.md) explains how to read the numbers of a record.
- [The gfx1201 case study](case-study-gfx1201.md) reports the kernel counts, bounds and band choices
  of one build.
- The [API reference](../api-reference.md) documents the functions of these modules.
