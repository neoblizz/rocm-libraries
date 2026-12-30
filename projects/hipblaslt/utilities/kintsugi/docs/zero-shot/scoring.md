# Scoring

This page describes how a zero-shot build scores a kernel at a size. It covers the utility every
later stage works with, the scorer that supplies Origami's latency, the device profile a job ranks
on, and the roofline that scores MAC kernels. Read it when you need to know where a score comes
from, which device it assumes, or what a build needs from the scorer.

A build uses two cost models, one per kernel family. An MI kernel uses the architecture's matrix
instructions, and it is scored with the Origami latency that the hipBLASLt runtime ranks kernels by.
A MAC kernel uses vector multiply-accumulate instructions, and it is scored with the advisor's
roofline, because Origami's model gives a kernel without a matrix instruction no latency at any size
with M above 2. Every library uses Prediction dispatch, whatever its kernel family. The interface to
the scorer is in [`scoring.py`](../../advisor/zeroshot/scoring.py). The roofline, the ideal time and
the runtime predicates are in [`models.py`](../../advisor/models.py). How the same scorer replays
the runtime's kernel selection is on [The dispatch replay](dispatch-replay.md).

The Origami latency reaches Kintsugi through Origami's `edit_delta` scorer. That scorer comes from a
separate Origami pull request that Kintsugi depends on, and Kintsugi does not contain it.
[The scorer](#the-scorer) says what Kintsugi asks of it, and
[Without the scorer](#without-the-scorer) says what a build does when it is absent.

## Ideal time and utility

Every kernel is scored against the roofline of the size itself. In the definitions below `x` is a
size with dimensions `M`, `N` and `K` and a batch count, `k` is a kernel, and `|a|`, `|b|` and `|d|`
are the element sizes of the operands in bytes.

```
flops(x)    = 2 * M * N * K * batch
bytes(x)    = (M * K * |a| + K * N * |b| + M * N * |d|) * batch
ideal_us(x) = max(flops / peak, bytes / HBM) * 1e6 + launch_us
u(k, x)     = ideal_us(x) / L(k, x)
```

`peak` is the peak throughput of the type class, `HBM` is the memory bandwidth and `launch_us` is
the launch time. `L(k, x)` is the latency the model predicts for kernel `k` at size `x`, in
microseconds.

The utility `u` is the fraction of the size's own roofline that the model predicts the kernel
reaches. It is 0 where the kernel's predicates refuse the size, where the host cannot launch the
kernel, or where the model gives no finite latency.

Raw utility is not clamped. It can exceed 1 where the two models disagree. Only the normalization by
the shortlist bounds efficiency by 1, as [Selection](selection.md#efficiency-and-throughput-loss)
describes.

## The scorer

The scorer is Origami's `origami-score` executable and the native module `_origami_edit_delta` that
is built into the same directory. Both are built from `shared/origami/edit_delta`, a directory that
the separate Origami pull request adds. Kintsugi finds the executable through `KINTSUGI_SCORER`, or
as `origami-score` on the path, and loads the module from the executable's directory. It takes the
first file there that matches `_origami_edit_delta*.so`, in name order.

A zero-shot build asks the scorer six kinds of question.

| Question | Answer |
|---|---|
| Which architectures does Origami name, and can one of them be built from a device record? | The names, and a profile or the reason there is none |
| What is the ranking latency of one kernel at one size on a profile? | A status, the latency in microseconds, a reason when there is none, and whether the profile knows the kernel's matrix instruction |
| In which order does Origami rank the kernels of a library at a size, and which admitted kernel comes first? | The order of `origami::rank_configs`, and the pick per size |
| Which kernels does the runtime's selection refuse at a size under uniform summation order? | One refusal clause per kernel and size, or a mark that the clause cannot be decided |
| Which Origami problem and config does a kernel become, and how do TensileLite's data types map to Origami's? | Every field of the problem and the config, and the type table |
| Which matrix instructions does Origami's table list for the architecture? | The instruction shapes per data type, with their cycle counts |

A kernel reaches the scorer as the host library loads it, which [MI latency](#mi-latency) describes.
The scorer's own documentation and `origami-score --help` describe its other uses.

Kintsugi checks the module before it uses it. It refuses a module whose interface generation,
`RANK_PARITY`, is below the one `scoring.py` requires, and a module that lacks an entry point the
ranking calls. Each refusal has its own message, and both say to rebuild `origami-score`.

A probe decides whether the scorer can serve a build for an architecture. It builds the
architecture's profile and ranks a one-wave kernel of the largest matrix instruction of the first
data type that the profile lists an instruction for. The result must have status `ok`, and the
profile must know the instruction. Otherwise the probe reports the reason for that architecture. The
possible reasons are that there is no scorer, that the module is older than required, that Origami
does not have the architecture's name, that there is no device record, that Origami cannot build the
record, or that the profile lists no instruction. The probe never compares rankings.

### Without the scorer

A build does not fall back to another model when the scorer is missing.

- The probe reports the scorer as unavailable with its reason. It does not raise.
- The problem-type enumeration still runs. The scorer is checked there but not required. Every
  problem type with a kernel that assembles is then listed as not buildable, which the records write
  as `gap`, and the reason says that `origami-score` cannot rank for it. No library is built for
  such a type. [Problem types](problem-types.md) describes the verdicts.
- A synthesis cannot start. It needs the scorer for the profile, for the selection filter and for
  the runtime's pick. That holds for a MAC library too, although its utility comes from the
  roofline.
- The kernel match after the freeze replays the dispatch with the same scorer. Without it that check
  is reported as unavailable. [Evaluation after the freeze](evaluation.md) describes the kernel
  match.

## Device profiles

A ranking runs on a profile. A profile is Origami's hardware table for the architecture, built by
Origami's own factory from a device record. Nothing in the scorer binding or in Kintsugi lists
architectures. The scorer reports the ones Origami names and builds any of them from a record.

There are two kinds of record.

| Record kind | What it holds | Origami factory | Claim |
|---|---|---|---|
| `properties` | What HIP and a hipBLASLt handle report for the device, under HIP's names | `hardware_t::get_hardware_for_properties`, which the runtime's own hardware is built with in `HipHardware.cpp` | The runtime's own profile. The job records `device_profile.status = matches_runtime` |
| `nominal` | The compute-unit count, the capacities, the clock and the summation order | `hardware_t::get_hardware_for_arch` | A model without a device. It does not claim to be the runtime's, and the job records `status = nominal` |

The scorer's reference records show the exact field names of both kinds. The processor count of a
`properties` record is the number of work-group processors on RDNA, and the physical count where HIP
has one. The summation order of a record is what a new hipBLASLt handle reports for the device. A
record can also state the device memory, which gives the memory budget that
[Shape sampling](shape-sampling.md#device-memory) describes.

The variants of a device are stated by its record. They are the compute-unit count, the XCD count
and the PCI chip id. HIP reports the XCD count as `numXccs`. Origami selects its memory constants by
the chip id on the architectures where the runtime does.

A record that does not give a usable device is refused, and the refusal names the field. These are
the cases.

- A count, capacity or clock that is missing, zero, negative or out of range.
- More XCDs than compute units.
- A `properties` record that leaves out `numXccs` or `pciChipId`. Each is a number, or `null` where
  HIP reports none.
- A `properties` record without a PCI chip id on an architecture whose runtime hardware is built
  from it. TensileLite's `supportsChipIdPredicate` says which architectures those are.

A job takes its record from one of two places. `KINTSUGI_DEVICE_PROPERTIES` names a JSON file that
holds one record, a list of records, or an object with a `devices` list. It must hold exactly one
record for the architecture. Without that setting the job uses the scorer's reference records, which
are embedded in the module from `shared/origami/edit_delta/devices.json`. Where an architecture has
reference records of both kinds, a ranking takes the `properties` record. The scorer has reference
records for some architectures only. For an architecture without one the probe says so by name, and
the architecture is scored once `KINTSUGI_DEVICE_PROPERTIES` supplies a record.

The job records the device record, its hash, the derived hardware and the launch policy under
`provenance.scorer.probe.device_profile`. The driver hands that record and policy to every synthesis
worker and to the replay of the kernel selection. One job therefore ranks on one profile, whatever
the environment of a later process. The key of the coverage cache includes the profile's hash.

## Launch policy

The launch policy is what hipBLASLt passes into ranking with the problem. It is part of the native
profile, so the installed package needs no data file of its own, and the binding and the Python code
cannot disagree.

| Field | Default | Source |
|---|---|---|
| `uniform_summation_order` | The record's `uniformSummationOrder`, which is what a new handle reports on that device. It is on, except where the architecture name contains `gfx11`, `gfx120` or `gfx942` | `handle.h` and the `_rocblaslt_handle` constructor in `handle.cpp`. A test holds every reference record to that rule |
| `num_cus` | 0, which means every compute unit | `sm_count_target` in `handle.h` |
| `stream_k_scheduling_mode` | 0 | `ContractionProblem.hpp` |
| `contention_unknown` | Derived. It is true for scheduling mode 2 with no compute-unit target | `cuContentionUnknown` in `ContractionProblem.hpp` |

A caller of the Python interface may state another policy, and the job records the one used. The
summation-order flag reaches Origami's latency through the binding, where it affects Stream-K grids.
It also selects the runtime's selection filter, which [The dispatch replay](dispatch-replay.md)
describes.

## Roofline constants

A synthesis takes the limits of the roofline from the job's profile. Both the ideal time and the MAC
model use them.

- The peak of a type class is its fastest matrix instruction on every compute unit, at the profile's
  clock.
- The memory rate is `mem3_perf_ratio * compute_clock_ghz` GB/s. This is the rate that Origami's
  cycle model charges.
- The LDS size is the record's.

Some types have no matrix instruction to take a peak from.

- For fp64 and complex double, the synthesis takes the profile's fp64 peak where Origami lists an
  fp64 matrix instruction. Otherwise it assumes the fp32 peak divided by 32, and a note of the
  record says so.
- The complex types have no native mapping of their own. Complex single falls into the fp32 class by
  its element width, and complex double counts as double precision. Treat the scores of complex
  types as exploratory.

The advisor also has nominal hardware rows of its own. They serve the advisor when it ranks the
kernels of shipped logic, and the roofline backend outside a zero-shot build. A test pins the
compute units of each row to the reference record and its peaks to Origami's instruction table. For
an architecture without a row the advisor falls back to the profile.

## MI latency

The latency of an MI kernel is Origami's runtime ranking latency. The binding builds the config,
checks the LDS, runs `gemm::compute_total_latency` and converts cycles to microseconds.

The config is the one the runtime ranks. The runtime builds it in `makeOrigamiConfig` with the
workspace, the per-tile extra-iteration fields and a grid that accounts for the split along K, and
ranks it on a profile built from `hipDeviceProp_t`. The binding fills the same fields from a loader
record. With a `properties` record it ranks on a profile that is built the way the runtime builds
its own. With a `nominal` record the profile is a model of the architecture, and the latency is that
model's.

A loader record is a stored kernel as the host library loads it. Kintsugi builds it with
TensileLite's own conversion of a solution to its size mapping, under the names the host's
serialization gives the fields in `Serialization/ContractionSolution.hpp`. Derived values, such as
the work-group mapping of a space-filling kernel, are therefore the loader's values. The record also
carries the solution's library index and the values the loader takes from elsewhere in the solution,
such as the `perTileExtraIters` flag. A test pins the names, and which of them are required, to that
header and to `makeOrigamiConfig`.

A latency is used only when the profile knows the kernel's matrix instruction. For an instruction it
does not know, Origami returns a placeholder cost. The search treats that as no score.

## Scorer inputs

The binding joins TensileLite's type table to Origami's by name. TensileLite's table is rocisa's
`DataType`, included at build time. A type id converts to the Origami type of the same name. This
covers the 4-bit and 6-bit floats, int4, the single and double precision complex types, the integer
types, and the mixed 8-bit pairs, which split into the type of operand A and the type of operand B.

A TensileLite type that has no Origami type of its name is refused by name when it is an operand
type. The two MX scale types, `E8` and `E5M3`, are such types. Every type field of a problem type
must hold an id of the table, whether or not a ranking reads the field. A type field is any key that
names a data type, and a list field is checked per element. Anything else is refused with the
field's name, as `unsupported data type: ...`.

The problem Origami ranks is built from the same fields as the runtime's, which builds it in
`PredictionLibrary.hpp`. The fields are the tensors' types, the MAC type of A as the instruction
type, the layout, the size, the MX block sizes and the launch policy. For TF32 the instruction type
is `XFloat32`.

The scorer can return every field of the problem and of the config it ranks with. A test,
`tests/test_scorer_inputs.py`, compares them one by one with the fields the runtime's sources fill.
It also converts every operand pair of TensileLite's GEMM type catalog in both operand orders.

## MX blocks

Origami's `a_mx_block_size` and `b_mx_block_size` are the number of operand elements that one scale
covers. For each operand that is the block along K, `MXBlockA` or `MXBlockB`, times the free extent
of its scale tile, `MXBlockFreeA` or `MXBlockFreeB`, where an extent that is not stated counts as 1.
A block given in tile form is first normalized with TensileLite's own `normalizeMXBlockTile`. The
Prediction library computes the same sizes for its ranking problem in `setOrigamiMXBlockSizes`, so
the replay and the runtime rank the same problem.

`scoring.capability` measures whether a block size changes a score. It ranks its probe kernel with
and without each block at four sizes. It reports per block whether the score reads it, and lists a
block that moves the latency at none of the four sizes as not modelled. The answer is a measurement
of the scorer build at hand and is never assumed.

Origami's problem has no input for two MX properties. They are the scale type of each operand and
the scale layout. `capability` lists them as not modelled too.

`capability` also answers whether an operand pair can be scored on an architecture at all. It finds
out by probing the scorer, and it returns the scorer's reason when the answer is no. The scorer's
analytical backend scores 4-bit and 6-bit operands. Its Formocast backend sizes operands in whole
bytes and refuses them.

## MAC scoring

The runtime gives Origami a kernel without a matrix instruction as a dot2 config, and Origami's
`is_config_feasible` rejects that config at every size with M above 2. Such a kernel can get an
Origami latency only at M of 1 or 2. The utility of a MAC kernel therefore comes from the advisor's
roofline at every size.

The dispatch replay uses the native scores, including any dot2 score at M below 3, because they
decide the runtime's ranking.

A MAC kernel issues FMAs at a fraction of the peak, and the roofline takes that fraction as the
`vector_rate`.

```
fma_per_clock     = peak / (2 * CUs * clock)
lds_fma_per_clock = LDS_BYTES_PER_CLOCK * TT0 * TT1 / ((TT0 + TT1) * |a|)
vector_rate       = min(1, lds_fma_per_clock / fma_per_clock)
```

`TT0` and `TT1` are the sides of the thread tile. A thread tile reads `TT0 + TT1` operands from the
LDS for `TT0 * TT1` FMAs, so a small tile is bound by the LDS. `LDS_BYTES_PER_CLOCK` is 64. RDNA's
LDS serves 128 bytes per clock to a work-group processor, which is two compute units.

The library record of a type that is built from MAC kernels carries `not_ranked_by_origami`, and its
job row carries `ranked_by_origami: false`. The answer of `kintsugi_parse_request` lists such a type
under `data_types.not_ranked_by_origami`.

## The roofline latency

The roofline computes the latency of a kernel at a size in six steps. `MT0` and `MT1` are the sides
of the macro tile and `DU` is the loop depth.

1. The tile count is `ceil(M / MT0) * ceil(N / MT1) * batch`.
2. The residency is the number of workgroups a compute unit holds at once. It follows from the LDS
   and the wave count and is at most 4. The busy fraction is `min(1, waves * resident / 4)`.
3. The time of one loop iteration is the larger of a compute term and an L2 operand term. The
   compute term is `2 * MT0 * MT1 * DU / (peak / CUs * busy * rate)`, where `rate` is 1 for an MI
   kernel and the `vector_rate` for a MAC kernel.
4. The epilogue adds a store term and 600 clocks.
5. A kernel that is not Stream-K and has an automatic split takes the best split `s` among 1, 2, 4,
   8, 16 and 32 with `s <= max(1, ceil(K / DU))`. A kernel that stores a fixed split uses that split
   alone. A split above 1 adds `8 * M * N * batch * s` bytes of reduction traffic at the memory
   bandwidth, and one extra launch. A Stream-K kernel uses its own work division and a fix-up term.
6. With the compute time `C` and the memory time `T` in seconds, the result is
   `1e6 * (max(C, T) + 0.05 * min(C, T)) + launch_us`. The shorter of the two phases is taken as 95
   percent hidden behind the longer one.

A split `s` fits a size when `s <= max(1, ceil(K / DU))`, so a split of 1 fits every size. K = 0 is
an epilogue-only size. Its loop count is 0, and only the unsplit launch fits. That is what the host
launches for a split of 1 and for its automatic split, so the compute time is the epilogue rounds
alone. A kernel that stores a fixed split that does not fit a size gets no latency from the roofline
there, at K = 0 as at any K, and its utility at that size is 0.

The roofline is a first-order model, and no measurement has validated it. It has no per-tile latency
floor, so it overrates large tiles at small sizes.

## Related pages

- [The dispatch replay](dispatch-replay.md) describes the selection filter and the runtime's pick,
  which use the same scorer and profile.
- [Selection](selection.md) describes how utilities become efficiencies and throughput loss.
- [Legality](legality.md) describes the mode probe that decides whether a type is scored by Origami
  or by the roofline.
- [The legal kernel space](kernel-space.md) describes the check that accounts for every solution
  field a cost model reads.
- [Problem types](problem-types.md) describes the verdicts of the enumeration, including `gap`.
- [MX cases](mx-cases.md) describes the MX cases, which use the capability probe.
- [Runbook](runbook.md) shows how a build is given the scorer and a device record.
- [Evaluation after the freeze](evaluation.md) describes the kernel match that compares the replay
  with a device.
- [Limitations](limitations.md) says what the two models do not cover.
- [The gfx1201 case study](case-study-gfx1201.md) reports one build scored with both models and what
  its GPU evaluation measured.
- The [API reference](../api-reference.md) documents the functions of these modules.
