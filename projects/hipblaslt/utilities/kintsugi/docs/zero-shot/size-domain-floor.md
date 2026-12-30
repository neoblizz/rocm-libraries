# The floor of the size domain

This page describes how Kintsugi finds sizes that no kernel derived for a library serves, and how
those sizes leave the library's size domain. It states the standard of evidence the floor is held
to, the requests that are sent to the generator, and what the record keeps. Read it when a record
says `no kernel` for a size, or when a selection check fails with a reason that starts
`size domain:`.

The floor is implemented in [`floor.py`](../../advisor/zeroshot/floor.py). The domain it changes is
described in [Shape sampling](shape-sampling.md). This page uses the terms MI kernel, for a kernel
that uses the architecture's matrix instructions, and MAC kernel, for a kernel that uses vector
multiply-accumulate instructions.

## Why a floor exists

The hipBLASLt API accepts sizes that no kernel TensileLite derives for a library can serve. Two
kinds of size predicate that TensileLite attaches to a kernel decide this.

- A leading free size must be at least the kernel's global read width. The predicates are
  `LeadingFree0SizesGreaterOrEqual` and `LeadingFree1SizesGreaterOrEqual`.
- The operands must lie within the kernel's 32-bit buffer offsets. The predicates are
  `BufferLoadOffsetLimitCheck` and `BufferStoreOffsetLimitCheck`. A kernel carries each of them only
  when it uses buffer loads or buffer stores, which is why the floor asks whether a kernel without
  them derives.

Both kinds only grow with the read width, `DepthU` and the macro tile. The kernels with the
narrowest reads, the shallowest loop and the smallest macro tiles therefore refuse the fewest sizes.
A size that all of those kernels refuse is refused by every kernel that asserts at least as much.
The floor leaves such a size out of the library's domain. It is never sampled, and the record says
why.

## What the floor is

The floor is a short list of floor kernels. The floor leaves a size out of the domain only when
every floor kernel refuses it. The index limits and the memory budget leave sizes out on their own,
as [Shape sampling](shape-sampling.md#the-size-domain) describes. Every kernel derived in the
recorded requests asserts at least as much as one of the floor kernels, so none of those kernels
serves a size that all floor kernels refuse.

Kintsugi restates no rule of the generator and lists no size by hand. It sends requests to the
generator and reads the answers. The requests are made once the mode is chosen, the search space is
open and the starting kernels are placed. They go to the oracle of the problem type the library is
published with.

The floor kernels are the least of the kernels derived in the recorded requests. They are not the
least of every kernel TensileLite could derive. The next section says what the floor may claim on
that basis.

## The standard of evidence

The floor is held to five rules. The code calls them E1 to E5.

1. Every exclusion rests on requests that were sent to the generator. Each answer is kept with its
   request. The evidence record is written from the answers after the last request, whatever the
   order of the requests. It holds the counts and the generator's refusal texts. For a read that
   leaves sizes out, it holds the refusals of the widths below the least one derived.
2. The requests come from six passes, which [The requests](#the-requests) describes. Four of the
   passes build their requests from what has been derived so far, by rules that are the same for
   every library. All requests go to the oracle of the published type.
3. A pass that runs out of its request budget claims nothing about its field. The floor then takes
   the least value the field can have, which is a 1 x 1 tile or a read of one element. A floor built
   before the starting kernels are placed claims nothing about reads, tiles and depth. A synthesis
   places them first. The least read of an operand is claimed only where a family whose reads were
   requested attains it.
4. All derived kernels form one collection. [One collection](#one-collection) explains this.
5. The library must be published as the problem type that the floor's requests used. A library
   published as another type fails its selection check, because no request used that type. The two
   types are compared by their resolved fields and not by their names.

## The requests

The requests come in six passes. On this page a kernel family is one matrix-instruction shape. A MAC
library has one family, that of its starting kernels. The reference of a family is its first kernel
that derives and assembles.

### Starting kernels

This pass requests every kernel the search starts from, with the search's own request. No starting
kernel can then be below the floor.

### Reads

This pass looks for narrower reads, for each operand and each family. It requests every registry
width below the least width the family derives. A width is requested alone first. Where no kernel
derives it alone, it is requested together with every registry width of the other operand.

Each width is requested on four sets of kernels.

- Every kernel of the family that was tried and derives.
- The family's reference.
- The family's smallest-tile kernels. These are the first kernel derived for each of its smallest
  tile pairs, with the reads its request named.
- For an operand whose read bounds a size, every kernel that the family's narrow-read starting
  kernels are placed on.

### Tiles

This pass looks for smaller macro tiles, for each family, on the family's reference. The reference
is requested with the generator's default read widths. A MAC parameter set names its read widths, so
a MAC reference is requested with those.

The pass requests every pair of tile and group products from 1 x 1 up to the reference's pair, and
at least up to 4 a side. A pair that is above a pair already derived is skipped, because it cannot
lower the floor. Each pair is requested in every factorization into tile and group that the search
space admits.

Each request is made at the reference's depth and at twice that depth. If neither derives a kernel,
the request is repeated at every depth of the lattice of starting kernels and at every registry
depth below the lattice, until one derives. The lattice runs from 16 to 256 in octaves for MI
kernels and from 8 to 32 for MAC kernels.

At each depth the request is first made unchanged. If it derives no kernel, it is repeated with the
family's least reads that are narrower than the reads its kernels have by default, each alone and
both together.

### Depth

This pass looks for a shallower loop, for each family. It first requests the powers of two below the
least depth the family derives, until one derives. These requests use the tiles of the lattice of
starting kernels, with the smallest groups the search space admits and with the reference's groups,
at every prefetch value the starting kernels carry and at the reference's.

It then requests every registry depth below the least, until one derives. These requests are made on
the smallest-tile kernels with their original requests, on the reference and on the lattice kernel
found. They are also made on the first of those with the reads of the tiles pass.

### Buffers

A kernel without buffer loads or without buffer stores does not carry the matching offset check, so
this pass finds out whether such a kernel derives. The generator ties buffer loads to the
prefetching read path, and buffer stores to the split and to persistent execution.

The pass uses the kernels of the reads pass, except the starting kernels. `BufferLoad` off is
requested on the kernel at each `PrefetchGlobalRead` of 0, 1 and 2. `BufferStore` off is requested
on the kernel with its own split, with `GlobalSplitU` of 1, and as a persistent kernel. That is six
requests per kernel, and all six are made.

### Families

This pass decides which instruction shapes are families. It requests every instruction shape of the
generator's tables for the types, whether the search ranks the shape or not. Each shape is requested
on its probe kernel, on the kernel an MX plan assembled, and on the other kernels the coverage probe
tries. The assembler is given the kernels that derive, in that order, until it takes one.

A shape is not a family in two cases only. In the first, the first refusal comes from the
generator's instruction tables, or comes from the assembler and is about the instruction itself. In
the second, none of the shape's kernels both derives and assembles.

### How a request is formed

A request holds the parameter values of a parameter set after the library's pins are applied. What a
pass names beyond the parameter set is set after the pins. That is a read width, a buffer turned
off, and the split of 1 in a request without buffer stores. A kernel derived that way can lack a
pin. It counts all the same, because counting it can only lower the floor.

The prefetch of a request without buffer loads and the persistent mode of a request without buffer
stores are searched parameters of the parameter set in the request. They follow the pins like any
searched parameter.

### Rounds

The reads, tiles, depth and buffers passes build their requests from what has been derived so far,
so one pass can open requests for another. The four passes are run again until a round makes no
request that was not made before. Each list is then complete for the kernels the floor is built
from. If that takes more than 8 rounds, the floor claims nothing about reads, tiles and depth.

## One collection

The kernels that the floor's requests derive are not the only kernels known when the floor is built.
The search's oracle and the floor's oracle have already derived kernels for the mode probes and for
the probes of the search space, and an oracle keeps every answer it gave. All of these kernels
count, whichever step requested them. A kernel of the search's type is not a kernel of the published
type, but counting it can only lower the floor.

These kernels join once the floor's own requests have settled. Each is compared with the floor of
those requests, and the passes run again where one joins. The floor kernels are built once, from all
of the kernels, after the last request. No floor is returned that is above one of them.

Each derived kernel is judged on its own, when the floor is built and again at the check after the
search. A kernel that is below the floor and that the assembler refuses does not count as a kernel,
and the record keeps the first 300 characters of each such refusal with the kernel's fields. A whole
shape is ruled out by its name only where the assembler does not have the shape's instruction. A
kernel that the library publishes always counts as a kernel.

The same collection is checked again after the search.
[The round loop and the selection check](selection-check.md#floor-checks) describes that check. It
compares every kernel the two oracles derive afterwards, scored or not, and every kernel the library
publishes, with the floor. A kernel that asserts less than every floor kernel fails the selection
check. The job then reports what the floor leaves out as unverified, as
[The problem-type coverage check](coverage-check.md) describes.

The domain is not widened after a breach. Its four samples were drawn before the search started, so
a domain widened afterwards would hold sizes that none of them tried.

## The limit of the evidence

The limit is part of the standard. Some kernels derive only for a combination of searched parameters
that the requests above do not cover. Such a combination is one of these.

- A tile at a depth that is neither on the lattice of starting kernels nor below it.
- A read on a kernel that no family was tried on and that no starting kernel is placed on.
- A starting kernel that derives only for reads the search does not request.

Such a kernel is not excluded by evidence, and it can assert less than every floor kernel. When a
search derives a kernel that no floor kernel bounds, the check after the search fails the selection
check, unless the assembler refuses that kernel. A kernel that the library publishes always counts.

A wider enumeration costs too much. Requesting each smaller tile at every registry depth would take
42,000 to 160,000 requests for a library of a 4-bit type, and every synthesis would pay that.

The search pays nothing a second time for its starting kernels, because the oracle keeps each
answer. A build with required epilogue features is the exception. Its floor's requests use the
planned published type, and its search derives the starting kernels again under its own type.

## Floor kernels

The record lists the floor kernels under `sizes.floor.kernels`. For each kernel family the list
holds the family's shallowest loop with every macro tile derived for it. The list is kept minimal,
so a kernel that asserts at least as much as another is dropped. More than one tile can remain. For
some libraries TensileLite derives a 16 x 32 tile and a 32 x 16 tile and no 16 x 16 tile.

All floor kernels carry the same buffer flags. Where a read bounds a size, they carry the least read
of all families. The evidence keeps each family's own least reads. It also says, per buffer, whether
the oracle of the published type derived a kernel without that buffer. The flag of the floor kernels
is off as well when only a kernel of the search's type derives without it.

Three cases involve more than one family.

- A size that only an unranked shape serves stays in the domain and shows as uncovered. Origami
  cannot rank such a shape, so the search does not use it. The evidence names the family with the
  verdict the search gave the shape. The shapes that are not families are listed with their
  refusals.
- A MAC library whose type also has an MI kernel that TensileLite derives and the assembler takes
  has no floor. The MAC kernels do not bound the MI kernels, so nothing is claimed, and a note of
  the record says so.
- An MI library whose type also has MAC kernels counts the MAC kernels an oracle derived. A
  synthesis probes 24 of them. They are kernels of the type and form a family of their own, so the
  floor is at or below them. That family is not enumerated.

## How the floor changes the domain

The narrowest read of an operand whose leading size is free raises the lower bound of that axis in
`sizes.box`. Nothing else in the box moves. The upper ends stay those of the domain without the
floor, also under the caps of the evaluation sizes. If the upper ends were projected through the
floor, they would cut off sizes that a kernel serves, such as K = 0 with a raised N.

The Sobol draws take this into account. In a domain with a floor, each axis is drawn up to where it
ends with the other sizes at their least. The box keeps upper ends that those least sizes might not
reach. A batched part of the [batch marginal](shape-sampling.md#the-batch-marginal) is drawn up to
where each axis ends beside those least sizes and the least batch count of the part. A domain whose
least size does not fit, and that holds only epilogue sizes, has no such draw.

`shapes.outside_reason` answers `no kernel: <predicate>` for a size that every floor kernel refuses.
It needs only the recorded JSON. It evaluates the packed size with the one implementation of the
runtime predicates, which is in [`models.py`](../../advisor/models.py).

A domain with a floor refuses exactly two kinds of size. It refuses what the same domain without the
floor refuses, for the same reason. A size above an upper end of the box, or past the index limits
of the API, keeps the box's reason. It also refuses what every floor kernel refuses. It refuses
nothing else.

The floor has four more properties.

- With required epilogue features, the published type is the search's type plus the patterns that
  shipped logic carries. TensileLite refuses a kernel without buffer loads for a bias, for example.
  [Required settings](required-settings.md) describes the required epilogue features.
- A library without a legal reference kernel has no floor.
- A floor that asserts nothing leaves the domain unchanged, key for key, and every sample with it.
- The floor is built before the search and does not read what the search then finds.

## How the floor changes the strata

The boundary strata of [Shape sampling](shape-sampling.md#boundary-strata) start at fixed corners,
and a floor can raise the least size above a corner.

- A stratum whose lower corner is below the least size a kernel reads is drawn from that size
  instead. The primes of `prime` are drawn from the first prime at or above it.
- A tiny value below the least size is named in `sizes.excluded_strata`, for example as
  `tiny_n = 1`, and is passed over. The stratum keeps its count on the other values.
- If the first value left is itself excluded, the tail is named from that value, for example as
  `tiny_n >= 4`. It is not named as the whole stratum, because the values passed over have their own
  reason.
- With a floor, a stratum can start at a corner that exceeds a limit, while the stratum's own corner
  fits the domain without the floor. The floor alone then keeps the stratum out. Its recorded reason
  is the floor's, `no kernel: <predicate>`, and not the limit's.
- The `epilogue_only` stratum is judged at K = 0, where its sizes are, and its ranges are taken
  there. A and B are empty at K = 0, so the stratum reaches sizes that the least positive size with
  a raised M or N would cut off.

The `prime` stratum has a rule of its own. A floor that raises no least size above 2 changes
nothing, because 2 is the least prime. Every side keeps the common ceiling of the stratum and the
draws of the random generator, as in a domain without a floor. Where a least size is above 2, the
primes are drawn one side after another. Each is drawn from its least size up to where its side
ends, given the primes already drawn and the least primes of the sides still to come. The upper end
is at most 16,383 for a side whose least size is above 2, and the common ceiling for another side.
Every triple then fits whenever the least one does.

## What the record keeps

`sizes.floor` in the library record holds three things.

- `kernels` is the list of floor kernels.
- `no_kernel` lists the sizes left out in plain words. One kind of entry is a leading size below the
  narrowest read. The other is the one offset condition the domain applies, which is that every
  floor kernel fails a 32-bit buffer offset check, on the load of A or B or on the store of D. Each
  entry has its rule, TensileLite's own words for why no kernel asserts less, and `api: accepted`.
- `evidence` holds the requests and the refusals.

The floor claims that the sizes it leaves out have no kernel. The selection check tests the other
direction. A derived kernel that no floor kernel bounds field by field is listed in
`selection_check.floor_breaches` and fails the selection check. So does a library published as
another type than the one the floor's requests used. A selection check that fails this way says that
the sizes left out might have a kernel.

## Related pages

- [Shape sampling](shape-sampling.md) describes the size domain, the strata and the splits.
- [The round loop and the selection check](selection-check.md) describes the two floor checks after
  the search and says when a floor is verified.
- [Starting kernels and mutation](starting-kernels.md) describes the starting kernels and the
  lattice that the requests refer to.
- [The legal kernel space](kernel-space.md) describes the searched parameters and the pins.
- [The problem-type coverage check](coverage-check.md) describes how a job reports the sizes behind
  a floor that is not verified.
- [Required settings](required-settings.md) describes the required epilogue features.
- [Limitations](limitations.md) says what the floor does not establish.
- The [API reference](../api-reference.md) documents the functions of the module.
