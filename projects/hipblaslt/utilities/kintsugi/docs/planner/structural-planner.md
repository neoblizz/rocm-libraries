# Structural planner

This page describes how the planner checks edits of kernel state that a logic file stores and
that no launch can override. It explains the replay through library creation, the companions
that an edit can release, and the candidate values each parameter tries. Read it when you plan
structural edits or read a `kintsugi.structure/1` document.

## What a structural edit is

A logic file stores the state of each solution, such as its tile geometry, its memory path and
its scheduling. hipBLASLt cannot change that state at launch. Changing one value means patching
the logic file and rebuilding the library.
[`structural_parameters.json`](../../../../tensilelite/tensilelite/Kintsugi/structural_parameters.json)
names the parameters the planner replays, puts each in a group and says which neighboring
values to try. A parameter that a launch can override is never structural, and loading the
table fails if an entry names one.

The planner has two entry points. `plan_structure` replays the neighboring values of every
structural parameter for each kernel that an exact row selects. `evaluate_edit` replays the
values you choose for one stored solution. It takes several parameters at once and replays them
together as one edit. Run this from `projects/hipblaslt/tensilelite`.

```python
from tensilelite.Kintsugi import evaluate_edit, plan_structure

logic = "tensilelite/Kintsugi/tests/fixtures/gfx942.yaml"
plan = plan_structure(logic)                                  # kintsugi.structure/1
verdict = evaluate_edit(logic, 0, {"PrefetchGlobalRead": 1})  # kintsugi.structural-edit/1
```

The utility's `structure` and `patch` commands call these two functions.
[Structural edits](../structural-edits.md) describes how to plan, patch and rebuild.

## The oracle is library creation

A logic file stores each solution's derived state, and library creation derives that state
again from the stored fields. The planner asks the same code. For each candidate it sets the
new value in the stored entry and loads that entry alone, in a copy of its file, through
`LibraryIO.parseLibraryLogicData`. A field that the file does not store is derived afresh, as a
rebuild would derive it.

A candidate ends in one of three ways.

| Outcome | When | What the plan holds |
| --- | --- | --- |
| Refused | The load fails or invalidates the solution | `reject_reasons` with the generator's messages, recovered by tracing the same derivation. One example is `Kernel Uses 74240 > 65536 bytes of LDS` |
| Left out | The generator replaces the value, or derives the stored kernel again | Nothing. The value is not a candidate |
| Legal | The load succeeds, and one more load from exactly the fields a patch would store derives the same kernel | The fields a patch must write and remove, the derived quantities that change, and whether the binary changes |

The second load of a legal candidate matters. If the fields that a patch would store derive a
different kernel, the file cannot hold the edit, and the candidate is refused.

A legal candidate lists the stored fields that a patch rewrites under `changes` and the fields
that it removes under `removed`. `quantities` holds the derived quantities that changed, out of
the macro tile, the depth, the threads per workgroup, the LDS bytes and the loop iterations.
`kernel_changed` says whether the edit changes the kernel binary or only a value stored beside
it.

`lds` holds the LDS bytes a kernel uses against the device limit. A candidate that is refused
for outgrowing the limit has it too.

Some solutions cannot be replayed alone. A solution may fail to load on its own, have a type
that library creation refuses, or load differently alone than inside its file. Such a solution
gets a `reason` and no candidates.

[`structure.py`](../../../../tensilelite/tensilelite/Kintsugi/structure.py) implements the
replay.

## Companions

Some stored values are choices that the generator makes itself when it is given its automatic
value. Vector widths are an example. Some edits are legal only when such a value is derived
again.

When an edit is refused with these values held, the planner releases them and asks once more.
If the generator then accepts, the candidate is legal. Its `closure` names each companion with
its old and its new value, and `pinned_reject_reasons` says why the edit failed on its own.

The matrix-instruction fields are never released. They are `MIWaveTile`, `MIWaveGroup`, the
instruction itself and the keys that its conversion writes. The generator decides them
together. `DepthU` can be released.

`MIWaveTile` and `MIWaveGroup` are edited through `matrixInstructionToMIParameters`, so the
stored `WorkGroup` always follows the new geometry.

## Candidate values

`plan_structure` does not search. For each parameter it tries the values next to the stored
one, and the table entry's `neighbors` policy says which values those are.

| Policy | Candidates |
| --- | --- |
| `registry` | Every other value that TensileLite registers for the architecture |
| `adjacent` | The nearest registered value on each side of the stored one |
| `scale` | Half, three quarters, one and a half times and twice the stored value, where registered |
| `wave_tile`, `wave_group` | One step along M or N, which is halved, minus one, plus one or doubled. The group is also swapped, and reshaped at the same thread count |
| `none` | None. The parameter stays editable through `evaluate_edit` |

`evaluate_edit` is not bound by the `neighbors` policy. It takes any other value that
TensileLite registers for the architecture, for any structural parameter. It raises
`ValueError` for a value the architecture does not register, for a value the solution already
stores, and for an edit after which TensileLite derives the stored kernel again.

## Check a patched file

`check_patched` takes the bytes of a patched logic file. It loads them as library creation
does and raises `ValueError` unless the solution stays valid and derives every value the edit
expects. The utility calls it on the bytes it is about to write, so a patch that the loader
would not keep never reaches the disk.

## What the plan records

A `kintsugi.structure/1` document is the structural plan of one logic file.

It names the architecture, the CU count and the problem type, and its `source` binds it to the
logic file and the checkout as a launch plan's does. The source also says whether the file
stores its logic as a mapping or as a list.

`rows` lists every exact row with its problem sizes and the solution it selects. The document
then repeats the structural table. It gives the group labels, the derived quantities, and each
parameter with its label, description, policy and registered values.

`solutions` has one entry per selected solution. The entry holds the rows that select the
solution, its quantities, its `lds`, its companions and, per parameter, the stored value with
its candidates. A `reason` says why a solution, or one parameter of it, was not replayed.

The `id` of a candidate is the SHA-256 of the canonical JSON of `logic_sha256`,
`solution_index`, `param`, `from` and `to`. Like the `id` of a launch edit, it names the
proposal.

A `kintsugi.structural-edit/1` document holds the same candidate fields for one requested
edit, with its `source`, the rows that select the solution, and the stored and requested value
of each edited parameter.

## What a legal edit does not show

Legal means that TensileLite derives the kernel. It does not mean that the kernel assembles,
computes correctly or runs faster. The planner never builds or measures a structural edit.
Rebuild the library, run the hipBLASLt tests and time the result.

A plan changes one parameter of one kernel at a time, to the values next to the stored one. It
is not a search of the parameter space. [Planner parameter space](parameter-space.md) describes
the oracle that answers wider questions about a single kernel.

## Related pages

- [Planner overview](overview.md) introduces the package and its documents.
- [Structural edits](../structural-edits.md) describes how the utility plans, patches and
  forecasts structural edits.
- [Planner parameter space](parameter-space.md) defines the request states that the same replay
  produces for the oracle.
- [Adding a parameter](adding-a-parameter.md) shows how to add a structural parameter.
- [API reference](../api-reference.md) explains the generated lists of functions and schemas.
