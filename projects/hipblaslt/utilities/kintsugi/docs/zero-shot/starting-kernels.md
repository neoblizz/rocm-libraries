# Starting kernels and mutation

This page describes where a zero-shot search starts in the [legal kernel space](kernel-space.md) and
how it moves from there. It covers the grids of MI starting kernels and MAC starting kernels, the
reasons some starting kernels carry size predicates, and the mutation that produces new candidates.
An MI kernel uses the architecture's matrix instructions, and a MAC kernel uses vector
multiply-accumulate instructions. Read this page when a size has no kernel, or before you change
what the search starts from.

The starting kernels are enumerated from TensileLite's parameter registry. No existing library or
kernel source is read. The grids and the mutation are implemented in
[`genes.py`](../../advisor/zeroshot/genes.py). Their placement for one synthesis is in
[`synth.py`](../../advisor/zeroshot/synth.py). The code calls a starting kernel a seed.

## MI starting kernels

An MI search starts from two grids.

The wide-read grid has 640 parameter sets. The wave tile takes each of 1, 2, 4 and 8 on both sides.
The wave group takes each of the eight grids with 1, 2 or 4 waves a side and at most eight waves in
total. `DepthU` takes 16, 32, 64, 128 and 256. `PrefetchGlobalRead` is 2, and the read width is left
to the generator.

The narrow-read grid has 192 parameter sets. The wave tile takes 1 and 2 on both sides, the wave
group takes the same eight grids, `DepthU` takes 16, 32 and 64, and `grvw` takes 1 and 2. A narrow
read is `grvw` elements of each operand, raised to a whole number of bytes. One 4-bit element is
half a byte, which TensileLite refuses, so a read of one such element becomes a read of two. A
narrow read also narrows a read width that an MX rule pinned.

A synthesis places the narrow-read starting kernels at the smallest depths of the grid that hold one
call of its matrix instruction. An instruction that sums 128 of K per call derives no kernel at a
depth of 16, 32 or 64, because the loop would have no iteration. Its narrow-read starting kernels
therefore sit at 128 and 256. The third depth has no place and is left out, so 128 narrow-read
starting kernels remain.

A third group covers sizes that need a kernel that is both narrow-read and persistent. A leading
free size below a kernel's global read width is refused by that kernel, so a leading free size of 1
needs a kernel that reads one element at a time.
[Why narrow-read kernels exist](#why-narrow-read-kernels-exist) says in which layouts M or N is such
a size. A launch grid above the host's work-item limit needs a persistent kernel, which in this
space is a Stream-K kernel. The kernels with the narrowest reads serve every size that has both
properties.

The synthesis therefore takes at most eight of the narrowest-read kernels that the starting kernels
derive, spread evenly over them, and requests each of them in every Stream-K mode the target takes.
Each mode is set on the kernel as it is. Where the probe of the space took the mode only together
with companions, the mode is also requested together with them. That probe ran on wide-read kernels,
and a narrow-read kernel might not need the same companions or might not take them. The library
record counts these requests under `narrow_read_starting_kernels`.

The floor of the size domain does not change the starting kernels. Its requests include every
starting kernel, exactly as the search requests it.
[The floor of the size domain](size-domain-floor.md) describes those requests.

## MAC starting kernels

A MAC search starts from 1,680 parameter sets. The thread tile takes each of 2, 4, 8 and 16 on both
sides. The work group takes ten thread grids of whole waves, square and skewed, with 128 to 512
threads. `DepthU` takes 8, 16 and 32. The read width `grvw` takes 1 and 4, and the vector width `vw`
equals it. `PrefetchGlobalRead` is 1.

A thread tile of at least 8 on both sides is also requested with each size gate, which is the `gate`
parameter with 1, 2 and 4 macro tiles per side. Smaller tiles carry no gate.

## Feature starting kernels

Mutation alone would reach a feature value late. Each feature value the target takes is therefore
set on 32 legal starting kernels, spread evenly over them, together with the companions it needed in
the probe.

A feature with a preferred value is handled the other way round. `dual` is the one such feature.
Where the target takes the preferred value, every starting kernel requests it, and the other value
gets starting kernels of its own. A request does not make a kernel that carries the value. The
generator drops the dual-issue form where it does not apply, and a required setting for
`UseDualFMAC` is set on every request and takes precedence.

## Why narrow-read kernels exist

The runtime predicates `LeadingFree0SizesGreaterOrEqual` and `LeadingFree1SizesGreaterOrEqual`
refuse a leading free size below the kernel's global read width, and the generator picks the widest
legal width by default. M is a leading free size in the NN and NT layouts, and N is one in the NT
and TT layouts. A kernel with the default read therefore refuses the smallest values of M or N in
those layouts. A library that holds only such kernels has no kernel for those sizes, and the runtime
finds no solution for them. This is why the read width is a searched parameter. The
[gfx1201 case study](case-study-gfx1201.md) reports a build that had no solution for sizes with M or
N of 1 before the search had narrow-read kernels.

## Why narrow-read kernels carry a size predicate

Origami's analytical latency does not read the global read width. A narrow-read copy of a large tile
therefore ties with the wide-read one, and the runtime's tie-break cannot tell them apart. The
runtime could then dispatch the narrow-read copy at a large size, where its narrow reads make it
slow.

A narrow-read kernel therefore carries
`AssertAnySizeLessThan = {leading index: 16 // max(bytes_a, bytes_b)}`, where `bytes_a` and
`bytes_b` are the element sizes of the operands. The predicate confines the kernel to sizes too
small for a 16-byte read.

## Why MAC kernels carry size predicates

The runtime hands Origami a kernel without a matrix instruction as a dot2 config, and Origami's
feasibility check rejects that config at every size with M above 2. Origami orders rejected kernels
by tile intensity, so at those sizes the runtime launches the admitted kernel of highest tile
intensity. Without a predicate, a library's largest tile would run at every such size, including
sizes where it leaves most of the tile idle.

A size predicate keeps a large tile off the sizes it would leave idle, so the runtime falls through
to a smaller tile there. The `gate` parameter writes that predicate, as
[The legal kernel space](kernel-space.md#from-parameter-set-to-kernel-parameters) shows.
[The dispatch replay](dispatch-replay.md) describes the runtime's ranking.

## Model blind spots become runtime predicates

The two cases above follow one design rule. A blind spot of the cost model is encoded as a runtime
predicate on the kernel. It is not handled by a heuristic inside the selection. The runtime then
enforces the same restriction that the selection assumed.

## Mutation

A new candidate is a copy of an existing parameter set with one or two searched parameters moved.

- One parameter moves with probability 2/3 and two with probability 1/3. Each is drawn uniformly
  from the searched parameters the target takes. Two draws can pick the same parameter, and an
  offspring can reproduce its parent.
- A parameter moves by the policy in the moves column of the
  [searched parameters table](kernel-space.md#searched-parameters). The policies are below.
- Every move also includes the next registry value on each side, so every value of a domain can be
  reached from the starting kernels. A test walks the moves over each registry.
- Wave tiles and wave groups have no table to end at. A move past what the target allows is refused
  by the generator or by the kernel writer.
- The legality oracle checks every offspring. A refused offspring is only counted.
- A searched parameter that a required setting pins does not move.

| Policy | Neighbouring values |
|---|---|
| any other | Every other value of the domain |
| adjacent | The next lower and the next higher value of the domain |
| catalog `scale` | Half, three quarters, one and a half times and twice the value, where the registry lists the result |
| catalog `wave_tile` | Along one side of the tile, half the value, the value minus 1, the value plus 1 and twice the value |
| catalog `wave_group` | A side halved or doubled, the two sides exchanged, and one side halved while the other doubles |

The three catalog policies are the probe policies that the TensileLite half of Kintsugi defines in
`structural_parameters.json`. The structural planner uses the same policies.

## Related pages

- [The legal kernel space](kernel-space.md) describes the searched parameters, their domains and
  what a target takes.
- [The floor of the size domain](size-domain-floor.md) describes how the starting kernels bound the
  sizes a library can serve.
- [The dispatch replay](dispatch-replay.md) describes the runtime ranking that the size predicates
  steer.
- [Selection](selection.md) describes the MAP-Elites search that mutates the starting kernels.
- [Structural planner](../planner/structural-planner.md) describes the catalog policies in the
  TensileLite half.
