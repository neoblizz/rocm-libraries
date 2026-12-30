# The legal kernel space

This page describes the set of kernels a zero-shot search can reach for one architecture, data type
and layout. It says which TensileLite parameters the search varies, which stay at one value and why,
how a target narrows the space, and what a job records about it. Read it before you change a
searched parameter, or when a library record holds a parameter value you did not expect. Where the
search starts in this space, and how it moves, is on
[Starting kernels and mutation](starting-kernels.md).

A library is built from one of two kernel families. An MI kernel uses the architecture's matrix
instructions. A MAC kernel uses vector multiply-accumulate instructions.

The space is implemented in [`genes.py`](../../advisor/zeroshot/genes.py), and each synthesis opens
its own space in [`synth.py`](../../advisor/zeroshot/synth.py). The code calls a searched parameter
a gene and the values one kernel has for them a genome. Records, reports and these pages say
searched parameter and parameter set. The terms table is in [Overview](overview.md).

## Parameter roles

TensileLite's parameter-space catalog lists every solution parameter the generator registers and the
keys a matrix instruction converts to. The catalog is built by
[`catalog.py`](../../../../tensilelite/tensilelite/Kintsugi/space/catalog.py) in the TensileLite
half of Kintsugi. Kintsugi gives each catalog parameter exactly one role. A parameter without a role
raises `Unclassified`, so a parameter that TensileLite adds fails a test until it is classified.

| Role | Meaning |
|---|---|
| searched parameter | The search varies it. One of the searched parameters in the next section sets it |
| pinned | It keeps one value, and the classification records the reason |
| excluded | It is not a kernel choice of a zero-shot search |

A parameter is pinned for one of these reasons.

- The registry's value is automatic, and the generator resolves it from the kernel's other
  parameters.
- The parameter belongs to a family that stays at the generator's default. The families are the loop
  layout, the cache modifiers, the LDS layout, the store path, addressing, the dispatch mapping, the
  Stream-K refinements, and the size and stride predicates.
- The parameter belongs to another request class. MX operands, structured-sparse inputs and fused
  all-to-all GEMM are not choices of a plain GEMM kernel.
- The parameter needs a hardware capability. The tensor data mover needs `HasTDM` and the GL2
  prefetch needs `HasGlobalPrefetch`, and TensileLite refuses a kernel that sets either on a target
  without the capability. Both stay off, which is the generator's default.
- The pin sets a value that is not the catalog default. `GlobalSplitU` is pinned to -1, and
  `ScheduleIterAlg` is pinned to 1 for MAC kernels. Both are explained under
  [From parameter set to kernel parameters](#from-parameter-set-to-kernel-parameters).

A parameter is excluded when it is not the search's to choose. The target (`ISA`) is set from the
architecture. A hand-written kernel name (`CustomKernel`) is never set, because a zero-shot search
reads no kernel sources and synthesizes every kernel. Debugging switches and the switch that
bypasses the generator's validation are left alone. The arithmetic-intensity band predicates are
written by the selection. `MacroTile` is a consistency check of the tile that the searched tile
parameters produce. The keys the generator writes from `MatrixInstruction` are outputs.

This command prints the role of every catalog parameter with its reason. With an architecture and a
data type it also prints the searched parameters that target takes, and with `--audit` it prints the
pin audit described below.

```
python3 -m kintsugi.advisor.zeroshot.genes [--arch A --type L [--audit]]
```

The number of parameters in each role changes when TensileLite registers a parameter. The command
lists every parameter with its role.

## Searched parameters

The table lists what the search varies. The family column says which kernels carry the parameter.
`mi` means MI kernels, `mac` means MAC kernels, and `both` means either family. The domain column
gives the rule that derives the values from the catalog. The values themselves are TensileLite's
registry, so the page does not repeat them. With `--arch` and `--type` the command above prints each
domain as the target takes it. It prints a domain of more than 64 values as its count and its two
ends.

| Searched parameter | Family | TensileLite parameter | Domain | Moves |
|---|---|---|---|---|
| `mi` | mi | `MatrixInstruction` shape | The shapes of TensileLite's tables for the type that the generator derives, the assembler accepts and Origami's profile knows | any other |
| `wt0`, `wt1` | mi | wave tile | Positive integers. The catalog lists no registry, so the generator and the kernel writer bound the tile per kernel | catalog `wave_tile` |
| `wg` | mi | wave group | Wave grids whose thread count the `WorkGroup` registry lists | catalog `wave_group` |
| `tt0`, `tt1` | mac | `ThreadTile` | The side lengths of the registry's tiles | catalog `wave_tile` |
| `wg` | mac | `WorkGroup` thread grid | The registry's grids | catalog `wave_group` |
| `lsu` | both | `WorkGroup[2]` (`LocalSplitU`) | The third entries of the registry's work groups | adjacent |
| `du` | both | `DepthU` | The registry's explicit values | catalog `scale` |
| `pgr` | both | `PrefetchGlobalRead` | Every value the registry lists | adjacent |
| `lds1` | mi | `1LDSBuffer` | 0 or 1 | any other |
| `sk` | both | `StreamK` | 0, 3, 4 or 5 | any other |
| `grvw` | both | `GlobalReadVectorWidthA/B` | For `mi`, 0 or one of the registry's explicit widths. 0 leaves the width to the generator, which picks the widest legal one. For `mac`, the explicit widths | adjacent |
| `vw` | mac | `VectorWidthA/B` | The registry's explicit values | adjacent |
| `gate` | mac | `AssertSizeGreaterThan` | 0, 1, 2 or 4 macro tiles per side | adjacent |
| `dtl` | both | `DirectToLds` | Every value the registry lists | any other |
| `dtva`, `dtvb` | both | `DirectToVgprA`, `DirectToVgprB` | off or on | any other |
| `swap` | both | `SourceSwap` | off or on | any other |
| `subtile` | both | `UseSubtileImpl` | off or on | any other |
| `tlds` | both | `TransposeLDS` | Every value the registry lists. -1 is automatic | any other |
| `ldstr` | both | `LDSTrInst` | off or on | any other |
| `dual` | both | `UseDualFMAC` | off or on | any other |

The moves column names how mutation changes the parameter.
[Starting kernels and mutation](starting-kernels.md#mutation) describes each policy.

The feature parameters are `sk`, `lsu`, `dtl`, `dtva`, `dtvb`, `swap`, `subtile`, `tlds`, `ldstr`
and `dual`. A feature parameter turns a kernel feature on or picks its variant. Whether a target
takes each value is found by asking TensileLite, as [What a target takes](#what-a-target-takes)
describes.

## From parameter set to kernel parameters

An MI parameter set becomes one flat list of nine numbers,
`MatrixInstruction = [*shape, 1, wt0, wt1, wg0, wg1]`. The first four are the instruction shape. The
entry after the shape is the block factor. It is 1, as for every shape Origami's hardware profiles
list. A parameter set that names no shape uses the one the mode probe chose. [Legality](legality.md)
describes that probe.

The Stream-K parameter `sk` selects how the kernel divides its work.

- `sk = 0` is a data-parallel kernel. It sets `GlobalSplitU = -1`, the runtime's automatic split.
- `sk = 3` is Stream-K with a static grid, `sk = 4` uses a dynamic work queue, and `sk = 5` is the
  hybrid of both. Each sets `StreamK` and omits the split.

MAC kernels also set `ScheduleIterAlg = 1`, because the generator refuses its default for a kernel
without a matrix instruction.

A MAC parameter set with `gate > 0` adds a size predicate. With macro tile sides `MT0 = tt0 * wg0`
and `MT1 = tt1 * wg1`, the kernel carries
`AssertSizeGreaterThan = {0: gate * MT0 - 1, 1: gate * MT1 - 1}`. The kernel is then admitted only
at sizes of at least `gate` macro tiles per side.
[Starting kernels and mutation](starting-kernels.md#why-mac-kernels-carry-size-predicates) explains
why.

`GlobalSplitU` is pinned to -1 for every kernel that is not Stream-K. The runtime sizes the split to
each request's grid and to the device's compute units. A stored split is one value for every size a
kernel serves. Origami's runtime ranking does not read a stored split. The MAC roofline does read it
and prefers a fixed split above 32 at some sizes. That preference is not followed, and
[The pin audit](#the-pin-audit) says why.

## Legality

A candidate is legal when TensileLite derives it and its kernel writer generates it. The assembler
is asked about each feature value on the target, as the next section describes. Kintsugi adds no
rule of its own and does not pass candidates through the library loader.

The search varies the thread tile and the vector width of a MAC kernel independently, so it relies
on TensileLite to refuse the pairs that do not work. TensileLite refuses a MAC kernel whose thread
tile is not a multiple of its vector width. That rule is a separate TensileLite change that Kintsugi
depends on. [Legality](legality.md) says what such a kernel computes and what the oracle does
without the rule.

Only the written library goes through TensileLite's library loader and through TensileLite's logic
check. Either can refuse a kernel that the generator derived, which is a disagreement inside
TensileLite. Two cases are known, and each has a fix that is a separate TensileLite change that
Kintsugi depends on.

- The loader derives each kernel again from the state the library stores. For a kernel with a
  transposed global load, which `DirectToVgprA` or `DirectToVgprB` gives on some targets, the second
  derivation can invalidate the kernel or exchange its two load counts. The fix makes the loader
  derive such a load from the count the kernel was given.
- The search varies the wave group and `LocalSplitU` independently. Together they can give a work
  group that the `WorkGroup` registry does not list, and the logic check rejects a library with such
  a kernel. The fix makes the generator refuse a derived work group that the registry does not list.

When the loader invalidates a selected kernel, the library is written without that kernel, the
record names it under `withdrawn_by_loader`, and the selection check fails. When the logic check
rejects the library, the library is not published and the outcome of its record is `failed`.
[Publishing](publishing.md) describes both checks.

## What a target takes

A registry lists values for every architecture at once. Kintsugi asks TensileLite and the assembler
which of them a target takes. After the mode is chosen, the synthesis opens its space in these
steps.

1. Each matrix-instruction shape of TensileLite's tables other than the one the mode probe chose
   gets one verdict. The checks run in order. TensileLite must derive a kernel of the shape, the
   assembler must take it, and Origami's profile must be able to rank it. A legal shape without a
   latency in Origami's profile is recorded as `unranked` and is not searched, because its kernels
   would have no score. Ranking such shapes is the scorer's decision.
2. The synthesis samples the grid of starting kernels and keeps the legal kernels of the sample.
   Each value of each feature parameter is requested on eight of them. A value is searched when a
   kernel carries it and the assembler accepts such a kernel.
3. A value that none of the eight takes is requested again on every legal kernel of the sample,
   because a feature can need a deep loop or a wide tile.
4. A value that is not taken after that is requested together with the first value that each of the
   other features takes, then on each of the other instruction shapes, then with both. A value taken
   that way is kept, and its starting kernels carry those companions. The subtile implementation is
   an example. Without persistent execution TensileLite takes it only with a split of 1, which no
   data-parallel kernel of this space has, so it is taken together with a Stream-K mode. On a target
   where the assembler refuses its kernel of one instruction shape, it is taken on another shape.
5. Only then is a value recorded as not taken, with TensileLite's reason. The reason is one of four.
   TensileLite refused the value, dropped it silently, derived the kernel the default gives, or
   generated a kernel that the assembler refused.
6. A value is marked `fragile` when the assembler takes some of its kernels and refuses others.
   Every later candidate that carries a fragile value is assembled, and is refused if the assembler
   refuses it.
7. A searched parameter that a required setting takes out of the search is not probed. Its domain is
   recorded as the required value. A `StreamK` requirement does this. A `UseDualFMAC` requirement
   leaves the search as it is, so `dual` is probed as in a build without the requirement, and the
   record states the required value next to the domain.

The record of the space keeps each verdict with TensileLite's own words, so a reader can see why a
value is not searched on a target.

## The pin audit

A pin is a claim that no other value is worth searching. The audit tests that claim against the cost
model. It sets the other registry values of each pinned parameter on two legal starting kernels,
scores the kernels TensileLite derives at a spread of the training sizes, and reports one verdict
per value. The conditions are tested in the order of the table, and the first one that holds is the
verdict.

| Verdict | Condition |
|---|---|
| `refused` | TensileLite derives neither kernel with the value |
| `same kernel` | Every kernel TensileLite derives is the kernel the pinned value gives |
| `blind` | TensileLite derives another kernel, and the model gives it exactly the pinned value's utility at every sampled size |
| `never better` | The utilities differ, and at no sampled size is the other kernel's utility more than 0.1 percent above the pinned value's |
| `better somewhere` | At some sampled size the other kernel's utility is more than 0.1 percent above the pinned value's. The model would rank this value, so the pin costs something |

A sixth verdict, `crashed`, means that TensileLite died on the value. The command tries each value
in a child process, so a crash inside TensileLite's native code becomes a verdict and does not end
the audit. Where a registry lists more than eight other values, the audit tries a spread of eight.
`GlobalSplitU` is such a registry. The audit is therefore sampled evidence about the model.

Two properties of the space follow from the audit.

- `TransposeLDS` and `LDSTrInst` are searched parameters because of it. Origami reads the LDS layout
  and ranks `TransposeLDS = 2` above the automatic layout at some sizes. It also reads the LDS
  transpose-read instruction and ranks it above the plain read where the target has it.
- Two preferences of the MAC roofline are not followed. The roofline counts a fixed `GlobalSplitU`
  above 32 as that many concurrent workgroups, while its automatic split stops at 32. It also
  charges a compute unit's whole resident set to a launch of one tile, so a `MaxOccupancy` of 1
  looks faster at small sizes. Both follow from how the model counts. No measurement supports
  either, so both pins stand.

Two tests hold these results. One, on a type with MI kernels, fails if a pinned parameter that the
model reads gains a value that Origami ranks higher. The other, on a type with MAC kernels, fails if
the roofline prefers a pin other than the two above.

## Cost-model coverage

Every solution field that a cost model reads must be accounted for. A test collects the fields read
by three sources. They are the scorer binding, `shared/origami/edit_delta/bindings.cpp`, the
function `scoring.runtime_fields`, which prepares a solution's fields for the scorer, and
TensileLite's `ExecutionPolicy.py`. Each field must be a searched parameter, a pin with a reason of
its own, a field derived from such parameters, or bookkeeping that the scorer reads from a stored
solution. The macro tile is a derived field, and the solution index is bookkeeping. A field that the
binding starts reading fails the test until it is classified.

The binding belongs to Origami's `edit_delta` scorer, which is a separate Origami pull request that
Kintsugi depends on. In a tree without that directory the test that reads the binding is skipped.
[Scoring](scoring.md#the-scorer) describes the scorer.

## Kernels the cost model cannot tell apart

Some searched parameters change the kernel without changing anything the model reads. Kernels whose
latency, admission, launch outcome and utility agree at every training size, and that have the same
macro tile, loop depth and occupancy, form one class.

The search uses the first-derived member of a class. Only that member enters the archive, the
shortlist and the selection, so the search does not depend on which variants of a kernel exist.

The library holds the preferred member of the class. That is the member with the fewest feature
parameters away from their preferred value. The swap is made on the training sizes, before the final
test sample is evaluated, so that sample cannot change the library.

The preferred value of a feature parameter is the generator's default, with one exception.
TensileLite's registry documents the dual-issue form (`UseDualFMAC`) as twice the FMA issue rate.
Where the target takes it, every starting kernel therefore requests it. The generator keeps it where
it applies, which is a plain fp32 MAC kernel with even thread tiles on a target whose assembler has
the dual-issue instruction.

Each library record lists the classes whose members differ in a searched parameter. The preference
is a prior that no measurement backs.

## Required kernel parameters

A build can require a value of `StreamK` or `UseDualFMAC`. [Required settings](required-settings.md)
describes how a build states them.

- A `StreamK` requirement shapes the search. The value is set on every candidate, and mutation
  leaves the parameter alone.
- A `UseDualFMAC` requirement is on a parameter no cost model reads. It is set on every request and
  leaves the search as it is. The build with `UseDualFMAC = 0` therefore holds the kernels of the
  build without the requirement, minus the dual-issue form. A test compares every selected parameter
  set.
- A kernel that TensileLite derives without a required value is refused at admission.

## What the job records

Each library record (`record_<layout>.json`) holds the space under `search_space`, with schema
`kintsugi.zero-shot-search-space/1`. It holds every searched parameter with its domain, its moves
and its probe verdicts, the fingerprints of the catalog and the generator, and two summaries.

- `usage` counts, per feature value, how many legal and how many selected kernels requested it, and
  how many carry it as TensileLite derived them. The two differ where TensileLite drops or settles a
  request.
- `blind` counts the classes the model could not tell apart, by searched parameter.

The job summary carries the searched parameters and the selected usage per library, and each kernel
record lists its `features`.

A record can say `genes` and `kintsugi.zero-shot-genes/1` in place of these names. They mean the
same content, and [`names.py`](../../advisor/zeroshot/names.py) reads such a record under the names
on this page. The [API reference](../api-reference.md) documents the functions of these modules.

## Related pages

- [Starting kernels and mutation](starting-kernels.md) describes where the search starts in this
  space and how it moves.
- [Legality](legality.md) describes TensileLite as the legality oracle and the probe that picks the
  mode.
- [Scoring](scoring.md) describes the cost models that rank the kernels of the space.
- [Selection](selection.md) describes how the search and the selection use the classes of equal
  kernels.
- [Required settings](required-settings.md) describes the settings that pin a searched parameter.
- [Helper processes](helper-processes.md) describes the processes that derive and assemble
  candidates for the probe of the space.
- [Overview](overview.md) has the terms used on this page.
