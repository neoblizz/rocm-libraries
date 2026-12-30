# Shape sampling

This page describes the problem sizes a zero-shot library is chosen and checked on. It covers the
size domain of a library, how sizes are drawn from it, how batch counts are drawn, the splits and
what each is used for, the regime labels, and the evaluation sizes drawn after the freeze. Read it
when you need to know whether a size was sampled, why a size is outside a library's domain, or
which sample decided what.

A size is M, N, K and the batch count of a packed GEMM. The sampling is implemented in
[`shapes.py`](../../advisor/zeroshot/shapes.py). The evaluation sizes are drawn by
[`challenge.py`](../../advisor/zeroshot/challenge.py).

Three related topics have pages of their own. The sizes that no kernel can serve are on
[The floor of the size domain](size-domain-floor.md). The launch-grid limits that large sizes and
batch counts run into are on [The dispatch replay](dispatch-replay.md). Whether two frozen jobs are
the same build is on [Comparing two frozen jobs](job-identity.md).

## The size domain

Each library has a size domain. It is the set of sizes the library is expected to serve, and every
sample is drawn inside it. `shapes.domain(arch, label)` returns the domain of one library. The job
stores it in each frozen library record, under `sizes` and under `selection_check.domain`.

Three limits bound the domain.

- The index limits of the hipBLASLt API and of the kernels.
- The memory the operands may use.
- The floor, which leaves out the sizes that every kernel derived for the library refuses.

The first two are described below. The floor has its own page,
[The floor of the size domain](size-domain-floor.md).

The limits are joint, so no single interval decides whether a size fits. The domain record holds
four intervals in `sizes.box`, one per axis. Each gives the largest value of that axis with the
other three at one. To test a complete problem, call `shapes.outside_reason(problem, sizes)`. It
returns `None` for a problem that fits and the reason otherwise. It works on a live domain and on a
recorded one.

## Index limits and empty dimensions

In [`hipblasLtMatrixLayoutAttribute_t`](../../../../library/include/hipblaslt/hipblaslt.h) the
layout accepts 64-bit dimensions, but a kernel receives M, N, K and the leading dimensions as
unsigned 32-bit values. The batch count is a signed 32-bit integer. For a batch count above one,
each packed stride must also fit an unsigned 32-bit index. The strides are `M * K`, `K * N` and
`M * N`. A single matrix never uses them.

The log-uniform draws use positive M, N, K and batch. The empty cases are handled one by one.

- K = 0 is inside the domain, as the `epilogue_only` stratum. The argument checks in
  `rocblaslt_mat_utils.hpp` state that K = 0 is not a quick return, so the runtime still selects a
  kernel to apply beta, bias and activation. The record names the case in `sizes.epilogue_only`.
- M = 0 and batch = 0 return before a kernel is selected. They stay outside the domain.
- N = 0 is left to grouped GEMM by the same checks. A plain GEMM with N = 0 has an empty output and
  is not sampled.

## Device memory

The operands must fit a memory budget. For packed A, B and D, with C aliasing D, this sum must not
exceed `sizes.memory.budget_bytes`.

```
ceil(batch * M * K * bits_A / 8)
+ ceil(batch * K * N * bits_B / 8)
+ ceil(batch * M * N * bits_D / 8)
```

The bit widths come from the storage types of the problem. Each allocation is rounded up to a byte,
which keeps packed 4-bit and 6-bit operands in the calculation.

The budget has two possible sources. The first is the number of bytes an operator sets in
`KINTSUGI_OPERAND_BUDGET_BYTES` before synthesis. The setting must be a positive number and cannot
exceed a reported capacity. Without the setting, the budget is the device memory that the scorer's
profile reports as `totalGlobalMem`. A profile reports the device memory only when its device record
states it, and the scorer's reference records do not.

No budget is assumed. When the profile reports no device memory and the setting is absent,
`shapes.domain` raises an error that names both, and every library of the job fails with it. A build
on a reference record therefore needs the setting. The [runbook](runbook.md) sets it.

The domain record includes the source, the budget, the bit widths and the allocation rule. Neither
source measures the free memory of the target.

## How sizes are drawn

Scrambled, seeded Sobol points propose M, N, K and batch together. For M, N and K each coordinate
`u` in the unit interval maps to a size on its axis.

```
round(exp(log(lo) + u * (log(hi) - log(lo))))
```

The mapping is log-uniform, so each octave of an axis has equal weight before rounding. `lo` and
`hi` are the ends of the axis in `sizes.box`. In a domain with a floor, `hi` is where the axis ends
with the other sizes at their least, as
[The floor of the size domain](size-domain-floor.md#how-the-floor-changes-the-domain) explains.

The batch count is not drawn log-uniformly over its whole interval. It has a marginal of its own,
which [Batch counts](#batch-counts) describes.

The sampler rejects a proposal outside the joint limits and draws again. It never clamps a proposal
onto a limit. Rejection and the later removal of duplicates change the marginal distribution of M,
N and K, so the accepted sizes are not exactly log-uniform.

## Batch counts

The batch count is a sampling axis with its own rules, because the batch counts that applications
use are a small part of what the API accepts. The API takes a batch count up to 2^31 - 1. A draw
that is log-uniform over that interval puts most sizes at batch counts no application uses, with
small matrices, and it proposes a single GEMM about once in fifty draws.

### Batch buckets

Every report, regime and batch stratum groups batch counts into the same five buckets.
`shapes.batch_bucket(batch)` returns the name of the bucket of a batch count.

| Bucket | Batch counts |
|---|---|
| `1` | A single GEMM |
| `2-8` | 2 to 8 |
| `9-64` | 9 to 64 |
| `65-1024` | 65 to 1,024 |
| `above 1024` | 1,025 and more |

### The batch marginal

A Sobol sample splits its draws over six parts of the batch axis. `shapes.batch_parts` returns the
parts and their shares.

| Part | Batch counts | Share of the draws |
|---|---|---|
| Single | 1 | 1/2 |
| Typical | 2 to 8 | 7.1 % |
| Typical | 9 to 64 | 8.3 % |
| Typical | 65 to 1,024 | 11.4 % |
| Typical | 1,025 to 131,072 | 20.0 % |
| Extreme | 131,073 up to the limit of the domain | 1/32 |

The reasons for these choices are as follows.

- A single GEMM is the most common call, so half the draws are single GEMMs. The share is
  `shapes.BATCH_SINGLE_SHARE`.
- The typical range ends at 131,072, which is 2^17 (`shapes.BATCH_TYPICAL_MAX`). Applications use
  batch counts such as 2, 4, 8, 16 and so on up to 1,024, and counts that are not powers of two.
  Product problem sets go up to about 100,000. 2^17 is the first power of two above that.
- The four typical parts together are log-uniform from 2 to 131,072, so each octave of the batch
  count has equal weight. Each part has the share of its octaves. A batch count `b` has the weight
  of its own cell, `log((b + 0.5) / (b - 0.5))`, so the counts at the ends of a bucket are not
  short.
- The extreme part keeps the hard limits exercised. They are the batch count limit of the API, the
  launch-grid limits and the memory budget. Its share is `shapes.BATCH_EXTREME_SHARE`.

Each part gets a whole number of the draws by its share, with the largest remainders rounded up.
A sample of 512 draws therefore holds 256 single GEMMs, 37, 43, 58 and 102 typical batched sizes
from the smallest batch counts up, and 16 extreme ones. The parts are drawn one after another from
one Sobol sequence, and the sample lists them by rising batch count.

Within a part, M, N and K are proposed up to where each axis ends beside the least batch count of
the part. A batched part therefore proposes matrices that its batch counts can hold. Without this,
most proposals of a large batch count would be rejected, and the accepted batch counts would lean
toward one.

A domain can be smaller than the marginal. A part that the batch interval of the domain does not
reach is left out, and the other parts share its draws in proportion. A part that is reached but
holds too few sizes gives its draws to the part of the next smaller batch counts.

## Boundary strata

A Sobol sample alone holds few sizes of the shapes that stress a kernel, such as a dimension of 1,
prime dimensions or a K far above M and N. The training set therefore adds up to 32 draws from each
boundary stratum. The strata use Halton sequences, which are also scrambled and seeded. The table
shows the proposal ranges before the joint limits apply. `N_CU` is the compute-unit count of the
scorer's profile, which is Origami's count.

| Strata | Proposed sizes |
|---|---|
| `tiny_m`, `tiny_n` | The named dimension is fixed at each of 1, 2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 31, 32 and 33 in turn. The others are drawn from 64 to 32,768, and batch up to `N_CU` |
| `prime` | Seeded random primes below 16,384 on all three dimensions. A single GEMM by design. `batch_prime` is its batched counterpart |
| `unaligned` | Odd dimensions from 65 to 16,383, with batch up to `N_CU` |
| `long_k` | M and N up to 1,024 with K from 8,192 to 65,536, and batch up to `N_CU` |
| `short_k` | M and N from 1,024 to 32,768 with K up to 128, and batch up to `N_CU` |
| `skinny_m`, `skinny_n` | One output dimension up to 64, the other from 2,048 to 32,768, K from 256 to 16,384, and batch up to `N_CU` |
| `large_square` | M = N = s from 2,048 to 16,384 and K between `floor(s / 2)` and `floor(3 * s / 2)`. A single GEMM by design. `batch_large_square` is its batched counterpart |
| `large_<axes>` | One stratum for every non-empty set of large axes, from `large_m` to `large_m_n_k_batch`. An axis is large when M or N is above 32,768, K is above 65,536 or batch is above 1,024. The named axes range up to their limits. The other dimensions stay at most 128 and the batch count at most 8 |
| `batch_saturation` | Batch from `N_CU - 1` to `N_CU + 1`, with M and N up to 128 and variable K |
| `batch_tile_saturation` | M and N from 129 up, so that the matrix has several tiles of 128 and at most half of `N_CU`. The batch count is the one at which the tiles fill the compute units, one below it and one above it, in turn |
| `batch_2_8`, `batch_9_64`, `batch_65_1024`, `batch_above_1024` | One stratum for every batched bucket, with batch counts of that bucket only. `batch_above_1024` ends at 131,072. Each stratum shares its draws in turn among six size classes, which the next table lists |
| `batch_power_of_two` | Batch counts that are powers of two from 2 to 131,072, with M, N and K from 16 to 8,192 |
| `batch_prime` | Prime batch counts from 2 to 131,071, with prime M, N and K from 17 to 8,209 |
| `batch_large_square` | The sizes of `large_square` with a batch count from 2 to 64 |
| `epilogue_only` | K = 0 with M and N up to 32,768 and batch up to `N_CU` |

There are 15 `large_<axes>` strata, one for each non-empty subset of the four axes. The module
derives them from the axis list, and a test enumerates the same sets independently, so a mix cannot
go missing unnoticed. These strata exercise the hard limits. `large_batch` is the stratum of the
extreme batch counts. It ranges from 1,025 up to the limit of the domain, with small matrices. A
mix of a large batch and two large matrix axes needs more memory than a device has, so a domain of
the size of a device records those mixes as excluded.

The four bucket strata cross each batched bucket with the size classes that matter for a batched
call. The matrices stay within what a batched call usually holds, which is at most 8,192 on a side
except for the skinny and long-K classes.

| Size class | Proposed M, N and K |
|---|---|
| `general` | Each from 16 to 8,192 |
| `cube` | M = N = K from 16 to 8,192 |
| `unaligned` | Odd, from 65 to 8,191 |
| `tiny` | One output dimension from 1 to 33, the other and K from 64 to 8,192 |
| `skinny` | One output dimension up to 64, the other from 2,048 to 32,768, K from 256 to 16,384 |
| `long_k` | M and N up to 1,024 with K from 8,192 to 65,536 |

With 32 draws the classes get 6, 6, 5, 5, 5 and 5 of them. With fewer draws than classes the first
classes get them. In the `tiny` and `skinny` classes the short side is M in one proposal and N in
the next.

In the `prime` stratum each side ranges up to a common ceiling. The ceiling is the side of a cube
that fills the memory budget, `floor(sqrt(8 * budget / (bits_A + bits_B + bits_D)))`, and at most
16,383. This holds in a domain without a floor and in one whose floor raises no least size above 2.
Where a floor raises a least size above 2, the primes are drawn one side after another, as
[The floor of the size domain](size-domain-floor.md#how-the-floor-changes-the-strata) describes.

A stratum that the domain cannot hold is recorded with its reason.

- A stratum whose lower bounds already exceed a limit appears in `sizes.excluded_strata` with the
  reason.
- When only some of the tiny values fit, the record names the first excluded value.
- When a bucket stratum cannot hold a size class, the record names the stratum and the class, such
  as `batch_65_1024 skinny`. When it holds none of its classes, the record names the stratum alone,
  with the reason of its first class.
- A floor adds rules of its own for strata that start below the least size a kernel reads.
  [The floor of the size domain](size-domain-floor.md#how-the-floor-changes-the-strata) has them.

## Splits

One builder produces four fixed splits from the search seed and the domain. Sizes are deduplicated
by (M, N, K, batch) after rounding, and each of the four excludes the sizes of the splits before it.
A fifth sample is drawn in every round by the worst-case search. It excludes the unseen, routing and
final test sizes and can repeat a training size. The counts in the table are the proposals, before
deduplication and exclusion.

Every Sobol sample of the table follows the [batch marginal](#the-batch-marginal).

| Split | Proposals and seed | Use |
|---|---|---|
| train | 512 Sobol at `seed`, plus the boundary strata | Selection. It grows by the failing sizes fed back after each round |
| unseen | 1,024 Sobol at `seed + 7919`, excluding train | The verdict of each round and stopping. Never selection |
| routing | 512 Sobol at `seed + 31337`, excluding the splits above | The route and the band count of a library of MAC kernels, which use vector multiply-accumulate instructions |
| final test | 1,024 Sobol at `seed + 1000003`, excluding the splits above | One evaluation after the rounds stop |
| worst-case | 4,096 Sobol at `seed + 104729 + len(train)`, plus local refinements on all four axes, excluding unseen, routing and final test | The worst-case search of each round |

No kernel is selected on the unseen sizes. They do decide when the rounds stop, so the round a
library stops at depends on them, and the unseen figures of that round are not those of an untouched
sample. The final test sample is evaluated once, after the rounds stop, and feeds nothing back.
[The round loop and the selection check](selection-check.md) describes how each sample is used.

The library record keeps every size the search gave its scorer.

- `sizes.splits` holds the four fixed splits as tuples, in the axis order that `sizes.axes` states.
- `sizes.batch_buckets` counts the sizes of each of the four splits by
  [batch bucket](#batch-buckets).
- Each round stores the dense and local points of its worst-case search in `worst_case_sizes`, and
  the sizes it added to train in `feedback_sizes`.
- `sizes.probes` holds sizes scored outside the splits and the rounds. The mode probe, at 1,024 on
  each of M, N and K, is one. [Legality](legality.md) describes that probe.
- A search that stops on an error leaves the sizes it had scored in `sizes.observed` of its failed
  record.

The fresh draw of the evaluation sizes excludes all of these recorded sizes.
[Evaluation sizes](#evaluation-sizes) describes that draw and the second sample of the evaluation,
which is taken from recorded sizes. Kintsugi never rebuilds a split from a seed to decide what a
search saw. It reads the record.

The unseen statistics are conditional on two things. A size counts only where the shortlist can
serve it, and the unseen sizes took part in repeated stopping decisions. The statistics describe the
sampled problems. They make no claim about how often a size occurs in deployment.

## Regimes

A regime is a label with four parts. The MAP-Elites niches, the selection groups and the per-regime
rows of the selection check all use it.

- Aspect is `tall` when `log2(M / N)` is above 2, `wide` when it is below -2, and `balanced`
  otherwise.
- Intensity is `2 * M * N * K * batch` divided by the operand bytes. The device ridge is the peak
  throughput divided by the memory bandwidth. Intensity is `memory` below one quarter of the ridge,
  `compute` at or above the ridge, and `mixed` in between.
- The batch part is the [batch bucket](#batch-buckets) of the size: `1`, `2-8`, `9-64`, `65-1024`
  or `above 1024`.
- The grid is `saturated` when `ceil(M / 128) * ceil(N / 128) * batch` reaches the compute-unit
  count of the scorer's profile, and `starved` below it.

A regime is written as the four parts joined by slashes, such as `balanced/compute/1/saturated`
for a single GEMM or `balanced/memory/9-64/starved` for a batched one. The third part of the regime
of a size is always a bucket name.

A library therefore has a niche for each batch bucket of each aspect, intensity and grid class that
its training sizes reach. A kernel that is best at a batch count of 4 and one that is best at 4,000
are kept apart.

### Regimes in the statistics

The selection groups and the rows of the selection check are statistics of one sample. They include
a 95th percentile, which needs about 20 sizes to differ from the largest value. The buckets split
the batched sizes four ways, and many of the resulting regimes hold only a few sizes of a sample.

The statistics therefore merge batched regimes of a sample until each has 20 sizes.
`shapes.pooled` does this, and 20 is `shapes.REGIME_SIZES`.

- The batched regimes of one aspect, intensity and grid class differ only in their bucket. They are
  taken in order of their number of sizes, the smallest first.
- Regimes are merged in that order until the merged regime has 20 sizes or holds every batched
  size of the class. The merged regime has `batched` in place of a bucket, such as
  `tall/memory/batched/saturated`.
- A regime that is not needed for the merge keeps its bucket. It has at least 20 sizes.
- A regime of single GEMMs is never merged.

Before the buckets, every batched size of an aspect, intensity and grid class was in one regime.
After the merge a regime of batched sizes has fewer than 20 sizes only when that old regime had
fewer than 20. The buckets therefore add rows to the statistics where the sample holds enough sizes
of a bucket, and they leave no row thinner than it was. A loss that only one batch bucket shows
fails the check on its own row when that bucket has 20 sizes, and counts in the merged regime
otherwise.

The merge depends on the sample. A regime can keep its bucket on the training sizes and be merged on
the unseen sizes, which are fewer. The niches are not merged. A record states the regime of a size
with its bucket. The per-regime rows of a round carry the names the statistics used, so their third
part is a bucket name or `batched`.

## Evaluation sizes

The evaluation sizes are the sizes a frozen job is measured on with a GPU. They are drawn after the
freeze is verified. The set holds two samples that must be read separately. Only the fresh sample is
independent of the searches of the job. The other is a diagnostic sample of sizes that a search
scored and left failing.

Each library draws its fresh sample from its recorded domain inside two caps. `max_mnk` bounds
`batch * M * N * K`, and `max_elements` bounds `batch * (M * K + K * N + M * N)`. The samplers
condition on the caps, so no draw is discarded afterwards. The draw uses the Sobol points and the
boundary strata of this page, so the evaluation sizes follow the same batch marginal and hold the
same batch strata. Half the Sobol draws of a library are single GEMMs.

Each evaluation size carries its batch count. A report groups the cases by batch bucket with
`shapes.batch_bucket`, the function the regimes use. The manifest counts the cases of each sample
by batch bucket under `batch_buckets`. `evaluation.speedup_by_batch_bucket` gives the speedup
summary of the measured cases for each bucket. The stored summary of an evaluation is not changed
by it.

The fresh draw excludes every size any search of the job gave its scorer. [Splits](#splits) says
where those sizes are recorded. A library with no record in the freeze, or with a record that lacks
its sizes, has an unknown history. The draw then refuses, because no size can be shown to be
independent of that search.

The stored set, `sizes.json`, holds both samples, and each case is tagged with its sample.

- A `fresh` case is independent. No search of the job scored it.
- A `known_failing` case is a diagnostic. It is a size that the search did not train on and that the
  library's last round recorded as above the throughput-loss limit, as having no kernel or as having
  no model score. A round records at most eight sizes of each of these three kinds. The worst-case
  search of that round scored the size, so it says nothing about sizes the search did not see. It is
  listed only when it lies inside the caps.

A known failing size is never a fresh case, and the evaluation summarizes the two samples
separately.

The manifest stored with the sizes has schema `kintsugi.challenge-manifest/4`. It counts both
samples per library and over all libraries, and it says how many known failing sizes a library
recorded and how many of them the set keeps. Per library and stratum it reports four counts of the
fresh draws. They are the draws requested, the draws made, the draws dropped as duplicates or as
sizes a search had scored, and the draws kept. It also gives the reason for a stratum that the
domain or a cap makes infeasible.

With the default caps the strata `large_m_n`, `large_m_k` and `large_n_k` are infeasible, because
one operand alone has more than 2^30 elements there. Raise `max_elements` to draw them. A library
with no fresh case prevents the draw.

A library whose floor is not verified is marked. Each stratum reason that is the floor's starts with
`unverified: `, and the manifest names the library, with the reason its floor is not verified, under
`unverified_floors`. Only such a job has that key. What an unverified floor leaves out was not drawn
and might have a kernel. [The round loop and the selection check](selection-check.md#floor-checks)
says when a floor is verified.

The set is published once, by one directory rename. Every later call recomputes the manifest and the
ordered sizes from the freeze, and returns the stored set only if both are identical. An edited
subset with matching counts and digest is therefore refused, and a concurrent call returns the first
set.

## Reproducibility

A search has three settings. They are the seed, the number of generations and the number of
offspring per generation. Each has one default for every build, which is the default of the same
argument of `synth.synthesize`, and the default budget is 40 generations of 48 offspring. A Python
caller can change the three settings, and no request through the MCP server can. Each library record
states the values it used under `search`, and the job record states them under `provenance.search`.

With the same search settings, profile, memory budget, TensileLite, Origami build and Python
dependencies, the ordered parameter sets and the selections repeat. The numbers of workers and
helpers do not change them. `tests/test_identity.py` compares builds of one request with other
worker and helper counts.

Two things qualify this.

- The derived state of a kernel holds a cycle count, `MathClocksUnrolledLoop`, which TensileLite
  computes with Origami. For a kernel with more than 16 waves the count repeats only with a fix of
  Origami's local-read queue, which is a separate Origami change that Kintsugi depends on. Without
  the fix the count can differ from one derivation to the next, and the kernel's state, its record
  and its logic file differ with it.
- The minimum-cover solve of a library runs after the selection and has a time limit. When it stops
  on that limit, what it reports depends on the load of the machine.

The bytes of two builds of one request differ. A Solution UID holds the time in milliseconds and 24
random bits, so the file hashes differ. The seed of the evaluation sizes is derived from those
hashes, so it differs too. Whether two frozen jobs are the same build is therefore not a comparison
of bytes. [Comparing two frozen jobs](job-identity.md) describes the tool that answers it.

## Related pages

- [The floor of the size domain](size-domain-floor.md) describes the sizes no kernel serves and how
  they leave the domain.
- [Comparing two frozen jobs](job-identity.md) describes how to tell whether two jobs are the same
  build.
- [Selection](selection.md) describes how the training sizes and the regimes drive the search and
  the selection.
- [The round loop and the selection check](selection-check.md) describes how the unseen, worst-case
  and final test samples are used.
- [The dispatch replay](dispatch-replay.md) describes the launch-grid limits that large sizes and
  batch counts run into.
- [Evaluation after the freeze](evaluation.md) describes how the evaluation sizes become a plan of
  timing cases.
- [Runbook](runbook.md) has the command that sets the memory budget.
- [Evaluation runbook](runbook-evaluation.md) has the command that draws the evaluation sizes.
- The [API reference](../api-reference.md) documents the functions of these modules.
