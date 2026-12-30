# Structural edits

This page shows how to ask the generator about a change to stored kernel state and how to write
it as a logic patch. It is for anyone who wants to try another value of a kernel parameter that
the runtime cannot override at launch.

A structural edit changes kernel state that a logic file stores, so it needs a rebuild. Kintsugi
checks the edit with TensileLite's generator and forecasts it with a model. It never measures a
structural edit. `run` never queues, measures or exports one.

The commands below run from `projects/hipblaslt/utilities` with `$logic` set as in
[Getting started](getting-started.md#plan-a-real-logic-file).

## What `structure` checks

`structure` takes each kernel that an exact row selects. For every parameter in
[`structural_parameters.json`](../../../tensilelite/tensilelite/Kintsugi/structural_parameters.json)
it loads the values next to the stored one with TensileLite's own library loader, as a rebuild
would. The verdict is the generator's own, not a model of it.

That file names every structural parameter and puts it in one of four groups. The plan that
`structure` writes repeats the table.

| Group | What its parameters set | Examples |
| --- | --- | --- |
| Geometry | The matrix-instruction blocks per wave, the waves per workgroup and the summation depth. The stored `WorkGroup` follows the wave group | `MIWaveTile`, `MIWaveGroup`, `DepthU` |
| Memory path | How global memory reaches the LDS and the registers. This covers prefetch distances, direct loads, LDS buffers and padding, and read vector widths | `PrefetchGlobalRead`, `DirectToLds`, `1LDSBuffer` |
| Scheduling | How reads, writes and matrix instructions interleave in one loop iteration, and the staggered starting offsets along the summation dimension | `ScheduleIterAlg`, `StaggerU` |
| Dispatch | Launch arguments that the logic file stores. They spread workgroups over accelerator complexes and order the workgroups of a split | `WorkGroupMappingXCC`, `GlobalSplitUCoalesced` |

The dispatch group changes no kernel binary. Neither the runtime nor `hipblaslt-bench` can
override its parameters at launch, so they are tested by a rebuild too.

For each value the plan records these facts.

| Fact | Meaning |
| --- | --- |
| Legal or refused | The generator's verdict, with its reason for a refusal, such as `Kernel Uses 82432 > 65536 bytes of LDS` |
| What it derives again | Macro tile, depth, threads per workgroup, loop iterations, and LDS bytes against the device limit |
| Companions | Values TensileLite must derive again for the edit to be legal, such as a vector width, and why the edit fails without them |
| Kernel or library | Whether the rebuild compiles a new kernel or only stores a launch argument |
| Forecast | One Origami forecast per exact row where the model reads a changed field. Otherwise the edit stays unmeasured, with the reason |

`--no-forecast` replays the parameters without asking the scorer. When the logic file has no
`CUCount`, `--compute-units` gives the CU count the forecast models. Both are the count HIP
reports for the device.
[Structural planner](planner/structural-planner.md) describes the replay, the companions and
which neighboring values each parameter tries.

## Check, write and rebuild one edit

The rebuild in the last line needs a ROCm build environment.

```sh
python3 -m kintsugi structure --logic "$logic" --output structure.json
python3 -m kintsugi patch --logic "$logic" --solution 0 --set 'MIWaveTile=[2,8]' --diff ../../../edit.patch
(cd ../../.. && git apply edit.patch)   # the diff names paths from the repository root
(cd .. && invoke build -ca gfx942 -f 'gfx942/Equality/*')
```

`--solution` is the index of the solution in the logic file, and `--set` reads its value as
YAML. Repeat `--set` to change several parameters as one edit.

`patch` writes the diff to `--diff FILE`. It writes the patched logic to a new file with
`--output FILE`, or rewrites the logic file itself with `--in-place`. With none of the three, it
prints the diff to standard output. `--json` prints the whole verdict.

Time the rebuilt kernel with `hipblaslt-bench` on its exact rows before you keep the patch.

## What `patch` guarantees

`patch` asks the generator about exactly this edit. It rewrites only the lines of the fields that
change, then reloads the patched file to confirm the derived values. It refuses an edit the
generator refuses, with exit code `3` and the reason, and it never writes an invalid file.

The edited solution gets a new `SolutionUID`, because no overlay row was measured on it.
`--keep-uid` keeps the old one.

## Limits

- A structural edit is checked by the generator and forecast by a model. Kintsugi never measures
  it.
- Legal means that TensileLite derives the kernel. It does not mean that the kernel assembles,
  computes correctly or runs faster. Rebuild, run the hipBLASLt tests and time it.
- `structure` tries the values next to the stored one, one parameter at a time. `patch` accepts
  any registered value and several parameters at once.

## Related pages

- [Structural planner](planner/structural-planner.md) describes how the generator replays an
  edit.
- [Parameter space](parameter-space.md) shows how to ask the oracle about any field of a kernel.
- [Optimization graph](optimization-graph.md) shows structural values beside the runtime edits
  of a report.
- [Adding a parameter](planner/adding-a-parameter.md) shows how to add a structural or a runtime
  parameter.
- [Runtime edits](runtime-edits.md) covers the changes that need no rebuild.
