# Parameter space

This page shows how to look at TensileLite's configuration space for a logic file or a tuning
config. It covers the offline viewer, the oracle's queries, evidence and tuning configs. It is
for anyone who wants to know which values of a kernel's fields the generator accepts.

The parameter space is TensileLite's configuration space for one logic file, or for one size
group of a tuning config. It needs no report, scorer or GPU. It needs only the generator's
loader.

The commands below run from `projects/hipblaslt/utilities` with `$logic` set as in
[Getting started](getting-started.md#plan-a-real-logic-file).

```sh
python3 -m kintsugi space catalog --arch gfx942 --output catalog.json
python3 -m kintsugi space light --logic "$logic" --slot 0 --row 0 --json
python3 -m kintsugi space export --logic "$logic" --slot 0 --output space.html --space-json space.json
```

`space catalog` writes every field TensileLite knows for an architecture, with its domain, its
lane and the rules that name it. `space light` prints what one stored kernel binds. `--slot` is
the solution slot in the logic file, and `--row` is the ordinal of an exact row that selects the
slot. `space export` writes the viewer page, and `--space-json` also writes the documents the
page is drawn from.

The `space` commands write `kintsugi.space/1` documents. Two commands differ. `space parity`
writes a `kintsugi.space-parity/1` report, and `space export --json` prints a
`kintsugi.space-export/1` summary of the page it wrote.

## Terms

| Term | Meaning |
| --- | --- |
| Field | One TensileLite state key in a namespace, such as `solution/DepthU`, `problem/DataType`, `derived/LdsNumBytes` or `launch/GlobalSplitU`. The catalog of fields is generated from the generator. It holds registered parameters, matrix-instruction keys, the problem type, internal support defaults, the keys the derivation assigns and probed capabilities |
| Witness | A stored kernel that the loader accepted, or a permutation of a tuning config that the generator accepted. It holds the value requested for every field, where the request came from and the value derived. Only a witness asserts legality. The page draws it as one line through one value per field. No edge joins two values on its own |
| Unchecked | A kernel that stores `NoReject` or names a handwritten kernel. It is lit and labelled `unchecked`. It has no moves, is counted in no band and supports no pin |
| Context | The target's capability facts, the problem type and the internal support parameters. The page shows them in the folded context lane |
| Row | An exact row of the logic file. Selecting one adds the launch sizes and never changes the kernel. A row in an index order the reader does not support is `indeterminate` |

## The viewer

`space export` writes one offline page. The page uses Canvas 2D and DOM and loads nothing from
the network. Its content security policy allows only the page's own script and style, each by
its hash. The same input gives the same bytes. [Design language](design-language.md) describes
its look.

- Pick a kernel by slot, tile (`256x128`), row (`4096x1024`) or name. The inspector lists every
  bound field with its requested value, its effective value and its origin.
- Click a value to pin it. The kernels that bind every pin remain. A value none of them binds
  goes hollow, which means unknown, not illegal. A selected kernel that does not bind a new pin
  is deselected.
- A column's footer counts the values an accepted kernel binds. A value that is only requested
  is drawn but not counted.
- Under the heading Moves, the inspector lists the requests that were asked of the selected
  kernel. It labels each one legal, refused, normalized, indeterminate, unprobed or a released
  companion. Only a legal request and a released companion are moves.
- Choosing a move that changes a kernel field bends the lit path to the values it reaches. The
  inspector shows the recipe of the chosen move with a copy button, or the reason it has none.
- The `Rules` overlay is off by default. It lists the rules that name a focused field or explain
  a focused refusal.

`--logic` repeats to put several files on one page. `--slot` opens the page on a kernel.
`--no-rows` leaves the exact-row index out, and the page then says that a kernel's rows are
unknown, not that it has none. A page above 20 MB is refused, with the smaller scope to ask for.
Nothing is dropped silently.

## Ask the oracle

`space moves`, `space slice` and `space why` load one accepted kernel alone and ask the
generator about requests that change some of its stored values.

```sh
python3 -m kintsugi space moves --logic "$logic" --slot 0 --output moves.json
python3 -m kintsugi space why --logic "$logic" --slot 0 --set PrefetchGlobalRead=3
python3 -m kintsugi space slice --logic "$logic" --slot 0 --fields DepthU,1LDSBuffer --values DepthU=32,64
```

Every request ends in one state.

| State | Meaning |
| --- | --- |
| `accepted` | The generator derived a valid kernel, and the answer is a move. A move names the kernel it reaches and carries the bindings that differ from the base. It exports its patch as typed `set` and `remove` operations, so a reader can check the result without the generator |
| `refused` | The generator refused the request. The answer carries the generator's message and the rule behind it. A refusal of a value's type has a message and no rule. A refusal is never a move |
| `normalized` | The generator replaced the requested value with another. The answer is not a move |
| `indeterminate` | Nothing decided the request. Its checks were bypassed, its derivation raised an unexplained exception, or a retyped value was accepted or normalized |
| `unprobed` | The value is outside the field's registered domain, so it was never asked |

When a request is refused with every other input held, the oracle asks once more with the
companion fields derived again, such as `DepthU` and the vector widths. It reports that answer
beside the refusal as released. Matrix-instruction fields are never released.

A registered value written with another type, such as `BufferLoad=1` for `true`, is asked as
typed. If the generator refuses it, the request is refused with a type message and no rule.
Every pin is kept exactly as typed. An answer never stands for a request other than the one
asked.

`space moves` asks the default probe set of the kernel. It reports the state of each request
and the move of each accepted one. `--field` asks one field. `--complete` asks every other
registered value of the enumerated fields in place of the default probe set. Without `--field`
it still asks no bypass field and no non-neutral value of a diagnostic field.

`space slice` asks every combination of one to three axis fields, at most 4096 cells. `--values`
gives an axis its values, and `--set` pins a value outside the axes. Name a field as the logic
file does (`DepthU`) or with its namespace (`solution/DepthU`). Write a value as JSON (`true`,
`32`, `[2, 8]`). A cell outside its field's registered domain is `unprobed`. A slice is `closed`
only when every axis covers its domain and every cell was decided.

`space why` asks one request. It says whether the value is refused, normalized, accepted,
indeterminate or unprobed, gives the reasons and the rules, and counts the stored kernels of the
file that bind it.

[Planner parameter space](planner/parameter-space.md) defines the request states and the
queries in full.

## Check the oracle against whole files

The oracle loads one kernel alone, and library creation loads a whole file. `space parity`
checks the isolated answers by reloading whole logic files. It samples answers per stratum,
where a stratum is a library type, a layout and a move class. It reports every shortfall and
every stratum with a disagreement.

`space parity` exits `0` when the check is complete and agrees, `1` on a disagreement and `3`
when it is incomplete. A reload that fails for want of a tool decides nothing.

`--per-stratum` and `--per-type` set how many reloads are checked per stratum and per library
type. The defaults are 200 and 2000. `--kernels` bounds the kernels asked per library type,
`--budget` bounds the time per library type, and `--seed` fixes the sample.

Pass the parity report to `moves`, `slice` or `why` with `--parity-report` to hide the answers
of every stratum that disagreed.

## Attach evidence

Saved files attach to the space as properties of witnesses, never as new witnesses. Evidence
changes no byte of the catalog, the witnesses or the query answers.

With `preview.json` from [Getting started](getting-started.md#plan-a-real-logic-file),
`structure.json` from [Structural edits](structural-edits.md) and `moves.json` from above, this
command draws all three on the page.

```sh
python3 -m kintsugi space export --logic "$logic" --report preview.json --structure structure.json \
  --query moves.json --output space.html
```

`space evidence` attaches the same files and writes the document without a page.

| Evidence | What attaches |
| --- | --- |
| Moves and refusals | A legal runtime edit of a report is a launch move of its kernel on its exact row. A legal structural edit of a plan is a kernel-wide move. Each carries a realization, which is `launch_override`, `rebuild_library` or `rebuild_kernel`. When one can be given, it also carries a recipe of `arguments`, `operations`, `commands` and `realization`. A launch move without `launch_override` has no runtime support and no recipe. A refused edit keeps the generator's reasons and has no recipe |
| Oracle queries | `--query` attaches saved `moves`, `why` or `slice` records, byte for byte, to the document that holds their base witness, after checking them against it |
| Comparisons | A forecast or a measurement is about an ordered pair of launches on one exact row and one device, with `delta_pct = 100 * (trial - base) / base`. A forecast ends `ok` with a number (`tie` when the number is zero), `blind` when the model cannot see the change, `unsupported`, `error` or `not_asked`. Fixture timings are previews and make no runtime record |
| Reads | `--reads` records which fields each kernel's derivation read. With `--score-origami`, a `model-reads` record says which fields Origami reads |
| Unbound | A fact that matches no stored witness is listed as unbound and lights nothing |

A fact binds only when its identity agrees with a witness. The logic file must agree, with no
companion file the fact does not name. So must the architecture, an accepted slot, and the CU
count when both the fact and the witnesses know it. A row-specific fact also needs an exact row
that selects that slot with the same problem size. A structural move is kernel-wide and binds
without a row.

A `--report` or `--query` file may hold one record or an array. `--receipt` attaches the runtime
receipt of an edit that an attached report names.

`--score-origami` forecasts ordered comparisons of the first file's slots with the native module
of Origami's edit scorer. Kintsugi looks for the module beside `origami-score`, unless
`--origami` names its directory. `--compare` names the pairs. `--origami` and `--compare` are
refused without `--score-origami`. The scorer is a separate Origami change that Kintsugi depends
on. Without its module every forecast ends `not_asked`.

On `space export`, the evidence options need `--logic`, because evidence binds only to the
kernels of logic files.

Reports and structure plans name their edits by the identifier schemes `logic-row-v1` and
`logic-solution-v1`. The space keeps those identifiers as aliases and resolves each to the move
or request it names.

The evidence producers are [`space/imports.py`](../space/imports.py) for saved files and
[`space/origami.py`](../space/origami.py) for forecasts.
[`space/collect.py`](../space/collect.py) attaches what both produce.

## Read a tuning config

A tuning config is read in the `benchmark-config` profile, the way a benchmark run reads it.
That means `BenchmarkProcess` for one problem and one size group, for one architecture.
`--problem` is an index into `BenchmarkProblems`, `--group` picks the size group and `--arch`
names the architecture. `--config` needs `--arch`. Without `--problem` and `--group`, the first
problem and its first size group are read. Nothing is built or run.

```sh
config=../tensilelite/tensilelite/Kintsugi/tests/fixtures/config_gfx942.yaml
python3 -m kintsugi space region --config "$config" --arch gfx942 --json
python3 -m kintsugi space light --config "$config" --arch gfx942 --permutation 0 --json
python3 -m kintsugi space export --config "$config" --arch gfx942 --permutation 0 --output config.html
```

| Term | Meaning |
| --- | --- |
| Region | Without a permutation, a size group is a region. Per field, it holds the values the group requests and how many permutations request each. A region has no witness, and the page draws no line through it. The entries of each `Groups` list stay joint. When two groups set one parameter, the later wins, as the generator merges them, and the earlier is marked overridden |
| Permutation | `--permutation N` derives the permutation a benchmark run would derive at that position, through `_build_and_validate_solution`. An accepted one is a witness, drawn like a stored kernel. `space light` takes exactly one permutation, `space export` takes several and `space region` takes none |
| Refused | A failed check, with the generator's message |
| Indeterminate | An exception the benchmark step would have swallowed. It draws no line. Without a ROCm compiler that can probe the architecture, every permutation is `indeterminate` |

The two profiles stay apart. A config witness (`benchmark-config`) and a stored kernel
(`logic-load`) never share a support set, and pins never cross files.

`space export` takes logic files, a config or both. The permutations of the config come last on
the page.

A config is a `.yaml` or `.json` file. `space light` and `space export` refuse `--arch`,
`--problem`, `--group` and `--permutation` without `--config`. The profile is implemented in
the planner's [`space/config.py`](../../../tensilelite/tensilelite/Kintsugi/space/config.py).

## Read a space document without the generator

[`space/reader.py`](../space/reader.py) reads and checks a `kintsugi.space/1` document with the
standard library alone. The benchmarks package installs the contract and evidence modules it
imports, so a reader never accepts a record it could not check.

## Related pages

- [Planner parameter space](planner/parameter-space.md) defines the space document, the request
  states, the queries, evidence and parity on the generator side.
- [Design language](design-language.md) says what the marks and colors of the viewer mean.
- [Structural edits](structural-edits.md) shows how to turn a legal move into a logic patch.
- [Optimization graph](optimization-graph.md) describes the other viewer, which reads reports.
