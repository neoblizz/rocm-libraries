# The dispatch replay

This page describes how a zero-shot build predicts, on the CPU, which kernel the hipBLASLt runtime
launches from a library at a size. It covers the selection filter, the launch-grid limits and the
runtime's pick. Read it when a record counts a size as uncovered or unserved, or when a predicted
kernel differs from the one a device launched.

At run time a Prediction library ranks its kernels with `origami::rank_configs` and selects the
first kernel of that ranking that its selection filter admits. The host then launches that kernel,
and its launch guard can still refuse the launch. The replay asks the scorer for the same ranking,
applies the same filter and follows the same launch limits, so it predicts what the runtime does
with a library at a size. The filter and the pick are in
[`scoring.py`](../../advisor/zeroshot/scoring.py), and the launch-grid limits are in
[`launch.py`](../../advisor/zeroshot/launch.py). [Scoring](scoring.md) describes the scorer and the
device profile that the replay runs on. The scorer is a separate Origami pull request that Kintsugi
depends on.

The replay matters because the best kernel of a library is not always the one the runtime launches.
Ties and rejected kernels decide the ranking too. The selection check therefore judges a library by
the kernel the replay dispatches. The selection itself uses the replay in two ways. The MAC
selection simulates the pick for every candidate set. The MI selection maximizes the efficiency of
the best member of the set and leaves the dispatched kernel to the selection check.
[Selection](selection.md) describes both.

## The selection filter

The Prediction library keeps a kernel for a problem when the kernel's problem predicates hold. Under
uniform summation order it also requires that the kernel's task predicates hold and that the
runtime's `streamKDynamicQueueSupported` and `uniformSummationOrderSupported` both accept the
kernel. The replay applies the same three groups.

The runtime's filter has one more clause, for an alpha that is a device scalar. The clause holds for
every request with a host scalar, which is what a synthesis asks about, so the replay does not apply
it. An evaluated case that states a device-scalar alpha is checked against the library's alpha mode
as a run-time condition, which [Run-time conditions](run-time-conditions.md) describes.

### Problem predicates

These are the size predicates a kernel carries. They are `LeadingFree0SizesGreaterOrEqual` and
`LeadingFree1SizesGreaterOrEqual`, `AssertSizeGreaterThan`, `AssertAnySizeLessThan`, the
arithmetic-intensity band predicates and the buffer-offset limits. They are evaluated by the one
implementation of the runtime predicates in [`models.py`](../../advisor/models.py).

### Task predicates

TensileLite attaches two task predicates, and the runtime evaluates them only under uniform
summation order.

- `WorkspaceCheck` is the limit on the workspace of a split. Under uniform summation order, a kernel
  that fails it is passed over. Without uniform summation order, the host selects such a kernel and
  it then serves nothing. The replay counts those pairs separately, so a kernel that is selected but
  cannot run gets no credit.
- `LaunchLimits` is the limit on the launch grid. It is applied to the result of the filter, as
  [The launch grid](#the-launch-grid) describes.

### Refusals under uniform summation order

Under uniform summation order the runtime refuses further kernels at selection. The scorer returns
the refusal for each kernel and size.

- A dynamic-queue kernel needs the XCD count its queue is generated for. This is the host's
  `StreamK::Dynamic::queueUnsupported`. A hybrid kernel is dynamic when the scheduling mode asks for
  it, or when Origami's `select_hybrid_mode` says so under a compute-unit target.
- Some clauses are decided by the kernel and the problem type alone. They cover atomic Stream-K,
  `UseInitialStridesCD`, packed C indices, `WaveSplitK`, the MX scale format, block size,
  instruction depth and scale granule, and an atomic `GlobalAccumulation` under a fixed split.
- Some clauses need the launch. The Stream-K grid, the reduction and the split come from Origami's
  own launch model, `gemm::compute_context_launch`, and from the split primitives the host shares
  with it.

A clause that needs a host value that is missing from the loader record is undecided. The size stays
admitted, and the job counts the clause under `selection_undecided`. An atomic accumulation whose
split the host chooses per problem is undecided this way, which happens with an automatic split and
with adaptive accumulation. So is a clustered Stream-K schedule.

Some refusals of the runtime cannot occur at selection. They are launch-only refusals, refusals of
rocRoller or hand-written kernels, and a stagger that uniform summation order sets to zero. The
module lists them with the reason for each. A test fails when the runtime names a refusal that is
neither replayed nor on that list.

## The launch grid

The batch count and a large M or N multiply the work groups of a launch. TensileLite attaches the
`LaunchLimits` task predicate to every kernel that is not persistent. The predicate has two limits.

- `threads * ceil(M / tile0) * ceil(N / tile1) * batch` must not exceed 2^32 - 1 work items.
- A cluster launch has at most 65,535 clusters in y and in z.

The Prediction library evaluates task predicates only under uniform summation order. Uniform
summation order is the handle's default, except on architectures whose name contains `gfx11`,
`gfx120` or `gfx942`. The replay follows what the host does in each case.

| Uniform summation order | Kernel and size | What the host does | How the replay counts it |
|---|---|---|---|
| on | The kernel is over a limit | Passes the kernel over | The kernel is not admitted. A size left with no kernel is uncovered |
| on | A cluster kernel with an automatic split, where a split of one fits the cluster limit | Needs the host's split to decide | The pair is not admitted and is counted as `unresolved`. Any such pair fails the selection check |
| off | The launch folds the grid into one dimension and is above the work-item limit, or a cluster grid is above the cluster limit | Selects the kernel, and the launch guard of the solution adapter refuses it | The selection gets no credit. The size is unserved by the set, or uncovered when no shortlisted kernel can launch there |
| off | Any other grid above a limit | Selects the kernel. The outcome is the host's | The pair is only counted |

The second row is about a cluster kernel whose cluster count depends on the split. Where a split of
one is already above the cluster limit, the kernel is over the limit whatever the host chooses, and
the first row applies. Without uniform summation order the host selects such a kernel, and a pair
that only the host's split can decide is not counted.

Every kernel the search builds folds its grid into one dimension, so the third row is the usual case
without uniform summation order.

Kintsugi adds no check of its own here. It follows what the host selects and launches. A size that
only a persistent kernel can launch stays a failing size until the search finds such a kernel.
[Starting kernels and mutation](starting-kernels.md#mi-starting-kernels) describes the starting
kernels that exist for this case.

Each library record holds the policy, its source and the four counts under `host_launch`. Tests pin
the limits, the list of task predicates, the launch guard and the architecture default to their
TensileLite and hipBLASLt sources.

## The runtime pick

For each size the pick is the first admitted kernel of `origami::rank_configs` over exactly the
members of the library, built as the loader builds them. Kintsugi keeps no copy of the ranking. The
tie-breaks are Origami's. They are buffer use, tile intensity, the long dimension and the occupancy
fit against the compute-unit count of the profile. The non-temporal siblings of a tile are Origami's
too.

The occupancy fit shows why the profile matters. Take a library with two copies of a 128 x 128 tile,
one with occupancy 1 and one with occupancy 4, at M = N = 2,048. On a profile with 64 compute units
the pick is the occupancy-4 copy. On a profile with 256 it is the occupancy-1 copy.

A test, `tests/test_profiles.py`, holds the pick to the first admitted kernel of the scorer's
ranking on every architecture Origami names. Its libraries vary occupancy, buffer loads and
non-temporal loads.

The same pick applies to a MAC library, which is built from kernels that use vector
multiply-accumulate instructions and no matrix instruction. Origami rejects such a kernel at every
size with M above 2 and orders rejected kernels by tile intensity, so at those sizes the runtime
launches the admitted kernel of highest tile intensity. At M of 1 or 2 a MAC kernel can get a dot2
latency, and the ranking then goes by that latency. The replay uses the scorer's ranking in both
cases. The size predicates and the arithmetic-intensity bands of a MAC library steer the ranking.
[Selection](selection.md#mac-selection) describes how they are chosen.

## What the replay does not see

The replay computes the launch with Origami's model and does not run the host library's launch code.
That launch model sees neither a debug override of the grid nor a per-call workspace limit.

The replay ranks with Origami's analytical model, which is the runtime's default. A runtime that is
set to rank with one of Origami's learned models, for example through `ORIGAMI_INFERENCE_MODE`, can
order the kernels differently, and the replay does not follow it.

What the replay takes a request to be depends on who asks. A synthesis gives the replay sizes alone,
and the replay then takes the request to be what the request assumptions say. An evaluated case can
state request fields, such as beta, a leading dimension or the workspace bytes, and the selection
filter then evaluates the kernel's predicates on the request as stated.
[The round loop and the selection check](selection-check.md#request-assumptions) lists the
assumptions and says how a stated field is read.

The check of the replay is the kernel match on a device. For every timed case it compares the UID
the replay predicts with the UID the device launched. [Evaluation after the freeze](evaluation.md)
describes the kernel match.

## Related pages

- [Scoring](scoring.md) describes the scorer, the device profile and the launch policy.
- [Selection](selection.md) describes the selection that is judged by the dispatched kernel.
- [The round loop and the selection check](selection-check.md) describes how uncovered, unserved and
  unresolved sizes fail a selection check.
- [Starting kernels and mutation](starting-kernels.md) describes the size predicates and the
  persistent starting kernels.
- [Evaluation after the freeze](evaluation.md) describes the kernel match.
- [Limitations](limitations.md) covers launch grids above the work-item limit.
- The [API reference](../api-reference.md) documents the functions of these modules.
