# Planner parameter space

This page defines the parameter-space document of the planner. It covers the catalog and the
witnesses, the states a request can end in, the three queries of the oracle, evidence records
and the parity check. Read it when you produce or consume a `kintsugi.space/1` document, or
when you need the exact meaning of an oracle answer. [Parameter space](../parameter-space.md)
shows how to explore the same documents with the utility's commands and its viewer.

## What the space describes

The `space` package of the planner describes the generator's configuration space as a document.
It places the kernels of a logic file, or the permutations of a tuning config, inside that
space. It plans nothing.

A witness is one complete assignment of values that a named generator entry point accepted. A
witness is the only object in a document that asserts legality. Everything else is a field, a
request, an answer about a request, or a property attached to a witness.

## The document

A `kintsugi.space/1` document has exactly four sections.

`catalog` holds the fields of one architecture. A field is named `namespace/name`, for example
`solution/DepthU`. The catalog is built from the generator's own tables and sources. It has the
registered parameters, the matrix-instruction keys, the defaults of the problem type and of the
internal support parameters, the keys that the derivation assigns, the capability keys it reads
and the launch quantities.

A key that a file stores and the generator's sources never name is a `carried/*` field of that
file. A key that nothing explains is an `unclassified/*` field. `structural_parameters.json`
adds labels and probe policies to fields. It never decides which fields exist.

The catalog also holds the rules, which are the refusal sites read from the generator's syntax
tree. A rule is a `reject()` call, a write of `Valid = False` or a raise.

`witnesses` holds one section per source. A section names its profile, `logic-load` for a logic
file and `benchmark-config` for a tuning config. Its scope is `full` when each slot was derived
inside its whole file. A logic-load section holds every slot as columns, whether a row selects
the slot or not. The columns give the requested and the effective values, where each request
came from and any type mismatch. A row index keeps every component of every row key.

`queries` holds the oracle's `moves`, `slice` and `why` records. They are answered in
`isolated` scope, which means from one solution loaded alone.

`evidence` holds properties of witnesses. It never adds a witness.

The query commands print a single query record, and `light` and `region` print a record of
their own kind. Each of those records names the schema too. A `light` record holds every value
that one stored kernel or one config permutation binds. With an exact row it adds the launch
sizes of that row. A `region` record holds, per field, the values that an unexpanded tuning
config requests and how many permutations request each.

Values are typed. `True` is not `1`. Floats and versions are tagged. An integer beyond
`2**53 - 1` is written as text. A missing value is recorded by its column, never as a value.

[`space/schema.py`](../../../../tensilelite/tensilelite/Kintsugi/space/schema.py) holds the
contract. It needs only the standard library, so a reader without the generator can import it.

## Commands

The `space` command line prints every part of a document. Run it from
`projects/hipblaslt/tensilelite`.

```sh
logic=tensilelite/Kintsugi/tests/fixtures/gfx942.yaml
python3 -m tensilelite.Kintsugi space witnesses --logic "$logic" -o space.json
python3 -m tensilelite.Kintsugi space slice --logic "$logic" --slot 0 \
    --fields DepthU,1LDSBuffer --values DepthU=32,64
python3 -m tensilelite.Kintsugi space region \
    --config tensilelite/Kintsugi/tests/fixtures/config_gfx942.yaml --arch gfx942
```

`python3 -m tensilelite.Kintsugi space --help` lists the commands, and each command's `--help`
lists its options. The [generated reference](../api-reference.md) has the same lists.

Every command prints JSON to stdout, or writes it atomically with `-o FILE`. An output file is
either complete or absent.

A tuning config is read for one architecture, so a config needs `--arch`. `--problem` and
`--group` choose a benchmark problem and a size group of the config and default to 0. `--values`
and `--set` take JSON values, so `true` and `1` differ.

Every command exits with 2 on an invalid invocation. `parity` exits with 0 when its measurement
is complete and agrees, with 1 on a disagreement and with 3 when the measurement is incomplete.

The planner's `parity` report has no `schema` field. The utility's `space parity` command tags
the same report as `kintsugi.space-parity/1`.

## Request states

Every request that is asked of the oracle ends in exactly one state.

| State | Meaning |
| --- | --- |
| `accepted` | The generator derived a valid kernel. The answer is a move |
| `refused` | The generator invalidated the request, or library creation would refuse the type of a value. The reasons name the rules. A type refusal names the expected type and no rule |
| `normalized` | The generator replaced the value with another. Never a move |
| `indeterminate` | Nothing certified the request |
| `unprobed` | Not asked, because the value is outside the field's registered domain for the architecture |

A request is `indeterminate` in four cases. It sets or carries `NoReject` or names a
handwritten kernel, which is decided before anything else is asked. The derivation raised an
exception that no rule in the catalog raises. A registered value that was written with another
type was accepted or normalized. Or the stratum of the request is quarantined by a parity
report.

## Queries

A query starts from one accepted witness and pins some of its stored values to other values.

The fixed answer holds every other stored input. When the fixed answer is a refusal, the oracle
asks once more with the companions released. The companions are the values the generator
derives from the request, and they never include a matrix-instruction field. The oracle keeps
that released answer beside the refusal, with its `closure`.

Only an accepted answer is a move. A move names its base witness and its result witness, the
request, the mode, the closure, and the stored fields it changes and removes. It also names the
launch quantities it changes, a patch of `set` and `remove` operations, and the other slots of
the file that already store its result. Answers are cached by context, stored inputs and typed
request.

### Moves

`moves` asks the default probes of every field. Its answers for one kernel are called the star
of that kernel. For a field with a small domain it asks every other value. For a large domain
it asks the values in use, the neighbors of the kernel's own value and the extremes. A default
probe never sets a bypass flag, and it sets a diagnostic field only back to its neutral value.

`--complete` asks every other registered value of the enumerated fields. Without `--field` it
skips the bypass fields and the non-neutral values of diagnostic fields.

Coverage is counted per field. The kernel's own value counts as accepted, so the five states
add up to the size of the domain.

### Slice

`slice` takes one to three fields as axes and asks every combination, at most 4096 cells. It
pins every axis in every cell, the kernel's own values included. Each cell reports the fixed
answer as its `state`, with the released answer beside it. An axis without `--values` takes its
whole registered domain.

A slice is `closed` only when every axis covers its whole domain and no cell is indeterminate or
unprobed. Only in a closed slice is a refused cell refuted.

### Why

`why` asks one request. It adds the generator's message, the rule behind each refusal, any type
mismatch, the released answer, and the stored witnesses that bind the requested values.

`moves`, `slice` and `why` take `--parity-report REPORT`. They then hide the answers in every
stratum in which that parity report found a disagreement.

[`space/query.py`](../../../../tensilelite/tensilelite/Kintsugi/space/query.py) implements the
oracle and [`space/probe.py`](../../../../tensilelite/tensilelite/Kintsugi/space/probe.py) the
default probes.

## Evidence

An evidence record states a property of something the document already holds. Its subject says
what the record is about. A subject is a witness, a request, a move, an invocation, an ordered
comparison of two invocations, or the catalog. An invocation is a witness launched on one exact
row and one device. A record can also have no subject. Such an `unbound` record is a fact that
matched no witness. It is kept so that nothing is lost, and it never becomes a witness.

Each record has an identifier, a subject, a scope, a kind, a payload, a producer and a digest of
its source. The identifier is a hash of the rest of the record. The kind decides which subject
a record may have. A `reads` record is about a witness, a `refusal` about a request, and a
forecast or a measurement about a comparison.

The planner attaches evidence in two ways. `witnesses --reads` attaches `reads` records, which
say what the returned state copy of each kernel read during its derivation. `--evidence FILE`
attaches records that were saved earlier. Both options apply to the kernels of a logic file.
The utility produces the forecasts and the measurements.

Attaching evidence never changes a byte of the other sections.
[`space/evidence.py`](../../../../tensilelite/tensilelite/Kintsugi/space/evidence.py) defines
the record kinds and validates them. It needs only the standard library.

## Parity

The oracle loads one solution alone, and library creation loads a whole file. `parity` measures
how far the isolated answers hold for whole files.

It samples answers, stratified by library type, layout and move class, and balanced over
accepted, refused and normalized answers. It replays each sampled answer inside its whole file.
The patch of an accepted move must derive the same witness. A normalized answer must derive the
witness it named. A refusal must fail in the whole file too.

A reload that fails for a reason no rule decided is indeterminate. It never counts as an
agreement. One disagreement quarantines its stratum, and every shortfall of the sample is
reported.

## Guarantees that tests enforce

`validate` checks a document. Each witness must be complete, which means that every slot
requests each defaulted field and every accepted slot binds it. Identifiers must match their
content. Slot states must agree with the attestation. Row keys must decode to slots of their
section. The moves of each query must be exactly its accepted answers.

The catalog fails its tests when it drifts from the generator. That happens for a registered
key, a matrix-instruction key or a default without a field, for a registered list that does not
round-trip type for type, for a field without a lane, for a capability key that is read without
a field, for a module that refuses a solution outside the rule inventory, and for a `reject()`
call that is missing from the inventory. The fixtures may hold no `unclassified/*` field.

The default star of each fixture and one slice are goldens under `tests/goldens/`. A golden holds
results only, so a change to the generator's sources fails the golden tests only if it changes a
recorded result. If the results are meant to change, rerun the tests with
`KINTSUGI_UPDATE_GOLDENS=1`, review the difference and commit the golden they write.

## Limits

- An oracle answer is isolated. It comes from one solution loaded alone, and `parity` measures
  how far that holds for whole files.
- `accepted` means that TensileLite derived a valid kernel. Nothing here assembles, runs or
  times it.
- A slice asks at most 4096 cells.
- A config region counts at most 65536 combinations of group entries. A larger config is
  refused.

## Related pages

- [Planner overview](overview.md) introduces the package and its documents.
- [Parameter space](../parameter-space.md) shows the utility's commands, the viewer and how
  forecasts and measurements are attached.
- [Structural planner](structural-planner.md) describes the replay that the oracle shares.
- [Design language](../design-language.md) describes how the viewers draw these documents.
- [API reference](../api-reference.md) explains the generated lists of commands, options and
  schemas.
