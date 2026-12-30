# Launch planner

This page describes how the planner proposes launch overrides for the kernels of a logic file,
how TensileLite's generator checks each one, and what the resulting plan records. Read it when
you plan runtime edits or read a `kintsugi.candidates/1` document.

## What it proposes

hipBLASLt can override a few solution parameters when it launches an existing kernel.
[`tunable_parameters.json`](../../../../tensilelite/tensilelite/Kintsugi/tunable_parameters.json)
lists them. The utility calls an edit of such a parameter a runtime edit, because nothing is
recompiled.

The launch planner works on the exact rows of a logic file. Only `ExactLogic` rows produce
candidates. For each exact row it takes the solution that the row selects and proposes one edit
per parameter.

Each table entry has a `neutral` value, which turns the mechanism off, and an `alternative`
value. The planner targets the neutral value. When the kernel already uses the neutral value, it
targets the alternative. It leaves out a parameter whose value would not change.

Two conditions decide whether a parameter is planned for a kernel.

- A true flag that the entry lists under `blocked_by` rules the override out. The row is then
  listed as unresolved with the flag's name.
- The kernel must advertise support for the override in its internal support parameters. A
  `directional` parameter is the exception. It is planned without that support, and the edit
  then says that it is not `runtime_expressible`.

## Run it

Run the planner from `projects/hipblaslt/tensilelite` on a logic file inside this Git checkout.

```sh
logic=tensilelite/Kintsugi/tests/fixtures/gfx942.yaml
python3 -m tensilelite.Kintsugi "$logic" --compute-units 304 --target WorkGroupMapping=4
```

`--target NAME=VALUE` replaces the planner's proposal for one parameter with an integer of your
choice. It does not filter out the other parameters. Repeat it for different names.

`--compute-units` gives the CU count that HIP reports for the device. The planner uses it only
when the logic file has no `CUCount`, because the file's value takes precedence.

The plan goes to stdout as JSON, or to a file with `-o FILE`. The generator's own output goes
to stderr. `python3 -m tensilelite.Kintsugi --help` prints the arguments. From Python, call
`plan_candidates`, which takes the same inputs and returns the plan as a dictionary.

The utility's `candidates` and `run` commands call the same planner.
[Runtime edits](../runtime-edits.md) describes how a plan is forecast, timed and exported.

## How an edit is checked

The planner loads the logic file as library creation does, with the file's own defaults
applied. The loader asks the ROCm compiler about the `ArchitectureName` of the file, so the
check needs no matching GPU. It reads an exact row as the sizes M, N, batch and K, and refuses a
file whose `IndexOrder` says otherwise.

For each selected solution the planner first derives the solution again as it is stored. This
is the control. A solution that the control cannot establish is not planned, and its rows are
listed as unresolved with the reason. That is the case when TensileLite marks the solution
invalid or fails to derive it again, when the solution sets `NoReject`, which turns every
rejection into a pass, and when the kernel is handwritten and so never derived. A solution
without a `SolutionUID` is not planned either.

The planner then replays each edit on its own, starting from the same stored solution. It sets
the new value and lets TensileLite derive the solution's parameters again. The replay runs once
per distinct starting value, also for a file with many exact rows.
[`legality.py`](../../../../tensilelite/tensilelite/Kintsugi/legality.py) implements the replay.

An edit is `legal` when TensileLite derived a valid kernel and kept the requested value. When
the generator invalidates the solution, the edit carries the generator's own messages as its
`reject_reasons`. An edit whose value the generator replaced with another is not legal either,
and its reason names the value the generator chose. A legal edit also records, as its
`derived_changes`, every other piece of solution state that it changes, each with its value
before and after.

`legal` says that the generator accepts the kernel. It does not say that the launch succeeds or
is faster. Only a measurement shows that. `runtime_expressible` is a separate statement. It
says that the solution advertises support for the override.

The `direction` of an edit is `removal` when a directional parameter goes to its neutral
value and `addition` when it leaves that value. Every other edit is a `change`.

## What the plan records

A `kintsugi.candidates/1` document is the plan of one logic file.

It names the architecture, the CU count if one is known, and the problem type of the file. Its
`source` binds the plan to its inputs. It holds the path of the logic file relative to the
repository and the file's SHA-256, the Git revision of the checkout, and `tensilelite_dirty`.
That flag covers tracked changes and untracked files that Git does not ignore, in TensileLite's
sources and build definitions. The logic file is hashed separately. The planner needs a Git
checkout with a committed `HEAD` for this. `legality_scope` is `generator_only`, which says that
every verdict in the plan is the generator's.

`edits` holds the independent edits in the order of the exact rows and of the table. Each edit
carries its problem sizes, the identity and names of the incumbent solution, and the results
of its check. `unresolved` lists the rows the planner could not plan, each with a reason per
parameter.

`exact_index` and `solution_index` are zero-based positions in the logic file. They are not the
indices of an installed library.

The `id` of an edit is the SHA-256 of the canonical JSON of `logic_sha256`, `exact_index`,
`solution_index`, `param`, `from` and `to`. It names the proposal. It does not name a
measurement, so the same proposal keeps its `id` across runs.

`equivalence` groups the solutions of the file for inspection. Solutions are grouped when they
share a compiled code object or an active signature. The active signature is a digest of the
solution state that the derivation read or that code generation uses, together with the key the
kernel compiles under. A solution without a signature joins no group.

A group is not proof that its kernels are interchangeable, and the planner never substitutes
one solution for another. `solution_fingerprints` returns the same evidence for every solution
of a file, and takes the paths of compiled code objects when you have them.

## Automatic splits

A kernel stored with `GlobalSplitU: -1` leaves the split to the launch. The planner needs a
number to start an edit from, so it asks Origami's grid selection which split it chooses for
the kernel's macro tile and `DepthU`, the exact problem and the device. The answer is the number
of workgroups per tile of `select_grid_size`, for the reduction that `select_reduction` picks.
The planner writes it as `from`, and as `[-1, from]` in `derived_changes.AutoGSU`.

That number is Origami's choice. It is not read from what hipBLASLt launches. At launch the
runtime computes its own split (`ContractionSolution::calculateAutoGSU`), and the two can
differ. Origami keeps eight `DepthU` steps per split and stays within the CU count. The runtime
keeps three steps per split and also applies its launch limits.

A measurement is not affected by the difference. Its baseline is the runtime's own launch of the
incumbent, and its edit is the launch with the override.

What the planner proposes does follow Origami. The target is 1 when `from` is above 1 and 2
when `from` is 1, and `direction` is derived from the two. Where the runtime splits and Origami
does not, the planner proposes the addition of a split that the runtime already makes.

### What the planner needs to resolve a row

The planner needs two things to resolve a row.

The first is the device's CU count, which is the logic file's `CUCount` or `--compute-units N`.
It is the count that HIP reports for the device (`multiProcessorCount`, which `hipblaslt-bench`
prints as `CUs`). The planner converts it to the CU count that Origami works with, using
Origami's own ratio for the architecture. The two counts are equal on gfx90a, gfx942 and
gfx950. On RDNA, HIP reports one processor per two CUs, so a gfx1201 part that reports 32 is a
64-CU device to Origami. The count is never passed to Origami unconverted.

The second is Origami's Python package, `origami`, with `hardware_t.get_simds_per_cu` and
`hardware_t.OCCUPANCY_SIMDS`. The planner reads the ratio from those two members. They are a
separate Origami change that Kintsugi depends on, so the package must be built from a checkout
that has it.

Without the count or the package the row is listed in `unresolved` with the reason, and
nothing is guessed. A package without the two members is too old, and the row is listed with
that reason.

Origami is asked only about an ordinary GEMM kernel that is not Stream-K. The planner hands it
the macro tile and `DepthU`, the data type of A and of the matrix instruction, the architecture
of the solution's ISA and the CU count. It does not hand it the kernel's reduction
(`GlobalSplitUAlgorithm`), its workgroup size or the caller's workspace. Origami has no hardware
table for some architectures and no name for some data types. Rows of such kernels are listed in
`unresolved`.

A table entry names the resolver of its automatic value in `automatic_resolver`.
[`automatic.py`](../../../../tensilelite/tensilelite/Kintsugi/automatic.py) holds the resolver
for `GlobalSplitU`. An automatic value without a resolver stays unresolved, and so does one in
a library type other than `Equality`, `GridBased` or `MeshBased`.

### The workspace check of a request

The utility's advisor resolves an automatic split the same way. A request that states its
workspace is checked against the split workspace of the kernel. For a kernel stored with
`GlobalSplitU: -1` the check counts the workspace of Origami's split. Where the runtime's own
split is the higher one, the runtime requires more workspace than the check counts, and the
check can admit a kernel that the runtime refuses.

This needs a tile and a CU count large enough for the split workspace to reach the stated
size. With the default of 128 MiB no shipped kernel with an automatic split reaches it.

### Install Origami's Python package

The package is `bindings/python/rocm-origami`. It needs Python 3.11 or later, CMake 3.26 or
later, a ROCm install with HIP, and an installed shared Origami. Run these commands from the
repository root, with a virtual environment active at `$VIRTUAL_ENV`.

```sh
cmake -S shared/origami -B build/origami -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_LIBDIR=lib
cmake --build build/origami --parallel
cmake --install build/origami --prefix "$VIRTUAL_ENV"
CMAKE_PREFIX_PATH="$VIRTUAL_ENV:${ROCM_PATH:-/opt/rocm}" python -m pip install ./bindings/python/rocm-origami
python -c "import origami; print(origami.select_grid_size, origami.hardware_t.get_simds_per_cu)"
```

Installing native Origami into the prefix of the environment lets the extension find
`liborigami` without `LD_LIBRARY_PATH`. The planner itself builds nothing for this.

If you also build `origami-score`, use this one Origami build for both. Add
`-DORIGAMI_BUILD_EDIT_DELTA_CLI=ON -DPython_EXECUTABLE="$VIRTUAL_ENV/bin/python"` to the first
command and take `build/origami/origami-score`. A process that loads the package and the scorer
must find one Origami library, and a library built without the scorer option lacks the symbols
that the scorer needs.

The last command fails with an `AttributeError` when the binding of the checkout does not have
`hardware_t.get_simds_per_cu`. Build the package from a checkout that has the Origami change
named above.

## Related pages

- [Planner overview](overview.md) introduces the package and its documents.
- [Runtime edits](../runtime-edits.md) describes how the utility forecasts, times and exports
  the edits of a plan.
- [Adding a parameter](adding-a-parameter.md) shows how to add a runtime-tunable parameter.
- [Structural planner](structural-planner.md) covers the parameters that no launch can
  override.
- [API reference](../api-reference.md) explains the generated lists of functions, commands and
  schemas.
