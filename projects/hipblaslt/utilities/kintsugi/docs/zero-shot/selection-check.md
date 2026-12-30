# The round loop and the selection check

This page describes how a zero-shot build decides whether a selected library is good enough, and
what it does when it is not. It covers the worst-case search, the rounds, the verdict of a round,
the checks of the size domain's floor, the final test and the limits. Read it when a library record
says that its selection check failed, or when you need to know what a passing selection check does
and does not say.

The selection check is a per-library check based on model forecasts. The loop is in
[`synth.py`](../../advisor/zeroshot/synth.py), and the verdicts are in
[`select.py`](../../advisor/zeroshot/select.py). The losses used here are defined in
[Selection](selection.md#efficiency-and-throughput-loss), and the samples in
[Shape sampling](shape-sampling.md#splits).

## The worst-case search

The worst-case search looks for sizes where the selected set loses the most. It runs once per round,
in four steps.

1. It draws 4,096 Sobol sizes with the seed `seed + 104729 + len(train)`. The unseen, routing and
   final test sizes are excluded. The sizes that remain are the dense sample.
2. It scores the selected set by the throughput loss of the dispatched kernel, against the best
   kernel of the shortlist.
3. It takes the 24 worst servable sizes and perturbs each one axis at a time. An axis is multiplied
   by `exp(0.5)`, `exp(0.2)` and `exp(0.05)` and by their inverses, and it is moved by plus one and
   minus one. Each perturbed size is kept inside the domain. K can step down to zero where the
   domain holds epilogue-only sizes. A perturbed size that repeats a dense size or an excluded size
   is dropped. The rest are scored and form the local sample.
4. It classifies every size of both samples.

A size is servable when the best utility of the shortlist there is positive. A kernel counts at a
size when the selection filter admits it and the host can launch and run it there, as
[The dispatch replay](dispatch-replay.md) describes.

| Class | Meaning | Throughput loss |
|---|---|---|
| above the limit | A servable size with a loss strictly above `worst_loss`, which is 0.05 | Its own |
| uncovered | A size that is not servable, where no shortlisted kernel counts | 1 |
| unscored | A size that is not servable, where at least one shortlisted kernel counts and none of them has a finite model score | 1 |
| unserved by the set | A servable size where the runtime's pick from the selected set is no kernel, or a kernel whose launch the host refuses | 1 |

The first three classes exclude each other. Unscored sizes are counted as missing scores, separately
from the uncovered sizes. The round stores the first eight of them under `unscored_sizes`. A size
that is unserved by the set is servable and has a loss of 1, so it is also among the sizes above the
limit. The counts of unserved sizes and of missing scores are sums over the dense sample and the
local sample. The sizes above the limit are also counted per sample.

The worst-case search is a heuristic local search and proves nothing about the rest of the domain.

## The round loop

The loop runs for round 0 up to round `extra_rounds`, which is 4, so a library has at most 5 rounds.
Each round does this.

1. It computes the throughput loss on the unseen sizes with the kernel the runtime dispatches. The
   best-member loss is recorded next to it, as `unseen_loss_best_member`. The difference per size is
   the dispatch loss.
2. It computes the same dispatched loss on the training sizes.
3. It runs the worst-case search.
4. It gives its verdict. A round that passes ends the loop.
5. Otherwise it checks the other reasons to stop.
6. If the loop goes on, it feeds the failing sizes back and selects again.

The verdict uses the dispatched kernel and not the best member. The best-member loss overstates
quality wherever ties or rejected kernels decide the runtime's ranking.
[The dispatch replay](dispatch-replay.md) describes how the dispatched kernel is found.

A MAC library, which is built from kernels that use vector multiply-accumulate instructions, can
route sizes by arithmetic-intensity bands. For such a library the replay on the training sizes and
the replay on the unseen, worst-case and final test sizes admit a kernel only inside its band, as
the emitted library does. The train loss of the final round then equals the top-level `train_loss`
of the record, because both describe the same selection on the same sizes. Each of the other rounds
evaluates its own selection. The verdict decides whether the rounds stop, so the bands also affect
the round at which a banded library stops, and with it the kernels the library holds.

## The verdict of a round

A round fails on any of these, and its verdict lists every one that applies.

- The train sizes or the unseen sizes hold no servable size. An empty split is such a case.
- On the train or the unseen sizes, the worst loss over all sizes is above 0.05 + 1e-12, or the 95th
  percentile is above 0.03 + 1e-12.
- Any regime is above either limit, on the train or the unseen sizes.
- Any count of sizes without a kernel is nonzero. Against the shortlist the counts are the uncovered
  sizes among the train sizes, the unseen sizes and the worst-case search. Against the selected set
  they are the sizes unserved by the set among the unseen sizes and the worst-case search.
- The worst-case search found a size above the limit.
- A model score is missing. That is an unscored size among the train sizes, the unseen sizes or the
  worst-case search.

Missing scores are reported separately from the uncovered sizes. Each round records them as
`missing_scores`, with the count per sample in `missing_scores_by_split`. The worst-case sizes above
the limit are counted per sample in `sizes_above_limit_by_sample`, under `dense` and `local`.

## When the rounds stop

Every loop ends with one of four labels, recorded as the `stop` of its last round.

| Label | Condition |
|---|---|
| `round check passed` | The round's verdict passes |
| `round limit reached: failing sizes remain` | The last round was reached and did not pass |
| `no progress: the worst-case loss did not fall in 2 rounds` | From round 2 on. With the last three worst-case losses `a0`, `a1` and `a2`, the loop stops if `min(a1, a2) > a0 - 1e-3` |
| `stalled: the search found no new kernel for the failing sizes` | The focused search derived no new kernel, and the shortlist did not change |

The 1e-3 in the third row is a separate constant from `min_gain`.

A loop that stops for a reason other than a passing round still writes and publishes the library.
The selection check of that library fails, and the record says why. [Publishing](publishing.md)
describes what is published.

### An open-ended search

A search that sets the extension `open_ended` (the driver's `--open-ended`) has no round limit, and
the second, third and fourth label do not apply to it. Its rounds end when a round passes or when
the caller asks, with one of two more labels.

| Label | Condition |
|---|---|
| `stop requested: the stop file exists` | The file that `KINTSUGI_STOP_FILE` names exists |
| `time slice ended: the search goes on from the carried kernels in the next search of this library` | The time that `KINTSUGI_STOP_AT` gives, in seconds since the epoch, is reached |

The search asks before each MAP-Elites generation and after each round's check, and keeps the first
answer it gets. A search that is asked finishes the generation it is in, selects once more, checks
that selection and writes the library from it. A stop time that is no finite number is refused
before a library starts. A round that added no training size takes the next worst-case sample, so
that no two rounds check the same one. Such a search needs at least one offspring.

An open-ended search keeps every round it ran, with its worst-case sample, and each round costs
more than the one before it. The stop time is what bounds it.

Its record holds `shortlist_parameters`, the searched parameters of its shortlist, and
`phase_seconds`, the wall time it spent deriving candidates and scoring. A later search of the same
library can start from the first (the driver's `--carry`). Each carried set is held to the kernel
family and the search space of that search, then derived and certified again under its required
settings. The floor of the size domain counts the carried kernels. They were shortlisted on the
training sizes of earlier searches, which may be among the unseen and the final test sizes of the
later one, and its record says so under `carried_starting_kernels`.

A search that sets no extension is the search this page describes, and its record names none.

## Feedback

A round that fails and does not stop feeds its failing sizes back into the search.

1. The unservable sizes are the uncovered and the unscored sizes of the worst-case search. The first
   32 of them come first, followed by the sizes above the limit, worst first.
2. Duplicates and sizes that are already training sizes are removed.
3. The list is truncated to `32 + (64 - min(32, unservable))` sizes, where `unservable` is the
   number of unservable sizes.
4. The remaining sizes are appended to the training sizes and scored. The round records them as
   `feedback_sizes`.
5. A focused MAP-Elites search runs on those sizes. Its elites are merged into the shortlist, and
   the selection runs again. [Selection](selection.md#the-shortlist) describes the focused search.

The truncation allows at most 64 sizes when at least 32 are unservable, and at most 96 when none
are. These are upper limits. They are reached only if enough sizes remain after the duplicates and
the training sizes are removed.

## The final test

After the loop stops, the final test sample is evaluated once on the final set. It is a Sobol sample
with a seed offset of its own. It is disjoint from the train, unseen and routing sizes, and the
worst-case search never draws its sizes. The result is recorded as `selection_check.final_test`.

The final test must meet the same two limits, over all sizes and in every regime. It must also have
no unserved size, no uncovered size and no size without a model score.

The kernels of the library are settled before this evaluation. The swap to the preferred member of
each class of equal kernels is made on the training sizes, so the final test sample cannot change
the library. [The legal kernel space](kernel-space.md#kernels-the-cost-model-cannot-tell-apart)
describes that swap.

## Floor checks

After the rounds, two checks of the floor of the size domain can fail the selection check. Each
gives a reason that starts with `size domain:`. [The floor of the size domain](size-domain-floor.md)
describes the floor.

The first check looks for a kernel that no floor kernel bounds. It covers every kernel that the
search's oracle and the floor's oracle derived, scored or not. It also covers the kernels that are
derived again and written in place of the selected ones when required epilogue features are
attached. The kernels found are listed in `selection_check.floor_breaches`, which is empty when
there are none. A derived kernel below the floor that the assembler refuses does not count as a
kernel. A note of the record counts those kernels with their refusals.

The second check looks at the published problem type. A library can be published as another problem
type than the one the floor's requests used, because TensileLite refused a planned required epilogue
feature. No request used that type. `selection_check.floor_published` then names both types. It is
`null` when the library is published as the type the requests used. An object in that field is a
failure of the floor whatever it holds. No request is sent for the published type afterwards, so
nothing in the object establishes what the floor leaves out.

When either check fails, the job lists what that domain leaves out as unverified.
[The problem-type coverage check](coverage-check.md) describes the job's report.

All code that reads a recorded floor uses one verdict, `driver.floor_failures` in
[`driver.py`](../../advisor/zeroshot/driver.py). A recorded floor is verified only when all five
conditions hold.

1. The selection check is an object that states a verdict. Its `passes` is a boolean.
2. It carries its `reasons` as a list, and none of them starts with `size domain:`.
3. `floor_breaches` is a list and is empty, and `floor_published` is present and `null`.
4. The domain of the selection check holds the floor. Where the record has its sampled `sizes`, they
   hold the same floor by canonical JSON.
5. Each recorded floor names the problem type its requests used. That is `evidence.asked_type`, an
   object that is not empty.

Anything else gives a reason that starts with `size domain:`. So does a record that cannot be read
for these conditions.

## When the selection check passes

The selection check of a library passes only when all of these hold.

- The loop stopped on `round check passed`.
- The final test passed.
- No launch pair is unresolved. [The dispatch replay](dispatch-replay.md#the-launch-grid) describes
  unresolved pairs.
- TensileLite's loader withdrew no selected kernel.
- Neither floor check failed.

The record holds the result under `selection_check`, with the reasons, the stop label, the limits
and the figures of the last round.

The selection check controls stopping and records reasons. It does not gate publication.
[Overview](overview.md) lists the separate decisions that a build makes.

## Limits

The limits are fixed.

| Limit | Value | Meaning |
|---|---|---|
| `worst_loss` | 0.05 | The throughput loss allowed at any sampled size |
| `p95_loss` | 0.03 | The throughput loss allowed at the 95th percentile of sizes |
| `min_gain` | 1e-3 | A gain in mean efficiency that is too small to act on. The MI refinement stops on it only when no regime fails. The band selection of a MAC library uses it to choose a band count and to decide whether bands replace the fallback order |
| `extra_rounds` | 4 | The rounds a library may run after its first selection |

[Refine](selection.md#refine) and
[Arithmetic-intensity bands](selection.md#arithmetic-intensity-bands) give the exact rules for
`min_gain`. The fallback order of a MAC library does not use it. It has a threshold of its own,
1e-4.

The limits are not exposed through the MCP server. The job records them under `provenance.limits`
with `overridable: false`. The schema of the build tool rejects a `limits` argument, and the driver
refuses one from a Python caller.

A Python caller may set the seed, the generations and the offspring. The job records the values the
workers ran with under `provenance.search`. A worker whose own record differs from them makes the
job incomplete. The driver takes them as `--seed`, `--generations` and `--offspring`.

A caller may also set a search extension, `open_ended` or `attach_in_search`, to 1. A job gives an
extension to its workers, and records it beside the three settings, only where it is set, so a job
that sets none records what it recorded before there were any.

## Request assumptions

Every statistic on this page and on the selection page is computed by the size model for a request
that names only its sizes. The table states what the model then takes the request to be, and which
runtime predicates read each property. The same table exists as data in
[`models.py`](../../advisor/models.py).

| Assumption | Assumed | Predicates that read it |
|---|---|---|
| `storage` | Packed column-major. Each leading dimension is the stored row count, and each batch stride is the matrix size | The buffer load and store extents, and the stride assertions |
| `beta` | 0, so C is not read | `BetaZero`, the arithmetic-intensity bands, `BufferLoadOffsetLimitCheck_Beta` |
| `c_equals_d` | True when beta is nonzero. With beta 0, C is not read | `CEqualsD` |
| `alpha` | A host scalar | `UseScaleAlphaVec` |
| `workspace_bytes` | The runtime's cap of 128 MiB on the split workspace. An automatic split is taken as admitted | `WorkspaceCheck` |

The job record carries the list under `request_assumptions`, and the evaluation plan carries it too,
so the scope of a selection check is explicit. `models.outside_assumptions(request)` names the
assumptions that a request does not meet. Any tool can use it to refuse or flag such a request.

A selection check says nothing about a request outside the assumptions. Two examples show why. A
nonzero beta lowers the runtime's arithmetic intensity, because beta times C joins the flops and C
is read as well as written. A size near a band boundary of a MAC library can then go to the
neighbouring kernel. A padded leading dimension enters the 32-bit extent predicates.

A problem can state a request field, such as beta, a leading dimension or the workspace bytes. Such
a problem is evaluated as stated. The dispatch replay of an evaluated case uses this, as
[Run-time conditions](run-time-conditions.md) describes. A synthesis never passes a request field.

- A stated leading dimension or stride is kept as stated, zero included. An absent one is packed.
  Every stride assertion a kernel can carry reads the stated strides. The list of those assertions
  is pinned to TensileLite's `Contractions.ASSERT_DIM_MAP_PREDICATES`.
- With a stated workspace, the split workspace is counted as the runtime counts it in
  `requiredWorkspaceSizeGsu`, as whole tiles times the split. An automatic split, which is a
  `GlobalSplitU` of -1, is taken as the split that Origami's grid selection chooses at the
  compute-unit count the scorer ranks with. The runtime computes its own split at launch, and the
  two can differ, so the workspace the runtime requires for such a kernel can differ from the
  workspace the replay counts. Where Origami's split is the lower one, the replay counts less
  workspace and can admit a kernel that the runtime refuses for workspace. A Stream-K kernel never
  needs more workspace than it is given.
- Where the model cannot decide, it gives no verdict. It raises `ReplayUnavailable` and does not
  admit the kernel. A custom kernel and an unresolved split are examples.

## Rounds are not monotone

A later round is not always better than the round before it. Adding the failing sizes shifts both
the weights and the shortlist. The worst loss on the unseen sizes can rise in one round and fall in
the next, while the kernel count grows. The record keeps every round, so the path is visible.

## Related pages

- [Selection](selection.md) describes the shortlist, the losses and the selection that each round
  repeats.
- [Shape sampling](shape-sampling.md) describes the train, unseen, routing, final test and
  worst-case samples.
- [The floor of the size domain](size-domain-floor.md) describes the floor that the two floor checks
  test.
- [The dispatch replay](dispatch-replay.md) describes the dispatched kernel and the launch outcomes.
- [Scoring](scoring.md) describes the models behind every forecast.
- [The problem-type coverage check](coverage-check.md) describes how a job reports a floor that is
  not verified.
- [Run-time conditions](run-time-conditions.md) describes requests outside the assumptions and how
  an evaluation states them.
- [Overview](overview.md) says what a built library does and does not mean.
- [Statistics](statistics.md) explains how to read the numbers of a record.
- [The gfx1201 case study](case-study-gfx1201.md) reports the rounds of one build.
- The [API reference](../api-reference.md) documents the functions of these modules.
