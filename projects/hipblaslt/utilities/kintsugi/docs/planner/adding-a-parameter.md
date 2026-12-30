# Adding a parameter

This page shows how to teach Kintsugi a new parameter. A parameter that hipBLASLt can override
at launch goes into the table of runtime-tunable parameters. A parameter that a logic file
stores and that no launch can override goes into the table of structural parameters. Read it
when the generator gains a parameter that Kintsugi should plan.

## Choose the table

A parameter belongs to exactly one table.

- It is runtime-tunable when the generator, `hipblaslt-bench` and the hipBLASLt runtime already
  support the value as a launch argument. Kintsugi can then time an edit without a rebuild.
- It is structural when the value is stored solution state and nothing overrides it at launch.
  Kintsugi can then check an edit with the generator, and the edit needs a rebuild.

Loading the structural table fails for a name that the runtime table also holds.

## Add a runtime-tunable parameter

Add one entry to
[`tunable_parameters.json`](../../../../tensilelite/tensilelite/Kintsugi/tunable_parameters.json).
Copy an existing entry so that no field is missing. The planner, the utility and the build of
the C++ runtime all read this table, so one entry is the whole description of the parameter.

An entry states four things.

1. What the parameter is. `name` is TensileLite's name of the parameter, and `label` and
   `description` are what reports show.
2. Where a kernel says that it supports the override. `support_flag` is the name of that flag
   in the kernel's internal support parameters. List under `blocked_by` the problem-type flags
   and the internal-support flags that rule the override out even on a kernel that supports it.
3. Which values an edit can use. `range` holds the smallest and the largest override. `neutral`
   is the value that turns the mechanism off, and `alternative` is the value proposed for a
   kernel that already uses the neutral one. `automatic` is the stored value that the runtime
   resolves for each launch, or null. Set `directional` to true when an edit to the neutral
   value removes the mechanism and an edit away from it adds the mechanism.
4. Where the value travels. `cache_column` is its column in a tuning-cache overlay,
   `bench_option` is the `hipblaslt-bench` option that sets it, and `runtime` names the fields
   and setters of the runtime. An overlay row must hold the cache column of every parameter in
   the table, so the runtime replays an overlay that was exported before a new entry without
   its edits. Export the overlay again, and regenerate
   [`tests/fixtures/overlay_golden.csv`](../../tests/fixtures/overlay_golden.csv), which the
   C++ store test embeds.

The loader checks an entry when the table is first read, and it names what is wrong.

- The range must hold positive integers, and the neutral value and the alternative must lie in
  it. The alternative must differ from the neutral value.
- The automatic value must lie outside the range, so that it can never be mistaken for an
  override.
- Names, labels, cache columns and bench options must be unique across the table.

Set `automatic_resolver` only if a registered resolver can name a value for the stored
automatic one. Without one, automatic incumbents stay unresolved. Resolvers are registered in
[`automatic.py`](../../../../tensilelite/tensilelite/Kintsugi/automatic.py), and planning fails
for a name that is not registered there.
[Launch planner](launch-planner.md#automatic-splits) describes how the automatic split is
resolved and recorded.

Then check the result. Plan a logic file whose kernels support the override and read the edits
the planner proposes for the new parameter.

```sh
cd projects/hipblaslt/tensilelite
python3 -m tensilelite.Kintsugi tensilelite/Kintsugi/tests/fixtures/gfx942.yaml --compute-units 304
python3 -m pytest -q tensilelite/Kintsugi/tests
```

## Add a structural parameter

Add one entry to
[`structural_parameters.json`](../../../../tensilelite/tensilelite/Kintsugi/structural_parameters.json).

An entry has TensileLite's name of the parameter, a short label that is unique in the table, a
group, a description of one sentence and a `neighbors` policy. The group is one of the groups
the table declares, which are geometry, memory, scheduling and dispatch.
[Structural planner](structural-planner.md#candidate-values) lists the policies and the
candidate values each one tries.

The parameter must be stored solution state, and TensileLite must register its values in
`validParameters`. A test checks both for every entry. Loading the table fails for an unknown
group, an unknown policy, a duplicate name or label, and a name that is runtime-tunable.

Then check the result on a logic file. Plan it and read what the plan refuses and accepts for
the new parameter. The verdicts should match what you know of the generator.

```sh
cd projects/hipblaslt/tensilelite
python3 - <<'EOF'
from tensilelite.Kintsugi import canonical_json, plan_structure

print(canonical_json(plan_structure("tensilelite/Kintsugi/tests/fixtures/gfx942.yaml")))
EOF
python3 -m pytest -q tensilelite/Kintsugi/tests
```

Use a shipped logic file of the architecture you care about in place of the fixture. A
structural plan reads only the exact rows of a file, so choose a file that has some.

## Related pages

- [Launch planner](launch-planner.md) describes how runtime-tunable parameters are planned.
- [Structural planner](structural-planner.md) describes how structural parameters are replayed.
- [Planner parameter space](parameter-space.md) describes the catalog, which takes its fields
  from the generator and only its labels and probe policies from the structural table.
- [Runtime edits](../runtime-edits.md) and [Structural edits](../structural-edits.md) describe
  what the utility does with each kind of parameter.
- [API reference](../api-reference.md) explains the generated lists of functions and schemas.
